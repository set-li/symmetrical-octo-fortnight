"""AI 接口：订单解析 Agent + RAG 客服。D5~9 核心亮点。"""
from fastapi import APIRouter

router = APIRouter(prefix="/agent", tags=["AI"])


@router.post("/parse")
def parse_order():
    """自然语言 → JSON 订单草稿（Prompt 注入当日 SKU 列表）。

    防错单三件套：置信度阈值转人工 / 品名不在列表进 unmatched / Pydantic 二次校验。
    """
    return {"note": "D5~7 实现", "endpoint": "POST /agent/parse"}


@router.post("/chat")
def chat():
    """RAG 客服：只按知识库回答，不知道就说不知道。"""
    return {"note": "D8~9 实现", "endpoint": "POST /agent/chat"}
