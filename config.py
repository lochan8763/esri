from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    ESRI_CLIENT_ID: str
    ESRI_CLIENT_SECRET: str
    ESRI_FEATURE_LAYER_URL: str
    ESRI_TOKEN_URL: str
    ESRI_USERNAME: str
    ESRI_PASSWORD: str

    class Config:
        env_file = ".env"


settings = Settings()
