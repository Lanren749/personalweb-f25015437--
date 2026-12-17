# MVP：仓储高峰补员与班次交接 · 业务核对助手

课程要求对应的四个工程点：

| 课程要求 | 本目录实现 |
| --- | --- |
| FastAPI | `app/main.py`，提供工单、知识库、图谱、审计、Harness、调用日志与运行指标接口 |
| Harness | `app/harness.py` + `tests/`，48 个 pytest 用例与 1 套评估指标 |
| 知识库 RAG、LLM Wiki（知识图谱） | `app/kb.py`（BM25 + 抽取式回答 + 拒答）、`app/graph.py`（图谱与 Wiki 词条） |
| 可选真实 LLM | `app/llm.py`（OpenAI 兼容，引用校验 + 失败回退 + 调用留痕） |
| 权限：管理员（SaaS）、用户（分层） | `app/auth.py`，6 类角色 + 租户隔离 + 职责分离 + 哈希链审计 |

## 部署地址

| 环境 | 地址 | 说明 |
| --- | --- | --- |
| 公网（已部署） | <http://124.220.162.201:8000/> | 腾讯云轻量 + systemd（服务名 `wms-mvp`），同机 llama.cpp（Qwen2.5-0.5B-Instruct） |
| 接口文档 | <http://124.220.162.201:8000/docs> | Swagger UI，可在线试接口 |
| 本地 | <http://127.0.0.1:8000> | `./run.sh` 启动后访问 |

## 依赖清单

| 依赖 | 版本 | 用途 |
| --- | --- | --- |
| Python | 3.10+（公网为 3.10.12，本机测试 3.12） | 运行时 |
| fastapi | `>=0.110,<1.0` | Web 框架与自动接口文档 |
| uvicorn[standard] | `>=0.27` | ASGI 服务 |
| httpx | `>=0.27` | 调用 OpenAI 兼容模型接口 |
| pytest | `>=7.4` | 测试 |

无需数据库、前端构建或向量模型；公网部署另装 llama.cpp（`llama_cpp.server`）与 Qwen2.5-0.5B-Instruct GGUF 模型，它不属于本目录的 Python 依赖，未启动时自动回退抽取式回答。

## 快速开始

```bash
cd mvp
./run.sh                 # 自动建 .venv、装依赖并启动
# 或
make run
```

浏览器访问 http://127.0.0.1:8000 。

## 可选：接入真实 LLM

默认抽取式回答，不需要模型即可运行全部测试。配置后可在“知识库问答”页切换：

```bash
export FSG_LLM_ENABLED=1
export FSG_LLM_BASE_URL=http://127.0.0.1:11434/v1   # Ollama
export FSG_LLM_MODEL=qwen2.5:0.5b
./run.sh
```

云端 OpenAI 兼容服务只需把 `FSG_LLM_BASE_URL`、`FSG_LLM_MODEL`、`FSG_LLM_API_KEY` 换成对应值。`GET /api/llm/status` 返回启用状态与模型名，不返回 Key 明文。

演示账号：

| 账号 | 密码 | 角色 | 说明 |
| --- | --- | --- | --- |
| admin | admin123 | 管理员（SaaS） | 跨租户、用户管理、重置演示数据 |
| gu.minglan | demo123 | 业务管理员 | 本租户全部工单、知识库与图谱维护 |
| lin.yizhou | demo123 | 排期协调员 | 创建、提交、交接 |
| tang.yingqiu | demo123 | 排期协调员 | 同上 |
| fu.jing | demo123 | 质量复核 | 审批、审计查看 |
| qin.rui | demo123 | 一线经办人 | 仅本人范围工单 |
| ye.shu | demo123 | 只读用户 | 只读查看 |

## 运行测试与 Harness

```bash
cd mvp
make check
# 等价于
python3 -m pytest -q
python3 -m app.harness
```

当前结果：`48 passed`；Harness 31 项检查全部通过，检索首位命中率 0.9、引用覆盖率 1.0、拒答准确率 1.0、抽取式回答率 1.0。

## 真实模型调用与运行指标（测试留证用）

