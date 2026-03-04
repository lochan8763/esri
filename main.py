from fastapi import FastAPI
from sync import router as sync_router

app = FastAPI(
    title="ESRI Host Compliance Sync",
    description="Synchronizes ESRI Feature Layer data with Host Compliance system",
    version="1.0.0"
)

app.include_router(sync_router, prefix="/api/v1", tags=["Sync"])

@app.get("/")
def root():
    return {"message": "ESRI Sync API is running!"}
