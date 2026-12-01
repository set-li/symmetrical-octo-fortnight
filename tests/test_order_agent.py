"""订单解析 Agent 单元测试：mock LLM，只验证防错逻辑，不花钱。"""
import pytest

from app.schemas import AgentOrderDraft
from app.services import order_agent
from app.services.order_agent import _post_validate, parse_order

SKU = ["排骨", "五花肉", "梅花肉", "里脊肉", "前腿肉馅"]


def test_low_confidence_forces_confirm():
    """防错①：置信度低于阈值 → 强制转人工"""
    draft = AgentOrderDraft(
        items=[{"product_name": "排骨", "quantity": 2.0}],
        confidence=0.5,
        need_confirm=False,
    )
    result = _post_validate(draft, SKU)
    assert result.need_confirm is True


def test_unmatched_product_goes_to_unmatched():
    """防错②：品名不在 SKU → 进 unmatched，不硬猜"""
    draft = AgentOrderDraft(
        items=[
            {"product_name": "排骨", "quantity": 2.0},
            {"product_name": "供嘴", "quantity": 1.0},  # 不在 SKU
        ],
        confidence=0.95,
    )
    result = _post_validate(draft, SKU)
    assert len(result.items) == 1
    assert result.items[0].product_name == "排骨"
    assert "供嘴" in result.unmatched
    assert result.need_confirm is True  # unmatched 非空也要转人工


@pytest.mark.asyncio
async def test_invalid_json_degrades_to_manual(monkeypatch):
    """防错③：LLM 输出非法 JSON，重试仍失败 → 降级人工空草稿"""
    async def fake_chat_json(*args, **kwargs):
        return {"garbage": "不是订单结构"}

    monkeypatch.setattr(order_agent, "chat_json", fake_chat_json)
    result = await parse_order("明天两斤排骨", SKU)
    assert result.need_confirm is True
    assert result.items == []


@pytest.mark.asyncio
async def test_successful_parse(monkeypatch):
    """正常解析：结构化输出 + 二次校验通过"""
    async def fake_chat_json(*args, **kwargs):
        return {
            "items": [
                {"product_name": "排骨", "quantity": 2.0, "note": "剁小块"},
                {"product_name": "五花肉", "quantity": 1.0, "note": None},
            ],
            "pickup_date": "2026-12-02",
            "confidence": 0.95,
            "unmatched": [],
            "need_confirm": False,
        }

    monkeypatch.setattr(order_agent, "chat_json", fake_chat_json)
    result = await parse_order("明天两斤排骨剁小块，再来一斤五花肉", SKU)
    assert result.need_confirm is False
    assert len(result.items) == 2
    assert result.items[0].note == "剁小块"
    assert result.pickup_date == "2026-12-02"
