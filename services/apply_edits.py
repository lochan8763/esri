import httpx
import json
from config import settings
from services.auth import get_esri_token


async def apply_edits_service(payload):

    try:

        token = await get_esri_token()

        url = f"{settings.ESRI_FEATURE_LAYER_URL}/0/applyEdits"

        params = {
            "f": "json",
            "adds": json.dumps([f.dict() for f in payload.adds]),
            "updates": json.dumps([f.dict() for f in payload.updates]),
            "deletes": ",".join(map(str, payload.deletes)),
            "rollbackOnFailure": True,
            "token": token,
        }

        async with httpx.AsyncClient() as client:
            r = await client.post(url, data=params)

        return r.json()

    except Exception as e:

        print("----- ERROR DURING APPLY EDITS  -----")
        print("Exception:", str(e))

        return {"status": "failed", "error": str(e)}
