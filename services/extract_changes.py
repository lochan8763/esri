import httpx
import asyncio
import json
import gzip
from config import settings
from services.auth import get_esri_token
import constants
from db_helper import _tinydb
from tinydb import Query
from db_helper import save_server_gen


def normalize_globalid(globalid: str) -> str:
    """Remove curly braces and convert to lowercase."""
    if not globalid:
        return None
    return globalid.strip("{}").lower()


async def extract_changes_service():
    try:
        token = await get_esri_token()

        table = _tinydb.table(constants.SERVERGEN_TABLE)
        query = Query()
        record = table.get(query.layer == constants.OWNER_PROPERTY_RECORDS)

        if not record:
            # If no serverGen exists yet, start from 0 or raise an error
            server_gen = 0
            print("No serverGen found in DB. Using 0 as initial value.", flush=True)
        else:
            server_gen = record["server_gen"]
            print(f"Using serverGen from DB: {server_gen}", flush=True)

        # STEP 1: Start extractChanges job
        status_url = await start_extract_changes(token, server_gen)

        # STEP 2: Wait for job completion
        result_url = await wait_for_job(status_url, token)

        # STEP 3: Fetch final delta result
        result = await fetch_delta_result(result_url, token)

        data_table = _tinydb.table(constants.DATA_TABLE)
        q = Query()

        for add in result.get("adds", []):
            attributes = add["attributes"]
            object_id = attributes.get("ObjectId")
            attributes["GlobalID"] = normalize_globalid(attributes["GlobalID"])
            data_table.insert(
                {"layer": constants.OWNER_PROPERTY_RECORDS, "data": attributes}
            )

        for update in result["updates"]:
            attributes = update["attributes"]
            object_id = attributes.get("ObjectId")
            attributes["GlobalID"] = normalize_globalid(attributes["GlobalID"])
            if object_id:
                data_table.update(
                    {"data": attributes},
                    (q.layer == constants.OWNER_PROPERTY_RECORDS)
                    & (q.data.ObjectId == object_id),
                )

        for delete_gid in result.get("deletes", []):
            normalized_gid = normalize_globalid(delete_gid)
            q = Query()
            data_table.remove(
                (q.layer == constants.OWNER_PROPERTY_RECORDS)
                & (q.data.GlobalID == normalized_gid)
            )

        save_server_gen(constants.OWNER_PROPERTY_RECORDS, result["serverGen"])

        return {
            "status": "success",
            "delta": result,
            "added_count": len(result["adds"]),
            "updated_count": len(result["updates"]),
            "deleted_count": len(result["deletes"]),
        }

    except Exception as e:
        return {"status": "failed", "error": str(e)}


async def start_extract_changes(
    token, server_gen, return_insert=True, return_update=True, return_delete=True
):

    params = {
        "f": "json",
        "layers": [0],
        "serverGens": server_gen,
        "returnInserts": return_insert,
        "returnUpdates": return_update,
        "returnDeletes": return_delete,
        "token": token,
    }

    print("REQUEST PARAMS:", params)

    EXTRACT_URL = f"{settings.ESRI_FEATURE_LAYER_URL}/extractChanges"

    async with httpx.AsyncClient() as client:
        r = await client.post(EXTRACT_URL, data=params)

    data = r.json()

    print(f"EXTRACT START RESPONSE:{data}", flush=True)

    if "statusUrl" not in data:
        raise Exception(f"Failed to start extractChanges job: {data}")

    return data["statusUrl"]


async def wait_for_job(status_url, token):

    async with httpx.AsyncClient() as client:

        while True:

            r = await client.get(status_url, params={"f": "json", "token": token})

            data = r.json()

            print("JOB STATUS:", data)

            status = data.get("status")

            if status == "Completed":
                return data["resultUrl"]

            if status == "Failed":
                raise Exception(data)

            await asyncio.sleep(2)


async def fetch_delta_result(result_url, token):

    print("Fetching change file:", result_url, flush=True)

    async with httpx.AsyncClient(follow_redirects=True) as client:

        url = f"{result_url}?token={token}"
        r = await client.get(url)

        print("Final URL:", r.url, flush=True)
        print("Status:", r.status_code, flush=True)
        print("Headers:", r.headers, flush=True)

        content = r.content

    content = r.content

    # Handle gzip compression
    if r.headers.get("Content-Encoding") == "gzip":
        content = gzip.decompress(content)

    if not content:
        return {"adds": [], "updates": [], "deletes": [], "serverGen": None}

    data = json.loads(content)

    print("DELTA RESULT:", data, flush=True)

    if "edits" not in data:
        return {"adds": [], "updates": [], "deletes": []}

    edits = data["edits"][0]["features"]

    return {
        "adds": edits.get("adds", []),
        "updates": edits.get("updates", []),
        "deletes": edits.get("deleteIds", []),
        "serverGen": data["layerServerGens"][0]["serverGen"],
    }
