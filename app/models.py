from datetime import datetime

from pydantic import BaseModel, Field


class OrderIn(BaseModel):
    student_id: str = Field(pattern=r"^[A-Za-z0-9]{4,20}$", examples=["s2024017"])
    item: str = Field(min_length=1, max_length=50, examples=["borscht"])
    pickup_slot: str = Field(pattern=r"^\d{2}:\d{2}$", examples=["12:30"])


class Order(OrderIn):
    id: int
    status: str
    created_at: datetime