| 能力 | 接口 | 说明 |
| --- | --- | --- |
| 模型调用日志 | `GET /api/llm/calls?limit=20` | 每次尝试都留痕：时间、模型、耗时、HTTP 状态、Token、状态与回退原因 |
| 运行耗时指标 | `GET /api/metrics` | 请求总数、5xx 计数、P50/P95/最大耗时、运行时长 |
| 单次响应耗时 | 响应头 `X-Process-Time-Ms` | 每个接口都返回，便于浏览器/curl 直接记录 |
| 问答耗时 | `POST /api/kb/ask` 返回 `elapsed_ms` 与 `llm_call` | 本次问答用到的调用记录一并返回，页面可同框截图 |

“知识库问答”页回答结果下方就是“模型调用日志”表，模型返回内容与调用记录同屏，可直接作为真实调用核验的截图证据。

## 核心业务规则

1. **缺口三分法**：覆盖缺口 = 需求 − 可立即上岗；培训缺口 = min(可培训人数, 覆盖缺口)；技能缺口 = 覆盖缺口 − 培训缺口。三者不得合并。
2. **证书拦截**：叉车证过期或无证人员标记为“不可上岗（证书问题）”，不得进入可立即上岗名单。
3. **交接四类必填**：未完成事项（含库位/单据号）、设备与工具、异常与风险、确认人；缺一项不能完成责任转移。
4. **职责分离**：提交人不能审批自己的工单；审批必须由质量复核或业务管理员完成。
5. **审计五要素**：操作者、时间、动作、对象、前后值/理由，使用 SHA-256 哈希链串联。
6. **知识库不编造**：只引用已入库段落；检索覆盖不足时拒答，并列出需要补充的资料。

## 目录

```
mvp/
├── app/
│   ├── main.py        FastAPI 路由与接口
│   ├── auth.py        认证、RBAC、会话
│   ├── domain.py      缺口分解、人员匹配、交接校验
│   ├── kb.py          中文 BM25 检索、抽取式回答、拒答
│   ├── graph.py       知识图谱与 Wiki 词条
│   ├── harness.py     自动检查与指标
│   ├── llm.py         可选 LLM 调用与引用校验
│   └── store.py       JSON 持久化、哈希链审计
├── data/
│   ├── kb/            5 份知识库文档（规则、口径、交接、权限、背景）
│   ├── graph.json     25 个节点、30 条关系的业务图谱
│   ├── roster.json    14 名合成候选人
│   ├── tickets.json   种子工单（38 人高峰补员）
│   └── users.json     演示账号（密码已哈希）
├── static/            单页前端（原生 JS，无构建步骤）
├── tests/             33 个接口与业务用例 + 评估集
└── requirements.txt
```

## 主要接口

| 方法 | 路径 | 权限 |
| --- | --- | --- |
| POST | `/api/auth/login` | 公开 |
| GET | `/api/me` | 登录 |
| GET | `/api/tickets` | ticket:read |
| POST | `/api/tickets` | ticket:create |
| POST | `/api/tickets/{id}/submit` | ticket:submit（创建人） |
| POST | `/api/tickets/{id}/review` | ticket:review（非创建人） |
| POST | `/api/tickets/{id}/handover` | ticket:handover（交接完整） |
| GET | `/api/tickets/{id}/candidates` | ticket:read |
| POST | `/api/kb/ask` | kb:read |
| GET | `/api/llm/status` | 登录 |
| GET | `/api/llm/calls` | 登录 |
| GET | `/api/metrics` | 登录 |
| GET | `/api/graph`、`/api/wiki/{id}` | graph:read |
| GET | `/api/audit` | audit:read |
| GET | `/api/harness/run` | 登录 |

完整 OpenAPI 见 <http://127.0.0.1:8000/docs> 或公网 <http://124.220.162.201:8000/docs> 。

## 边界与限制

- 数据全部为合成演练数据，不对应真实员工、客户或合同；
- 知识库为 5 份课程文档，检索为 BM25，不是生产级向量检索；
- 人员匹配只做规则打分，不做自动派岗；
- 身份认证为演示级内存会话，未接入企业 SSO；
- 未接入真实 WMS、候选人库、培训台账；
- 公网模型的 `qwen2.5:0.5b` 体量小，回答质量有限，且必须带引用才采纳，否则自动回退抽取式；
- 未实现知识库在线编辑、租户自助开通、邮件通知等生产功能。

## AI 辅助说明

本目录代码与文档由 AI 编程助手辅助生成，已在 `../docs/` 中说明辅助范围。使用者应逐项运行测试、理解规则、自行修改后再提交；AI 辅助不代表本人已独立完成或老师已验收。
