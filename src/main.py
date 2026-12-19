from contextlib import asynccontextmanager
import csv
import io
import logging
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status

from src.config import Settings, get_settings
from src.database import init_db
from src.fx_client import FXClient, FXServiceError, UnsupportedCurrencyError
from src.repository import (
    DuplicateInvoiceError,
    create_invoice,
    get_invoice_by_id,
    list_invoices,
)
from src.schemas import InvoiceCreate, InvoiceResponse
from src.security import verify_api_key

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    current_settings = get_settings()
    init_db(current_settings.resolved_db_path)
    app.state.fx_client = FXClient(
        base_url=current_settings.fx_api_base_url,
        timeout_seconds=current_settings.fx_timeout_seconds,
        cache_ttl_seconds=current_settings.fx_cache_ttl_seconds,
    )
    logger.info("Base de datos y cliente FX inicializados.")
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="API interna de normalización y registro auditable de pagos multi-divisa.",
    lifespan=lifespan,
)


@app.get("/health", tags=["System"])
def health_check(current_settings: Settings = Depends(get_settings)) -> dict[str, str]:
    logger.info("Health check solicitado.")
    return {
        "status": "ok",
        "service": current_settings.app_name,
        "environment": current_settings.environment,
    }


@app.post(
    "/invoices",
    response_model=InvoiceResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Invoices"],
    dependencies=[Depends(verify_api_key)],
)
def create_invoice_endpoint(
    payload: InvoiceCreate,
    request: Request,
    current_settings: Settings = Depends(get_settings),
) -> InvoiceResponse:
    try:
        fx_rate, amount_usd = request.app.state.fx_client.convert_to_usd(
            payload.amount, payload.currency
        )
    except UnsupportedCurrencyError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except FXServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    try:
        return create_invoice(
            current_settings.resolved_db_path,
            payload,
            fx_rate,
            amount_usd,
        )
    except DuplicateInvoiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@app.get(
    "/invoices",
    response_model=list[InvoiceResponse],
    tags=["Invoices"],
    dependencies=[Depends(verify_api_key)],
)
def list_invoices_endpoint(
    currency: str | None = Query(default=None, description="Filtrar por código de moneda (ej. COP, EUR)"),
    limit: int = Query(default=50, ge=1, le=200, description="Cantidad máxima de registros"),
    current_settings: Settings = Depends(get_settings),
) -> list[InvoiceResponse]:
    return list_invoices(
        current_settings.resolved_db_path,
        currency=currency,
        limit=limit,
    )


@app.get(
    "/invoices/export",
    response_model=None,
    tags=["Invoices"],
    dependencies=[Depends(verify_api_key)],
)
def export_invoices_endpoint(
    export_format: Literal["json", "csv"] = Query(default="csv", alias="format"),
    currency: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    current_settings: Settings = Depends(get_settings),
) -> Response | list[InvoiceResponse]:
    invoices = list_invoices(
        current_settings.resolved_db_path,
        currency=currency,
        limit=limit,
    )

    if export_format == "json":
        return invoices

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "id",
            "external_id",
            "client_name",
            "original_amount",
            "original_currency",
            "fx_rate",
            "amount_usd",
            "description",
            "created_at",
        ]
    )
    for inv in invoices:
        writer.writerow(
            [
                inv.id,
                inv.external_id,
                inv.client_name,
                str(inv.original_amount),
                inv.original_currency,
                str(inv.fx_rate),
                str(inv.amount_usd),
                inv.description or "",
                inv.created_at.isoformat(),
            ]
        )

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=invoices.csv"},
    )


@app.get(
    "/invoices/{invoice_id}",
    response_model=InvoiceResponse,
    tags=["Invoices"],
    dependencies=[Depends(verify_api_key)],
)
def get_invoice_endpoint(
    invoice_id: int,
    current_settings: Settings = Depends(get_settings),
) -> InvoiceResponse:
    invoice = get_invoice_by_id(current_settings.resolved_db_path, invoice_id)
    if invoice is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Invoice {invoice_id} not found.",
        )
    return invoice
        