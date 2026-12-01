"""RAG 客服测试：检索逻辑 + '不知道就不知道'兜底（mock LLM，不花钱）。"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import KnowledgeChunk
from app.services import rag

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSessionLocal = sessionmaker(bind=engine)
Base.metadata.create_all(bind=engine)

SAMPLES = [
    KnowledgeChunk(question="炒肉丝用什么肉最好", answer="里脊肉适合炒肉丝", tags="选肉,炒肉丝,里脊肉"),
    KnowledgeChunk(question="五花肉和梅花肉哪个炖汤好", answer="炖汤用梅花肉", tags="选肉,炖汤,五花肉,梅花肉"),
    KnowledgeChunk(question="预订后什么时候能取货", answer="次日早上取货", tags="取货,预订,时间"),
    KnowledgeChunk(question="今天肉多少钱一斤", answer="价格请问摊主", tags="价格,当天价"),
]

with TestingSessionLocal() as db:
    db.add_all(SAMPLES)
    db.commit()


def test_retrieve_hits_right_chunk():
    db = TestingSessionLocal()
    hits = rag.retrieve(db, "炖汤用五花肉还是梅花肉好")
    assert hits
    assert any("炖汤" in c.question for c in hits)
    db.close()


def test_retrieve_price_question():
    db = TestingSessionLocal()
    hits = rag.retrieve(db, "今天排骨多少钱一斤")
    assert hits
    assert any("价格" in c.tags for c in hits)
    db.close()


@pytest.mark.asyncio
async def test_no_hit_returns_dont_know(monkeypatch):
    """知识库没有的问题 → 不调 LLM，直接说不知道"""
    async def fake_chat(*args, **kwargs):
        raise AssertionError("知识库没命中时不该调用 LLM")

    monkeypatch.setattr(rag, "chat", fake_chat)
    db = TestingSessionLocal()
    result = await rag.answer(db, "你们家隔壁卖菜的是谁")
    assert "问摊主" in result["answer"]
    assert result["from_knowledge"] is False
    assert result["sources"] == []
    db.close()


@pytest.mark.asyncio
async def test_hit_uses_knowledge_and_llm(monkeypatch):
    """命中知识库 → 调 LLM，且 Prompt 里带知识库内容"""
    captured = {}

    async def fake_chat(messages, **kwargs):
        captured["system"] = messages[0]["content"]
        return "炖汤建议用梅花肉，肉嫩不柴。"

    monkeypatch.setattr(rag, "chat", fake_chat)
    db = TestingSessionLocal()
    result = await rag.answer(db, "炖汤买什么肉")
    assert "梅花肉" in result["answer"]
    assert result["from_knowledge"] is True
    assert result["sources"]
    assert "知识库片段" in captured["system"]
    assert "不要编造" in captured["system"]
    db.close()


@pytest.mark.asyncio
async def test_llm_failure_degrades_to_knowledge_text(monkeypatch):
    """LLM 挂了 → 降级返回知识库原文，不瞎编"""
    async def fake_chat(*args, **kwargs):
        raise RuntimeError("API 挂了")

    monkeypatch.setattr(rag, "chat", fake_chat)
    db = TestingSessionLocal()
    result = await rag.answer(db, "炒肉丝用什么肉")
    assert result["answer"]  # 有答案
    assert result["from_knowledge"] is True
    db.close()
