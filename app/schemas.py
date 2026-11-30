"""Pydantic：请求/响应校验 + Agent 输出二次校验。"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# ---------- 商品 ----------
class ProductBase(BaseModel):
    name: str
    price: float = Field(ge=0)
    unit: str = "斤"
    stock_note: str | None = None
    is_active: bool = True


class ProductCreate(ProductBase):
    pass


class ProductOut(ProductBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ---------- 订单明细 ----------
class OrderItemBase(BaseModel):
    product_name: str
    quantity: float = Field(gt=0)
    unit_price: float = Field(ge=0, default=0.0)
    note: str | None = None


class OrderItemOut(OrderItemBase):
    id: int
    product_id: int | None = None

    model_config = ConfigDict(from_attributes=True)


# ---------- 订单 ----------
class OrderCreate(BaseModel):
    wechat_id: str
    nickname: str | None = None
    raw_message: str | None = None
    pickup_date: str | None = None
    note: str | None = None
    need_confirm: bool = False  # 低置信度转人工确认
    items: list[OrderItemBase] = Field(min_length=1)


class OrderOut(BaseModel):
    id: int
    status: str
    need_confirm: bool
    wechat_id: str = ""
    nickname: str | None = None
    raw_message: str | None
    pickup_date: str | None
    note: str | None
    created_at: datetime
    items: list[OrderItemOut] = []

    model_config = ConfigDict(from_attributes=True)


class OrderStatusUpdate(BaseModel):
    status: str = Field(pattern=r"^(pending|prepared|done|cancelled)$")


# ---------- Agent 输出（防错单校验用） ----------
class AgentOrderItem(BaseModel):
    product_name: str  # 原始品名，不在 SKU 列表的进 unmatched
    quantity: float = Field(gt=0)
    note: str | None = None


class AgentOrderDraft(BaseModel):
    """LLM 结构化输出 → Pydantic 二次校验。校验失败转人工。"""
    items: list[AgentOrderItem]
    pickup_date: str | None = None
    confidence: float = Field(ge=0, le=1)
    unmatched: list[str] = []  # 品名不在当日 SKU 列表里的，不硬猜
    need_confirm: bool = False
