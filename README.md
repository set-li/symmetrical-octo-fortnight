# 猪肉摊智能经营系统

> 定位：计算机大四求职项目 + 家里摊位的真实工具。
> 一句话目标：**顾客微信发一句话 → 系统自动解析成订单 → 摊主看板备货 → 数据反哺经营。**

顾客在微信里说「明天早上两斤排骨剁小块」，系统解析成结构化订单，低置信度转人工确认；摊主手机上看到订单列表、一键标记「已备好」；近 7 日销量/营业额/复购率指导进货。

---

## 技术栈

| 层 | 选型 |
| --- | --- |
| 语言 | Python 3.11 |
| Web 框架 | FastAPI（自带 /docs、异步、Pydantic 校验） |
| ORM/数据库 | SQLAlchemy 2.0 + SQLite（起步）→ MySQL（上线） |
| 大模型 | 豆包（火山方舟 Ark API，OpenAI 兼容接口） |
| HTTP 客户端 | httpx（异步） |
| 前端 | Vue3 + Element Plus / Vite，PWA 添加到主屏幕 |
| 部署 | Docker + Nginx + 云服务器 |
| 版本管理 | Git + GitHub |

**为什么不用 LangChain**：Agent 解析就是一个 Prompt + JSON 校验，RAG 就是检索 + 拼接，手写 200 行以内，面试时能讲清每一步原理，而不是只会调框架。

---

## 目录结构

```
pork-stall-system/
├── app/
│   ├── main.py          # FastAPI 入口、路由注册、CORS
│   ├── config.py        # 配置（ARK_API_KEY 走 .env，不进 Git）
│   ├── database.py      # SQLAlchemy 会话
│   ├── models.py        # ORM：Product / Customer / Order / OrderItem / KnowledgeChunk
│   ├── schemas.py       # Pydantic：请求/响应/Agent 输出校验
│   ├── routers/         # products / orders / agent / stats（接口层，薄）
│   └── services/        # doubao_client / order_agent / rag（业务层）
├── web/                 # Vue3 摊主端 H5（PWA）
├── scripts/             # seed_data.py（商品+知识库初始化）
├── tests/               # Agent 解析准确率测试集（30 条真实消息）
├── requirements.txt
├── .env.example
└── README.md
```

分层原则：**路由只做参数处理，逻辑全在 services，AI 模块可整体替换**（今天豆包、明天换通义只改 client）。

---

## 架构与数据流

```
顾客微信消息（剪贴板导入）
        │
        ▼
POST /agent/parse  ── 注入当日 SKU 列表 ──┐
        │                                  │
        ▼                                  ▼
  豆包 LLM（lite）                  Pydantic 二次校验
        │                                  │
        └──── JSON 订单草稿 ────────────────┤
                    │                       │
          置信度低 / 品名 unmatched ──► 转人工确认
                    │
                    ▼
          落单 → 状态机 pending → prepared → done
                    │
                    ▼
          /stats 看板：销量 / 营业额 / 复购率
```

防错单三件套：**置信度阈值转人工 + 品名不在 SKU 进 unmatched 不硬猜 + Pydantic 二次校验**。

---

## 本地运行

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置环境变量（复制模板，填入你的火山方舟 API Key）
cp .env.example .env
# 编辑 .env，填入 ARK_API_KEY

# 3. 初始化商品与知识库数据
python scripts/seed_data.py

# 4. 启动服务
uvicorn app.main:app --reload

# 5. 打开页面 / 接口文档
# 摊主端看板：  http://127.0.0.1:8000/
# 顾客下单页：  http://127.0.0.1:8000/web/order.html
# 接口文档：    http://127.0.0.1:8000/docs
# 手机同 WiFi 访问：把 127.0.0.1 换成电脑的局域网 IP（ipconfig 查 IPv4 地址）

# 6. 量 Agent 解析准确率（真实调用豆包，31 条测试集）
python scripts/eval_accuracy.py
```

> ⚠️ 模型 ID 用**连字符**：`doubao-seed-2-1-lite-260915`，不是点号。

> 💡 前端零构建：Vue3 已放在 `web/vendor/`，改完 HTML/CSS 刷新浏览器即可，无需 npm install / build。PWA 需在 localhost 或 https 下才能"添加到主屏幕"。

---

## 开发路线（15 天冲刺）

- [x] D1 方舟开通、拿 Key、curl 跑通第一条请求；Git 建仓
- [x] D2 FastAPI 骨架 + 数据库建模 + 商品 CRUD
- [x] D3~4 订单 CRUD + 状态机 + 顾客归一
- [x] D5~7 豆包订单解析 Agent（核心周）— 准确率 **93.5%**（29/31）
- [x] D8~9 RAG 客服 + 知识库 27 条（关键词检索 + 防瞎编）
- [x] D10~12 Vue3 摊主端 + 顾客下单 H5 + 手机适配 + PWA（零构建，Vue 本地引入）
- [ ] D13 内网穿透先上线（正式服务器等备案）
- [ ] D14~15 修 bug + README/简历话术

---

## 简历话术（面试照这个讲）

**项目定位**：独立设计并开发猪肉摊智能经营系统，将大模型能力落地到真实经营场景，解决漏单、错单、重复答疑的痛点。

**技术亮点**：
1. 基于火山方舟 OpenAI 兼容接口封装 LLM 客户端（JSON mode + 关闭 thinking 降成本），实现自然语言到结构化订单的解析；
2. 设计防错单机制——置信度 <0.75 转人工、未知 SKU / 方言词进 unmatched 不硬猜、Pydantic 二次校验 + 失败降级，把 AI 不确定性控在可控范围；
3. 用 31 条真实顾客聊天语料（含方言、简写、多商品一句话）做测试集，解析准确率 **93.5%**；发现并修复"肉馅"SKU 缺失导致的硬猜问题——**数据反哺模型**的真实迭代案例；
4. 状态机管理订单全生命周期，SQLite 起步、连接串切换即可迁移 MySQL；
5. 手写 RAG 客服：27 条知识库 + 字符 bigram 关键词检索（零依赖）+ 停用词过滤与标签意图加权，解决虚词假命中和价格问题被带偏的 bug；检索不到直接答「不知道」不调 LLM，价格类问题统一引导问摊主，杜绝价格幻觉；
6. 轻全栈闭环：FastAPI 同时提供 API 与静态 H5——摊主端（订单状态机操作 + 经营看板 + 一键改价）与顾客端（一句话 → AI 解析 → 确认 → 建单），Vue3 本地引入零构建，Service Worker 网络优先缓存实现 PWA 添加到主屏；Docker + Nginx 部署。

**讲故事公式**：真实痛点 → 方案取舍（为什么不用 LangChain、为什么要人工确认兜底）→ 量化结果（真实单量 / 解析准确率 / 错单率变化）→ 迭代改进。

**量化数据来自运营期**：真实顾客下单 ≥30 单、AI 解析准确率 ≥90%、稳定运行 2 周以上——上线运营 2~4 周后回填。
