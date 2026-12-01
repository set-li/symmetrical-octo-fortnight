"""订单解析 Agent：顾客一句话 → 结构化订单草稿。

防错单三件套：
1. 置信度 < 阈值 → need_confirm=True，转人工确认
2. 品名不在当日 SKU 列表 → 进 unmatched，不硬猜
3. LLM 输出经 Pydantic 二次校验，失败降级人工（最多重试 1 次）

设计取舍：不用 LangChain，手写 Prompt + JSON 校验，面试能讲清每一步。
"""
from datetime import date, timedelta

from pydantic import ValidationError

from app.schemas import AgentOrderDraft, AgentOrderItem
from app.services.doubao_client import chat_json

# 低于此置信度转人工确认
CONFIDENCE_THRESHOLD = 0.75
# 最多重试次数（校验失败时）
MAX_RETRY = 1


def _build_system_prompt(sku_names: list[str], today: str) -> str:
    """把当日真实 SKU 注入 Prompt——这是"不硬猜"的关键。"""
    sku_list = "、".join(sku_names) if sku_names else "（无在售商品）"
    return f"""你是猪肉摊的订单解析助手。把顾客的自然语言消息解析成结构化订单 JSON。

今天是 {today}。当日可售商品（SKU）：{sku_list}

严格按以下 JSON 格式输出，不要输出任何其他文字：
{{
  "items": [
    {{"product_name": "商品名", "quantity": 数量(数字), "note": "加工要求，如剁小块/切薄片，没有就null"}}
  ],
  "pickup_date": "取货日期 YYYY-MM-DD，顾客说明天/后天/具体日期时填写，没说就null",
  "confidence": 0到1之间的置信度数字,
  "unmatched": ["顾客提到但不在SKU列表里的商品名"],
  "need_confirm": true或false
}}

规则（必须遵守）：
1. product_name 必须是上面的 SKU 原名之一，禁止猜测、禁止改写、禁止同义词替换。
2. 只有字面完全一致或公认同义词（如"里脊"="里脊肉"）才能匹配 SKU。方言、俗称、谐音词（如"供嘴""圆子"）如果不在 SKU 列表里，一律放进 unmatched，绝对禁止猜测成别的商品。宁可转人工，不要硬猜。
3. 数量统一换算成"斤"的数字（"半斤"=0.5，"两斤"=2）；顾客说"两个猪蹄"这种按个卖的，数量就填 2。
4. 加工要求（剁小块、切薄片、中粗、切丝等）放进 note 字段，不要塞进 product_name。
5. confidence：确定的给 0.9 以上；有模糊、缺数量、别名拿不准的给 0.6~0.8；完全猜不出给 0.3 以下。
6. need_confirm：只要 confidence < 0.75 或 unmatched 非空，就必须为 true。
7. 一次消息里多个商品要拆成多个 item。
8. 顾客只是问问题（如"五花肉多少钱"）不是下单，items 填空数组，confidence 给 0.5。"""


def _default_dates() -> tuple[str, str, str]:
    today = date.today()
    tomorrow = today + timedelta(days=1)
    day_after = today + timedelta(days=2)
    return today.isoformat(), tomorrow.isoformat(), day_after.isoformat()


async def parse_order(
    message: str,
    sku_names: list[str],
    today: str | None = None,
) -> AgentOrderDraft:
    """解析一条顾客消息，返回经过校验的订单草稿。

    Args:
        message: 顾客原话
        sku_names: 当日真实在售 SKU 名称列表（从数据库读）
        today: 今天日期 YYYY-MM-DD，默认系统当天

    Returns:
        AgentOrderDraft：校验通过的草稿；失败时返回 need_confirm=True 的空草稿
    """
    if not message or not message.strip():
        return AgentOrderDraft(items=[], confidence=0.0, need_confirm=True)

    today = today or date.today().isoformat()
    t, tm, da = _default_dates()
    system_prompt = _build_system_prompt(sku_names, today)
    # 把日期含义明确告诉模型（相对日期换算容易错）
    user_content = f"顾客消息：{message}\n（日期参考：今天={t}，明天={tm}，后天={da}）"

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content},
    ]

    for attempt in range(MAX_RETRY + 1):
        try:
            raw = await chat_json(messages)
            draft = AgentOrderDraft.model_validate(raw)
            return _post_validate(draft, sku_names)
        except (ValidationError, ValueError, KeyError) as e:
            if attempt == MAX_RETRY:
                # 重试仍失败：降级人工，不瞎返回
                return AgentOrderDraft(
                    items=[],
                    confidence=0.0,
                    unmatched=[message],
                    need_confirm=True,
                )
            # 第一次失败：把错误反馈给模型再试一次
            messages.append({"role": "assistant", "content": str(raw)})
            messages.append({
                "role": "user",
                "content": f"你的输出校验失败：{e}。请严格按 JSON 格式重新输出，不要其他文字。",
            })

    # 理论上到不了这里
    return AgentOrderDraft(items=[], confidence=0.0, need_confirm=True)


def _post_validate(draft: AgentOrderDraft, sku_names: list[str]) -> AgentOrderDraft:
    """二次校验：品名不在 SKU 的挪进 unmatched；低置信度强制转人工。"""
    sku_set = set(sku_names)
    items: list[AgentOrderItem] = []
    unmatched = list(draft.unmatched)

    for item in draft.items:
        if item.product_name in sku_set:
            items.append(item)
        else:
            # 不硬猜：不在列表的品名进 unmatched
            if item.product_name not in unmatched:
                unmatched.append(item.product_name)

    need_confirm = draft.need_confirm or draft.confidence < CONFIDENCE_THRESHOLD or bool(unmatched)

    return AgentOrderDraft(
        items=items,
        pickup_date=draft.pickup_date,
        confidence=draft.confidence,
        unmatched=unmatched,
        need_confirm=need_confirm,
    )
