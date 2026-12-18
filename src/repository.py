import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from decimal import Decimal

from src.database import get_connection
from src.schemas import InvoiceCreate, InvoiceResponse

class DuplicateInvoiceError(Exception):
    pass

def _row_to_invoice(row: sqlite3.Row) -> InvoiceResponse:
    return InvoiceResponse(
        id=row["id"],
        external_id=row["external_id"],
        client_name=row["client_name"],
        original_amount=Decimal(row["original_amount"]),
        original_currency=row["original_currency"],
        fx_rate=Decimal(row["fx_rate"]),
        amount_usd=Decimal(row["amount_usd"]),
        description=row["description"],
        created_at=datetime.fromisoformat(row["created_at"]).replace(tzinfo=timezone.utc),
    )
    
def create_invoice(
    db_path: str | Path,
    invoice: InvoiceCreate,
    fx_rate: Decimal,
    amount_usd: Decimal,
) -> InvoiceResponse:
    created_at = datetime.now(timezone.utc)  # 1. Congelas la hora una sola vez
    conn = get_connection(db_path)
    try:
        with conn:
            cursor = conn.execute(           # 2. Guardas el resultado en cursor
                """
                INSERT INTO invoices (
                    external_id,
                    client_name,
                    original_amount,
                    original_currency,
                    fx_rate,
                    amount_usd,
                    description,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    invoice.external_id,
                    invoice.client_name,
                    str(invoice.amount),
                    invoice.currency,
                    str(fx_rate),
                    str(amount_usd),
                    invoice.description,
                    created_at.isoformat(),  # 3a. Misma hora en texto para SQLite
                ),
            )
            invoice_id = cursor.lastrowid    # 2b. Lees el ID ya fuera de execute()
    except sqlite3.IntegrityError as exc:
        raise DuplicateInvoiceError(
            f"Invoice with external_id '{invoice.external_id}' already exists."
        ) from exc
    finally:
        conn.close()

    return InvoiceResponse(
        id=invoice_id,
        external_id=invoice.external_id,
        client_name=invoice.client_name,
        original_amount=invoice.amount,
        original_currency=invoice.currency,
        fx_rate=fx_rate,
        amount_usd=amount_usd,
        description=invoice.description,
        created_at=created_at,               # 3b. Exactamente la misma hora en UTC para la respuesta
    )
    
def get_invoice_by_id(
        db_path: str | Path,
        invoice_id: int,
    ) -> InvoiceResponse | None:
        try:
            conn = get_connection(db_path)
            cursor = conn.execute(
        """
                SELECT * FROM invoices WHERE id = ?;
                """,
                (invoice_id,)
            )
            row = cursor.fetchone()
            if row is None:
                return None
            return _row_to_invoice(row)
        finally:
            conn.close()

def list_invoices(
    db_path: str | Path,
    currency: str | None = None,
    limit: int = 50,
) -> list[InvoiceResponse]:
    conn = get_connection(db_path)
    try:
        if currency:
            cursor = conn.execute(
                """
                SELECT * FROM invoices
                WHERE original_currency = ?
                ORDER BY id DESC
                LIMIT ?;
                """,
                (currency.strip().upper(), limit),
            )
        else:
            cursor = conn.execute(
                """
                SELECT * FROM invoices
                ORDER BY id DESC
                LIMIT ?;
                """,
                (limit,),
            )
        rows = cursor.fetchall()
        return [_row_to_invoice(row) for row in rows]
    finally:
        conn.close()