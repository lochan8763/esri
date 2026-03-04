from fastapi import APIRouter, HTTPException
from esri_sync import full_sync, delta_sync

router = APIRouter()


@router.post("/full-sync")
async def run_full_sync():
    """
    FULL SYNC endpoint:
    Fetches ALL records from ESRI Feature Layer.
    Use this when you need a complete refresh of all data.
    """
    try:
        result = await full_sync()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/delta-sync")
async def run_delta_sync(reset_checkpoint: bool = False):
    """
    DELTA SYNC endpoint:
    Fetches only records changed since last successful delta checkpoint.
    Optional `reset_checkpoint=true` re-runs from checkpoint 0.
    """
    try:
        result = await delta_sync(reset_checkpoint=reset_checkpoint)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
