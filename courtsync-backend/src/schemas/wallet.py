from pydantic import BaseModel, Field


class WalletTopupIn(BaseModel):
    amount: float = Field(..., gt=0)
