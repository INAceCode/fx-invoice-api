import logging

from fastapi import Depends, FastAPI

from src.config import Settings, get_settings

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="API interna de normalización y registro auditable de pagos multi-divisa.",
)


@app.get("/health", tags=["System"])
def health_check(current_settings: Settings = Depends(get_settings)) -> dict[str, str]:
    logger.info("Health check solicitado.")
    return {
        "status": "ok",
        "service": current_settings.app_name,
        "environment": current_settings.environment,
    }