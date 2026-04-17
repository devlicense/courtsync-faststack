from pydantic import BaseModel


class SlotGenerateIn(BaseModel):
    courtId: str
    startDate: str
    endDate: str
