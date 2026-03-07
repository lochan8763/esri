from fastapi import FastAPI
from routes.apis import router

app = FastAPI(
    title="ESRI Sync",
    description="Synchronizes ESRI Feature Layer data with fastapi backend app",
    version="1.0.0",
)

app.include_router(router, prefix="/api/v1", tags=["Sync"])


@app.get("/")
def root():
    return {"message": "ESRI Sync API is running!"}
