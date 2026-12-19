import csv
from decimal import Decimal, ROUND_HALF_UP
import io
import os

import pytest
from fastapi.testclient import TestClient

# Garantiza que el módulo arranque incluso en una PC nueva sin archivo .env
os.environ.setdefault("API_KEY", "test-secret-api-key-123456")

from src.config import Settings, get_settings
from src.fx_client import FXServiceError, UnsupportedCurrencyError
from src.main import app

TEST_API_KEY = "test-secret-api-key-123456"
AUTH_HEADERS = {"X-API-Key": TEST_API_KEY}


class FakeFXClient:
    """Simula tasas de cambio fijas para probar sin depender de internet."""

    RATES = {
        "USD": Decimal("1"),
        "COP": Decimal("0.000250"),
        "EUR": Decimal("1.100000"),
    }

    def convert_to_usd(
        self, amount: Decimal, currency: str
    ) -> tuple[Decimal, Decimal]:
        code = currency.strip().upper()
        if code == "ZZZ":
            raise UnsupportedCurrencyError(f"Unsupported currency code: {code}")
        if code == "JPY":
            raise FXServiceError("Simulated FX provider outage")

        rate = self.RATES.get(code)
        if rate is None:
            raise UnsupportedCurrencyError(f"Unsupported currency code: {code}")

        amount_usd = (amount * rate).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        return rate, amount_usd


@pytest.fixture
def client(tmp_path, monkeypatch):
    test_settings = Settings(
        api_key=TEST_API_KEY,
        db_path=str(tmp_path / "test_invoices.db"),
        environment="testing",
    )
    monkeypatch.setattr("src.main.get_settings", lambda: test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as test_client:
        app.state.fx_client = FakeFXClient()
        yield test_client

    app.dependency_overrides.clear()


def test_health_check_is_public(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_invoices_endpoint_requires_valid_api_key(client: TestClient):
    response = client.get("/invoices")
    assert response.status_code == 401

    bad_key_response = client.get("/invoices", headers={"X-API-Key": "clave-incorrecta"})
    assert bad_key_response.status_code == 401


def test_create_invoice_and_block_duplicate(client: TestClient):
    payload = {
        "external_id": "FAC-100",
        "client_name": "Acme Corp",
        "amount": "100000.00",
        "currency": "cop",
        "description": "Consultoria financiera",
    }

    first = client.post("/invoices", json=payload, headers=AUTH_HEADERS)
    assert first.status_code == 201
    data = first.json()
    assert data["external_id"] == "FAC-100"
    assert Decimal(str(data["fx_rate"])) == Decimal("0.000250")
    assert Decimal(str(data["amount_usd"])) == Decimal("25.00")

    duplicate = client.post("/invoices", json=payload, headers=AUTH_HEADERS)
    assert duplicate.status_code == 409


def test_fx_errors_translate_to_http_codes(client: TestClient):
    unsupported = client.post(
        "/invoices",
        json={
            "external_id": "FAC-BAD-CURR",
            "client_name": "Test",
            "amount": "50.00",
            "currency": "ZZZ",
        },
        headers=AUTH_HEADERS,
    )
    assert unsupported.status_code == 400

    outage = client.post(
        "/invoices",
        json={
            "external_id": "FAC-FX-DOWN",
            "client_name": "Test",
            "amount": "50.00",
            "currency": "JPY",
        },
        headers=AUTH_HEADERS,
    )
    assert outage.status_code == 502


def test_list_filter_and_get_invoice_by_id(client: TestClient):
    client.post(
        "/invoices",
        json={
            "external_id": "FAC-COP-1",
            "client_name": "Cliente A",
            "amount": "200000.00",
            "currency": "COP",
        },
        headers=AUTH_HEADERS,
    )
    created_eur = client.post(
        "/invoices",
        json={
            "external_id": "FAC-EUR-1",
            "client_name": "Cliente B",
            "amount": "100.00",
            "currency": "EUR",
        },
        headers=AUTH_HEADERS,
    ).json()

    all_resp = client.get("/invoices", headers=AUTH_HEADERS)
    assert all_resp.status_code == 200
    assert len(all_resp.json()) == 2

    eur_resp = client.get("/invoices?currency=EUR", headers=AUTH_HEADERS)
    assert eur_resp.status_code == 200
    assert len(eur_resp.json()) == 1
    assert eur_resp.json()[0]["external_id"] == "FAC-EUR-1"

    by_id = client.get(f"/invoices/{created_eur['id']}", headers=AUTH_HEADERS)
    assert by_id.status_code == 200
    assert Decimal(str(by_id.json()["amount_usd"])) == Decimal("110.00")

    missing = client.get("/invoices/9999", headers=AUTH_HEADERS)
    assert missing.status_code == 404


def test_export_invoices_csv_and_json(client: TestClient):
    client.post(
        "/invoices",
        json={
            "external_id": "FAC-EXP-1",
            "client_name": "Export Co",
            "amount": "100000.00",
            "currency": "COP",
            "description": "Servicio mensual",
        },
        headers=AUTH_HEADERS,
    )

    json_resp = client.get("/invoices/export?format=json", headers=AUTH_HEADERS)
    assert json_resp.status_code == 200
    assert len(json_resp.json()) == 1

    csv_resp = client.get("/invoices/export?format=csv", headers=AUTH_HEADERS)
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "invoices.csv" in csv_resp.headers["content-disposition"]

    rows = list(csv.DictReader(io.StringIO(csv_resp.text)))
    assert len(rows) == 1
    assert rows[0]["external_id"] == "FAC-EXP-1"
    assert rows[0]["amount_usd"] == "25.00"