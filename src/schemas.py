from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

class InvoiceCreate(BaseModel):
    external_id: str = Field(..., min_length=3, max_length=64)
    client_name: str = Field(..., min_length=2, max_length=120)
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(..., min_length=3, max_length=3)
    description: str | None = Field(None, max_length=255)
    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if len(cleaned) != 3 or not cleaned.isalpha():
            raise ValueError("Currency must be a 3-letter alphabetic code.")
        return cleaned

class InvoiceResponse(BaseModel):
    id: int
    external_id: str
    client_name: str
    original_amount: Decimal 
    original_currency: str 
    fx_rate: Decimal 
    amount_usd: Decimal 
    description: str | None
    created_at: datetime
    
        
        
    
