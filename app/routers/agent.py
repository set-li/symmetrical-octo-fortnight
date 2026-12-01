"""AI 接口：订单解析 Agent（已实现）+ RAG 客服（阶段3）。"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Product
from app.schemas import AgentOrderDraft
from app.services.order_agent import parse_order

router = APIRouter(prefix="/agent", tags=["AI"])


class ParseRequest(BaseModel):
    message: str = Field(min_length=1, description="顾客原话，如'明天两斤排骨剁小块'")


@router.post("/parse", response_model=AgentOrderDraft, summary="订单解析 Agent")
async def parse_endpoint(payload: ParseRequest, db: Session = Depends(get_db)):
    """自然语言 → JSON 订单草稿。

    Prompt 注入当日真实在售 SKU，防错单三件套：
    置信度阈值转人工 / 品名不在列表进 unmatched / Pydantic 二次校验。
    """
    # 只注入在售 SKU——这是"不硬猜"的输入边界
    sku_names = list(db.scalars(
        select(Product.name).where(Product.is_active.is_(True)).order_by(Product.id)
    ))
    try:
        return await parse_order(payload.message, sku_names)
    except Exception as e:
        # LLM 网络/鉴权等异常：明确告诉前端，不静默吞掉
        raise HTTPException(status_code=502, detail=f"AI 解析服务异常：{e}")


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, description="顾客的问题")


@router.post("/chat", summary="RAG 客服问答")
async def chat_endpoint(payload: ChatRequest, db: Session = Depends(get_db)):
    """只按知识库回答；检索不到或没有依据时明确说"不清楚，问摊主"。"""
    from app.services.rag import answer
    return await answer(db, payload.question)
