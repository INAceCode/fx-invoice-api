import time
from decimal import Decimal, ROUND_HALF_UP

import httpx


class FXServiceError(Exception):
    pass


class UnsupportedCurrencyError(Exception):
    pass


class FXClient:
    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = 5.0,
        cache_ttl_seconds: int = 600,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.cache_ttl_seconds = cache_ttl_seconds
        self._cache: dict[str, tuple[Decimal, float]] = {}  

    def get_rate_to_usd(self, currency: str) -> Decimal:
        code = currency.strip().upper()
        if code == "USD":
            return Decimal("1")

        if code in self._cache:
            rate, expires_at = self._cache[code]
            if time.monotonic() < expires_at:
                return rate

      
        url = f"{self.base_url}/{code}"
        try:
            response = httpx.get(url, timeout=self.timeout_seconds)
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise FXServiceError(
                f"Error fetching FX rate for {code}: {exc}"
            ) from exc

        if data.get("result") != "success":
            if data.get("error-type") == "unsupported-code":
                raise UnsupportedCurrencyError(
                    f"Unsupported currency code: {code}"
                )
            else:  # alineado con el if de adentro, no con el de afuera
                raise FXServiceError(
                    f"Unexpected response from FX service: {data}"
                )

        raw_rate = data.get("rates", {}).get("USD")
        if raw_rate is None:
            raise FXServiceError(
                f"USD rate not found in FX service response for {code}: {data}"
            )

        rate = Decimal(str(raw_rate))
        self._cache[code] = (rate, time.monotonic() + self.cache_ttl_seconds)
        return rate

    def convert_to_usd(
        self, amount: Decimal, currency: str
    ) -> tuple[Decimal, Decimal]:
        rate = self.get_rate_to_usd(currency)
        amount_usd = (amount * rate).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        return rate, amount_usd

