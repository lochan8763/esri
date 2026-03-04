from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    ESRI_CLIENT_ID: str
    ESRI_CLIENT_SECRET: str
    ESRI_FEATURE_LAYER_URL: str
    ESRI_TOKEN_URL: str
    ESRI_DELTA_FIELD: str | None = None
    ESRI_DELTA_FALLBACK_FIELD: str = "OBJECTID"
    SYNC_STATE_FILE: str = "sync_state.json"

    class Config:
        env_file = ".env"

settings = Settings()
