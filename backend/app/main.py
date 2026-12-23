from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from app import database
from app.config import settings

app = FastAPI(title="Nigerian Registry", version="0.1.0")
app.add_middleware(
    CORSMiddleware, allow_origins=[settings.frontend_origin], allow_methods=["GET"]
)


@app.get("/api/v1/health")
def health(response: Response) -> dict[str, str]:
    up = database.database_is_up()
    if not up:
        response.status_code = 503
    return {"status": "ok" if up else "degraded", "database": "up" if up else "down"}
