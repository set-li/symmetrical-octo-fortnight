"""豆包 LLM 客户端：OpenAI 兼容接口，指到火山方舟 endpoint。

设计要点：
- 用 httpx 异步调用；
- 模型 ID 用连字符（doubao-seed-2-1-lite-260915），不是点号；
- thinking 关闭（订单解析不需要深度思考，省 token 降延迟）；
- chat_json 用 response_format=json_object 强制结构化输出。
"""
import json
import re

import httpx

from app.config import settings


async def chat(
    messages: list[dict],
    model: str | None = None,
    temperature: float = 0.1,
    json_mode: bool = False,
) -> str:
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
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()

    return data["choices"][0]["message"]["content"]


async def chat_json(messages: list[dict], **kwargs) -> dict:
    """强制 JSON 输出并解析。仍失败则抛出，交给上层降级人工。"""
    text = await chat(messages, json_mode=True, **kwargs)
    # 容错：剥掉 markdown 代码块包裹
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    return json.loads(text)
