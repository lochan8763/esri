import httpx
import json
from pathlib import Path
from config import settings
from esri_auth import get_esri_token


def _load_sync_state() -> dict:
    state_path = Path(settings.SYNC_STATE_FILE)
    if not state_path.exists():
        return {}

    with state_path.open("r", encoding="utf-8") as file_obj:
        return json.load(file_obj)


def _save_sync_state(state: dict) -> None:
    state_path = Path(settings.SYNC_STATE_FILE)
    with state_path.open("w", encoding="utf-8") as file_obj:
        json.dump(state, file_obj, indent=2)


def _to_int_checkpoint(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.isdigit():
            return int(stripped)
    return None


async def _fetch_records(token: str, where_clause: str, order_by_field: str | None = None) -> list:
    """Fetch records from ESRI Feature Layer using pagination and a where clause."""
    all_records = []
    offset = 0
    batch_size = 1000  # ESRI returns max 1000 records per request

    print(f"DEBUG: Using token: {token[:20]}...")  # Print first 20 chars of token
    print(f"DEBUG: Feature Layer URL: {settings.ESRI_FEATURE_LAYER_URL}/0/query")

    async with httpx.AsyncClient() as client:
        while True:
            print(f"Fetching records {offset} to {offset + batch_size}...")

            print(f"DEBUG: Making request to URL: {settings.ESRI_FEATURE_LAYER_URL}/0/query")
            try:
                params = {
                    "where": where_clause,
                    "outFields": "*",
                    "returnGeometry": "false",
                    "resultOffset": offset,
                    "resultRecordCount": batch_size,
                    "f": "json",
                    "token": token
                }
                print(params)
                if order_by_field:
                    params["orderByFields"] = f"{order_by_field} ASC"

                response = await client.get(
                    f"{settings.ESRI_FEATURE_LAYER_URL}/0/query",
                    params=params
                )
                print(f"DEBUG: HTTP status code: {response.status_code}")
                print(f"DEBUG: Raw response text: {response.text[:500]}")
            except Exception as req_err:
                print(f"DEBUG: Request exception: {req_err}")
                raise

            response.raise_for_status()
            data = response.json()

            # Check for ESRI errors
            if "error" in data:
                raise Exception(f"ESRI API error: {data['error']}")

            features = data.get("features", [])

            if not features:
                # No more records, we are done
                break

            # Extract just the attributes (actual data, not geometry)
            records = [feature["attributes"] for feature in features]
            all_records.extend(records)

            print(f"Fetched {len(records)} records. Total so far: {len(all_records)}")

            # If we got less than batch_size, we've reached the end
            if len(features) < batch_size:
                break

            offset += batch_size

    return all_records


async def fetch_all_records(token: str) -> list:
    """
    Pull ALL records from ESRI Feature Layer.
    This is the FULL SYNC - fetches every single record.
    Uses pagination to handle millions of records.
    """
    return await _fetch_records(token, "1=1")


async def fetch_delta_records(token: str, delta_field: str, last_synced_value: int) -> list:
    """
    Pull only records changed since the previous sync checkpoint.
    """
    where_clause = f"{delta_field} > {last_synced_value}"
    return await _fetch_records(token, where_clause, order_by_field=delta_field)


async def resolve_delta_field(token: str) -> str:
    """
    Resolve a valid delta field from the feature layer metadata.
    Prefers configured field, then common edit-tracking names, then fallback field.
    """
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{settings.ESRI_FEATURE_LAYER_URL}/0",
            params={"f": "json", "token": token},
        )
    response.raise_for_status()
    data = response.json()
    if "error" in data:
        raise Exception(f"ESRI API error while loading metadata: {data['error']}")

    fields = {field.get("name") for field in data.get("fields", [])}
    configured_field = (settings.ESRI_DELTA_FIELD or "").strip()
    if configured_field and configured_field in fields:
        return configured_field

    common_edit_fields = [
        "last_edited_date",
        "lasteditdate",
        "editdate",
        "EditDate",
        "LAST_EDITED_DATE",
    ]
    for candidate in common_edit_fields:
        if candidate in fields:
            return candidate

    if settings.ESRI_DELTA_FALLBACK_FIELD in fields:
        return settings.ESRI_DELTA_FALLBACK_FIELD

    raise Exception(
        "No usable delta field found. Configure ESRI_DELTA_FIELD to a valid field "
        "from your feature layer metadata."
    )


async def full_sync() -> dict:
    """
    FULL SYNC:
    - Fetches ALL records from ESRI Feature Layer
    - Returns them for storage in Host Compliance system
    """
    print("Starting FULL SYNC from ESRI...")

    # Step 1: Get authentication token
    print("Step 1: Authenticating with ESRI...")
    token = await get_esri_token()
    print("Authentication successful!")

    # Step 2: Fetch all records
    print("Step 2: Fetching all records from Feature Layer...")
    records = await fetch_all_records(token)

    # Step 3: Return results
    print(f"FULL SYNC complete! Total records fetched: {len(records)}")

    return {
        "status": "success",
        "sync_type": "full_sync",
        "total_records": len(records),
        "records": records
    }


async def delta_sync(reset_checkpoint: bool = False) -> dict:
    """
    DELTA SYNC:
    - Fetches only changed records since the last checkpoint.
    - Persists a new checkpoint based on the max delta field value fetched.
    """
    print("Starting DELTA SYNC from ESRI...")

    state = {} if reset_checkpoint else _load_sync_state()
    last_synced_value = _to_int_checkpoint(state.get("last_synced_value")) or 0

    print("Step 1: Authenticating with ESRI...")
    token = await get_esri_token()
    print("Authentication successful!")

    delta_field = await resolve_delta_field(token)
    insert_only_mode = delta_field == settings.ESRI_DELTA_FALLBACK_FIELD

    print(f"Using delta field: {delta_field}")
    if insert_only_mode:
        print(
            f"WARNING: Using fallback delta field '{delta_field}'. "
            "This captures new rows reliably, but may miss updates to existing rows."
        )
    print(f"Step 2: Fetching changed records where {delta_field} > {last_synced_value}...")
    records = await fetch_delta_records(token, delta_field, last_synced_value)

    new_checkpoint = last_synced_value
    for record in records:
        candidate_value = _to_int_checkpoint(record.get(delta_field))
        if candidate_value is not None:
            new_checkpoint = max(new_checkpoint, candidate_value)

    _save_sync_state({"last_synced_value": new_checkpoint, "delta_field": delta_field})

    print(
        f"DELTA SYNC complete! Delta records fetched: {len(records)}. "
        f"Checkpoint moved {last_synced_value} -> {new_checkpoint}"
    )

    return {
        "status": "success",
        "sync_type": "delta_sync",
        "delta_field": delta_field,
        "insert_only_mode": insert_only_mode,
        "from_checkpoint": last_synced_value,
        "to_checkpoint": new_checkpoint,
        "total_records": len(records),
        "records": records
    }
