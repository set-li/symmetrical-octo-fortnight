"""豆包 LLM 客户端：OpenAI 兼容接口，指到火山方舟 endpoint。

设计要点：
- 用 httpx 异步调用；
- 模型 ID 用连字符（doubao-seed-2-1-lite-260915），不是点号；
- thinking 关闭（订单解析不需要深度思考，省 token 降延迟）。
"""
import httpx

from app.config import settings


async def chat(messages: list[dict], model: str | None = None, temperature: float = 0.1) -> str:
    """调用 chat/completions，返回 message.content。"""
    model = model or settings.ARK_MODEL_LITE
    if not settings.ARK_API_KEY:
        raise RuntimeError("ARK_API_KEY 未配置，请复制 .env.example 为 .env 并填入 Key")

    url = f"{settings.ARK_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.ARK_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "thinking": {"type": "disabled"},  # 解析订单不需要深度思考
    }

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()

    return data["choices"][0]["message"]["content"]
