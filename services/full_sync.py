import httpx
from tinydb import Query
from config import settings
from services.auth import get_esri_token
import constants
from db_helper import save_server_gen, save_full_sync_data, _tinydb
from services.extract_changes import (
    start_extract_changes,
    wait_for_job,
    fetch_delta_result,
)


async def fetch_all_records(token: str) -> list:
    """
    Pull ALL records from ESRI Feature Layer.
    This is the FULL SYNC - fetches every single record.
    Uses pagination to handle millions of records.
    """
    # return await _fetch_records(token, "1=1")
    """Fetch records from ESRI Feature Layer using pagination and a where clause."""
    all_records_count = 0
    offset = 0
    batch_size = 1000  # ESRI max per request
    server_gen = None
    server_gen_initial = 0

    async with httpx.AsyncClient(timeout=60) as client:  # timeout per request
        while True:
            print(f"Fetching records {offset} to {offset + batch_size}...")

            params = {
                "where": "1=1",
                "outFields": "*",
                "returnGeometry": "false",
                "resultOffset": offset,
                "resultRecordCount": batch_size,
                "f": "json",
                "token": token,
            }

            try:
                response = await client.get(
                    f"{settings.ESRI_FEATURE_LAYER_URL}/0/query", params=params
                )
                response.raise_for_status()
                data = response.json()
            except Exception as e:
                print(f"Error fetching records at offset {offset}: {e}")
                raise

            # Check for ESRI API error
            if "error" in data:
                raise Exception(f"ESRI API error: {data['error']}")

            features = data.get("features", [])

            if not features:
                # No more records
                print("All records fetched!")
                break

            # Extract attributes only
            records_batch = [feature["attributes"] for feature in features]

            # Save batch to DB immediately
            save_full_sync_data(constants.OWNER_PROPERTY_RECORDS, records_batch)

            all_records_count += len(records_batch)
            print(
                f"Batch fetched: {len(records_batch)} records. Total so far: {all_records_count}"
            )

            server_gen_initial = data.get("serverGens", {}).get("serverGen")

            if len(features) < batch_size:
                break

            offset += batch_size

    if server_gen_initial:
        status_url = await start_extract_changes(
            token,
            server_gen_initial,
            return_insert=False,
            return_update=False,
            return_delete=False,
        )
        result_url = await wait_for_job(status_url, token)
        result = await fetch_delta_result(result_url, token)
        server_gen = result["serverGen"]
        save_server_gen(constants.OWNER_PROPERTY_RECORDS, server_gen)
        print(f"Saved latest serverGen: {server_gen}")

    print(f"FULL SYNC complete! Total records fetched: {all_records_count}", flush=True)
    return all_records_count


async def full_sync_service() -> dict:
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

    data_table = _tinydb.table(constants.DATA_TABLE)
    query = Query()
    data_table.remove(query.layer == constants.OWNER_PROPERTY_RECORDS)

    # Step 2: Fetch all records
    print("Step 2: Fetching all records from Feature Layer...")
    records = await fetch_all_records(token)

    # Step 4: Return results
    print(f"FULL SYNC complete! Total records fetched: {records}")

    return {
        "status": "success",
        "sync_type": "full_sync",
        "source": "property_owner_records",
        "total_records": records,
    }
