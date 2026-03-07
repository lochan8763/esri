import httpx
from config import settings


async def get_esri_token() -> str:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            settings.ESRI_TOKEN_URL,
            data={
                "username": settings.ESRI_USERNAME,
                "password": settings.ESRI_PASSWORD,
                "referer": "https://www.arcgis.com",
                "f": "json",
            },
        )

    data = response.json()

    if "token" not in data:
        raise Exception(f"Token generation failed: {data}")

    return data["token"]
