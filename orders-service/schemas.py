from pydantic import BaseModel, Field

class OrderCreate(BaseModel):
    user_id: int
    item: str = Field(..., min_length=1, max_length=100, examples=["pizza"])
    qty: int = Field(..., gt=0, examples=[2])

class OrderResponse(BaseModel):
    user_id: int
    item: str
    total_qty: int

class OrderListResponse(BaseModel):
    user_id: int
    orders: dict[str, int]