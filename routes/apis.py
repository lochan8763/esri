from fastapi import APIRouter, HTTPException
from services.full_sync import full_sync_service
from services.extract_changes import extract_changes_service
from schema.apply_edits import ApplyEditsRequest
from services.apply_edits import apply_edits_service
from tinydb import Query
import constants
from db_helper import _tinydb

router = APIRouter()


@router.post("/full-sync")
async def run_full_sync():
    """
    FULL SYNC endpoint:
    Fetches ALL records from ESRI Feature Layer.
    Use this when you need a complete refresh of all data.
    """
    try:
        result = await full_sync_service()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/delta-sync")
async def run_delta_sync():
    """
    ExtractChanges api
    """
    try:
        result = await extract_changes_service()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/apply-edits")
async def apply_edits(payload: ApplyEditsRequest):
    """
    Creates a replica in ArcGIS for delta synchronization.
    """
    try:
        result = await apply_edits_service(payload)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/owner-property-records")
async def get_owner_property_records():
    try:
        data_table = _tinydb.table(constants.DATA_TABLE)
        query = Query()
        records = data_table.search(query.layer == constants.OWNER_PROPERTY_RECORDS)

        # Extract only the 'data' part
        result = [r["data"] for r in records]
        return {
            "status": "success",
            "layer": constants.OWNER_PROPERTY_RECORDS,
            "total_records": len(result),
            "records": result,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ---- Endpoint 2: Fetch current serverGen value ----
@router.get("/server-gen")
async def get_current_server_gen():
    try:
        table = _tinydb.table(constants.SERVERGEN_TABLE)
        query = Query()
        record = table.get(query.layer == constants.OWNER_PROPERTY_RECORDS)

        if not record:
            return {
                "status": "success",
                "layer": constants.OWNER_PROPERTY_RECORDS,
                "server_gen": None,
            }

        return {
            "status": "success",
            "layer": constants.OWNER_PROPERTY_RECORDS,
            "server_gen": record["server_gen"],
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
