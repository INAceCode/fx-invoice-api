# FX Invoice API

Multi-currency invoicing backend built with **FastAPI**, **SQLite**, and **httpx**. It records invoices in local currencies, converts amounts to **USD** using live exchange rates with exact financial precision (`Decimal`), prevents duplicate billing, and exports structured **CSV/JSON** reports.

## Key Features

- **Exact Financial Math:** Uses `Decimal` with `ROUND_HALF_UP` quantization to avoid floating-point rounding errors and stores the exact historical FX rate per invoice for auditability.
- **Resilient FX Client:** Queries `open.er-api.com` via `httpx` with configurable timeouts and an in-memory TTL cache (`time.monotonic`) to reduce external latency and rate-limit exposure.
- **Idempotency & Data Integrity:** Enforces `UNIQUE` constraints on `external_id` in SQLite and uses 100% parameterized SQL queries.
- **API Key Authentication:** Protects invoice endpoints via `X-API-Key` header verified in constant time (`secrets.compare_digest`).
- **Report Export:** Streams on-the-fly CSV (`io.StringIO`) or JSON exports filtered by currency and record limit.

## Architecture

| Module | Responsibility |
| --- | --- |
| `src/config.py` | Fail-fast environment configuration via Pydantic Settings |
| `src/schemas.py` | Request/response validation and ISO 4217 currency normalization |
| `src/security.py` | Constant-time `X-API-Key` verification dependency |
| `src/database.py` | SQLite connection factory and schema initialization |
| `src/repository.py` | Parameterized CRUD queries and duplicate detection |
| `src/fx_client.py` | External FX HTTP client with TTL cache and domain exceptions |
| `src/main.py` | FastAPI app, `lifespan` initialization, routes, and HTTP error mapping |
| `tests/test_api.py` | Automated `pytest` suite using isolated temp DBs and mocked FX rates |

## API Endpoints

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | Service health and environment status |
| `POST` | `/invoices` | `X-API-Key` | Create invoice, convert to USD, and store FX rate |
| `GET` | `/invoices` | `X-API-Key` | List invoices (`?currency=COP&limit=50`) |
| `GET` | `/invoices/{invoice_id}` | `X-API-Key` | Retrieve a single invoice by ID |
| `GET` | `/invoices/export` | `X-API-Key` | Export invoices as downloadable CSV or JSON (`?format=csv`) |

## Quickstart

1. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   # Windows PowerShell
   .\venv\Scripts\Activate.ps1
   # Linux / macOS
   source venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   Copy `.env.example` to `.env` and set an `API_KEY` of at least 16 characters.

4. **Run the API:**
   ```bash
   uvicorn src.main:app --reload
   ```
   Open interactive Swagger docs at `[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)`.

## Running Tests

```bash
pytest -v
```