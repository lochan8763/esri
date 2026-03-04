import httpx
from config import settings


async def get_esri_token() -> str:
    """
    Authenticate with ESRI using client_id and client_secret
    and return an access token.
    """
    async with httpx.AsyncClient() as client:
        response = await client.post(
            settings.ESRI_TOKEN_URL,
            data={
                "client_id": settings.ESRI_CLIENT_ID,
                "client_secret": settings.ESRI_CLIENT_SECRET,
                "grant_type": "client_credentials",
                "f": "json"
            }
        )

    response.raise_for_status()
    data = response.json()

    print(f"DEBUG: Token response keys: {list(data.keys())}")
    print(f"DEBUG: Full token response: {data}")

    if "access_token" not in data:
        raise Exception(f"Failed to get ESRI token: {data}")

    return data["access_token"]
