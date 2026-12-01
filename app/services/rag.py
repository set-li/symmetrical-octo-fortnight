"""RAG 客服：关键词检索知识库 + Prompt 约束生成。

第一版零依赖：用字符 bigram 重叠做评分，不引入 embedding/向量库。
面试时能讲清每一步在干嘛；后续可换豆包 embedding + 向量库，只需替换 retrieve()。
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import KnowledgeChunk
from app.services.doubao_client import chat

# 检索Top-K 和最低分阈值：低于阈值判定"知识库没有"，直接说不知道
TOP_K = 3
MIN_SCORE = 0.25

# 停用词： these 常见虚词重叠会造成假命中（如"隔壁卖菜的是谁"误命中"里脊肉能做什么菜"）
STOPWORDS = {"的", "了", "是", "在", "我", "你", "他", "她", "它", "们", "和", "有", "吗", "呢", "啊", "这", "那", "个", "什", "么", "怎", "样", "谁", "多", "少", "请", "问", "一", "下"}


def _bigrams(text: str, drop_stopwords: bool = False) -> set[str]:
    """中文按字符 bigram 切分。drop_stopwords 时剔除含虚词的 bigram，避免假命中。"""
    text = "".join(ch for ch in text.lower() if ch.strip())
    grams = {text[i:i + 2] for i in range(len(text) - 1)} if len(text) >= 2 else ({text} if text else set())
    if drop_stopwords:
        grams = {g for g in grams if not any(ch in STOPWORDS for ch in g)}
    return grams


def _score(query: str, chunk: KnowledgeChunk) -> float:
    """关键词评分：过滤虚词后的 bigram 重合比例，问题/标签命中额外加权。"""
    q = _bigrams(query, drop_stopwords=True)
    if not q:
        return 0.0
    haystack = f"{chunk.question} {chunk.tags or ''} {chunk.answer}"
    h = _bigrams(haystack, drop_stopwords=True)
    qh = _bigrams(f"{chunk.question} {chunk.tags or ''}", drop_stopwords=True)
    overlap = len(q & h)
    bonus = len(q & qh) * 0.15
    # 标签关键词在问句里完整出现 → 意图强匹配，额外加权
    # 解决"今天排骨多少钱"被"排骨"带偏到"煲汤排骨"这类问题
    tag_bonus = 0.0
    for tag in (chunk.tags or "").split(","):
        tag = tag.strip()
        if len(tag) >= 2 and tag in query:
            tag_bonus += 0.3
    return overlap / len(q) + bonus + tag_bonus


def retrieve(db: Session, query: str, top_k: int = TOP_K) -> list[KnowledgeChunk]:
    """从知识库检索最相关的 K 条，低于阈值返回空。"""
    chunks = list(db.scalars(select(KnowledgeChunk)))
    scored = [(_score(query, c), c) for c in chunks]
    scored = [(s, c) for s, c in scored if s >= MIN_SCORE]
    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:top_k]]


SYSTEM_PROMPT = """你是猪肉摊的客服助手。严格按下面的规则回答顾客问题：

【知识库片段】
{context}

【规则 - 必须遵守】
1. 只根据上面的知识库片段回答，绝对不要用自己的常识补充，不要编造。
2. 知识库里没有的信息（尤其是**具体价格数字**），直接回答："这个我不太清楚，具体请直接问摊主。"
3. 不要承诺知识库里没写的优惠、送货、时间、价格。
4. 回答要简短口语化，1~3 句话，像摊主本人在说话。
5. 顾客只是打招呼（如"你好"）就简单问好，不用硬套知识库。"""


async def answer(db: Session, question: str) -> dict:
    """RAG 问答：检索 → 拼 Prompt → 豆包生成。

    返回 dict：answer / sources（命中的知识库问题）/ from_knowledge（是否命中）
    """
    question = question.strip()
    if not question:
        return {"answer": "请问想了解什么？", "sources": [], "from_knowledge": False}

    chunks = retrieve(db, question)
    if not chunks:
        # 检索不到：不调 LLM，直接兜底答复（省钱且绝不瞎编）
        return {
            "answer": "这个我不太清楚，具体请直接问摊主。",
            "sources": [],
            "from_knowledge": False,
        }

    context = "\n".join(
        f"[{i+1}] 问：{c.question}\n   答：{c.answer}" for i, c in enumerate(chunks)
    )
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT.format(context=context)},
        {"role": "user", "content": f"顾客问：{question}"},
    ]
    try:
        reply = await chat(messages, model="doubao-seed-2-1-pro-260915", temperature=0.3)
    except Exception:
        # LLM 挂了也不瞎编，降级到知识库原文
        reply = chunks[0].answer

    return {
        "answer": reply,
        "sources": [c.question for c in chunks],
        "from_knowledge": True,
    }
