# 课程项目作业：仓储高峰补员与班次交接

上海杉达学院 · 宋佳威 · 学号 **F2505437** · 班级 **F250117**
课程：开源创新思维 · 大二 · 2026-11-19（2026-12-10 按评审反馈修订）

> **目录说明**：本目录是一个独立、可运行的课程项目作业，代码、文档、证据与报价包都集中在这里。仓库根目录的其他文件夹是个人网站与其他课程作业，不计入本项目工作量。评审请以本目录的 README 与 Git 提交历史为准。

## 0 评审维度对照（2026-12-10 修订）

| 评审维度 | 本次补齐的材料 | 直接证据 |
| --- | --- | --- |
| 业务理解与需求挖掘 | 三份过程文档、六角色访谈、证据编号 | [docs/1-业务挖掘.md](docs/1-业务挖掘.md)、[docs/2-访谈记录.md](docs/2-访谈记录.md)、[docs/3-现场调研分析.md](docs/3-现场调研分析.md) |
| 系统架构与设计 | 分层架构、数据模型、状态机、时序图、接口契约、权限矩阵 | [docs/5-系统架构与数据模型.md](docs/5-系统架构与数据模型.md) |
| 技术实现与代码质量 | 可运行 FastAPI MVP、33 个 pytest 用例、31 项 Harness 检查 | [mvp/](mvp/)、[证据目录](docs/evidence/README.md) |
| 智能体 / AI 应用深度 | 可选真实 LLM 通道（Ollama / DeepSeek / OpenAI 兼容），引用校验与失败回退 | [mvp/app/llm.py](mvp/app/llm.py)、`GET /api/llm/status` |
| 完整性与可运行 | 一键启动脚本、Makefile、CI、运行截图与原始测试输出 | [mvp/run.sh](mvp/run.sh)、[CI](../.github/workflows/ci.yml)、[docs/evidence/](docs/evidence/README.md) |
| 文档与开源规范 | README、架构文档、迭代记录、证据命名规范、MIT LICENSE | [CHANGELOG.md](CHANGELOG.md)、[LICENSE](../LICENSE) |
| 迭代过程 | 分阶段提交：业务挖掘 → MVP → 评审修订 → Issue/PR 修复；提交信息说明改动 | [CHANGELOG.md](CHANGELOG.md)、Git 提交历史、[Issue #1](https://github.com/Lanren749/personalweb-f25015437--/issues/1)、[PR #2](https://github.com/Lanren749/personalweb-f25015437--/pull/2) |

## 1 这份作业要做什么

老师的要求可以拆成三组：

**第一组：三份过程文档 + 四份原有资料**

1. `1业务挖掘.md` —— 判断这个问题是否值得立项；
2. `2访谈记录.md` —— 六个角色的现场访谈；
3. `3现场调研分析.md` —— 还原流程、核对证据、收敛问题；
4. `4项目原有资料（4 份）` —— 训练项目指定的上海外服公开资料。

**第二组：一个可运行的 MVP**

1. 用 **FastAPI** 提供后端接口；
2. 用 **Harness** 做可复现的自动检查；
3. 用 **知识库 RAG** 与 **LLM Wiki（知识图谱）** 组织规则与业务关系；
4. 做 **权限分层**：管理员（SaaS）+ 分层用户。

**第三组：一套《企业报价包》（商务与交付模块）**

按《FDE 企业报价与 ROI 测算》课程要求，把同一个项目拆成成本、人天、Token、部署、ROI、报价单六件产出，见 [报价包/](报价包/README.md)。

本文件夹按这三组要求逐项交付。

## 2 交付清单

| 老师要求 | 交付物 | 状态 |
| --- | --- | --- |
| 业务挖掘 | [docs/1-业务挖掘.md](docs/1-业务挖掘.md) | 完成 |
| 访谈记录 | [docs/2-访谈记录.md](docs/2-访谈记录.md) | 完成（6 角色、36 问） |
| 现场调研分析 | [docs/3-现场调研分析.md](docs/3-现场调研分析.md) | 完成 |
| 项目原有资料（4 份） | [docs/4-项目原有资料/](docs/4-项目原有资料/00-资料索引.md) | 完成（4 份 + 索引） |
| FastAPI | [mvp/app/main.py](mvp/app/main.py) | 完成 |
| Harness | [mvp/app/harness.py](mvp/app/harness.py) + [mvp/tests/](mvp/tests/) | 完成（33 个用例 / 31 项检查） |
| 知识库 RAG | [mvp/app/kb.py](mvp/app/kb.py) + [mvp/data/kb/](mvp/data/kb/) | 完成（BM25 + 拒答；可选 LLM） |
| LLM / Agent 通道 | [mvp/app/llm.py](mvp/app/llm.py) | 完成（OpenAI 兼容，引用校验 + 回退） |
| LLM Wiki / 知识图谱 | [mvp/app/graph.py](mvp/app/graph.py) + [mvp/data/graph.json](mvp/data/graph.json) | 完成（25 节点 / 30 关系） |
| 权限：管理员（SaaS）、用户（分层） | [mvp/app/auth.py](mvp/app/auth.py) | 完成（6 类角色） |
| 报价与 ROI（商务模块） | [报价包/README.md](报价包/README.md) | 完成（6 件：成本拆解 / 人天 / Token / 部署 / ROI / 报价单） |

## 3 项目一句话

**仓储高峰补员的真正瓶颈不是“招不到人”，而是“人到岗了却不知道能不能直接上岗”，以及“班次交接没有具名确认”。**

三份文档沿着 FDE 的业务挖掘、现场调研两个阶段推进，把这个判断从假设变成有证据的问题；MVP 则把“需求结构化、缺口三分、人员匹配、交接校验、权限审计、知识问答”做成可运行的最小闭环。

核心量化结论（合成演练数据，非真实客户数据）：

- 需求 38 人，可立即上岗 27 人，覆盖缺口 11 人；
- 缺口拆分为 **培训缺口 8 人 + 技能缺口 3 人**，两者不能合并；
- 夜班交接 24 项模板实际只填 9 项，漏 6 项，次班返工约 4.5 人时；
- 到岗即可独立上岗率 71%，试点目标 ≥ 90%。

## 4 目录结构

```
课程项目作业-仓储高峰补员与班次交接/
├── README.md                      本文件：作业说明、评审对照与交付索引
├── CHANGELOG.md                   迭代记录（按真实提交顺序）
├── docs/
│   ├── 1-业务挖掘.md
│   ├── 2-访谈记录.md
│   ├── 3-现场调研分析.md
│   ├── 5-系统架构与数据模型.md     分层架构、数据模型、状态机、接口与权限
│   ├── evidence/                  测试输出、Harness 结果、运行与 GitHub 截图
│   └── 4-项目原有资料/
│       ├── 00-资料索引.md
│       ├── 01-上海外服-公司概况.md
│       ├── 02-上海外服-数字化服务.md
│       ├── 03-上海外服-业务外包.md
│       └── 04-上海外服-零售终端外包.md
├── mvp/
│   ├── README.md                  MVP 运行说明与接口清单
│   ├── run.sh                     一键创建虚拟环境并启动
│   ├── Makefile                   make install / test / harness / run
│   ├── app/                       FastAPI、权限、RAG、LLM、图谱、Harness
│   ├── data/                      知识库、图谱、候选人池、种子工单
│   ├── static/                    单页前端
│   ├── tests/                     33 个 pytest 用例与评估集
│   └── requirements.txt
└── 报价包/                        商务模块：FDE 企业报价与 ROI 测算
    ├── README.md                  报价包总装、数字咬合校验与边界说明
    ├── 0-项目一页纸.md
    ├── 1-成本拆解表.md
    ├── 2-人天估算与单价表.md
    ├── 3-Token月成本测算表.md
    ├── 4-部署方案对比表与推荐配置单.md
    ├── 5-客户ROI一页纸.md
    └── 6-正式报价单与谈判底线清单.md
```

## 5 如何复核

### 5.1 读文档

按 `1 → 2 → 3 → 4` 的顺序读。三份文档中的数字分为 `[公开]`、`[合成]`、`[待核实]` 三类，请重点看每份文档末尾的“待核实清单”和“交给下一阶段”，那是下一步真正要做的取证工作。

### 5.2 跑 MVP

方式一（推荐，自动建虚拟环境）：

```bash
cd mvp
./run.sh                 # 默认 http://127.0.0.1:8000
PORT=8010 ./run.sh       # 指定端口
```

方式二（已有 Python 环境）：

```bash
cd mvp
python3 -m pip install -r requirements.txt
python3 -m uvicorn app.main:app --reload --port 8000
```

打开 http://127.0.0.1:8000 ，用不同账号登录：

- `admin / admin123`：管理员（SaaS），可跨租户、看审计；
- `lin.yizhou / demo123`：排期协调员，提交工单；
- `fu.jing / demo123`：质量复核，审批工单；
- `ye.shu / demo123`：只读用户，只能看。

建议按这条路径操作一遍：登录排期协调员 → 查看缺口分解 → 提交工单 → 切换到质量复核 → 审批通过 → 切回排期协调员 → 填写交接单 → 确认交接 → 打开审计页看哈希链。

### 5.3 跑测试与 Harness

```bash
cd mvp
make check               # 等价于下面两条命令
python3 -m pytest -q
python3 -m app.harness
```

预期：`33 passed`；Harness 31 项检查通过，得分 ≥ 90，检索首位命中率 0.9，引用覆盖率和拒答准确率均为 1.0。原始输出见 [docs/evidence/](docs/evidence/README.md)。

### 5.4 读报价包

按 `0 → 6` 的顺序读（[报价包/README.md](报价包/README.md) 有索引）。先看 `5-客户ROI一页纸.md` 判断值不值，再看 `6-正式报价单与谈判底线清单.md` 看多少钱；`1–4` 是支撑报价的三张测算表，重点核对第 4 节“数字咬合校验表”。

### 5.5 可选：接入真实 LLM

默认是离线抽取式回答，不配置也能跑全部测试。若本机有 Ollama 或云端 API Key，可启用真实模型：

```bash
# 本地 Ollama（先把 qwen2.5:0.5b 换成已 pull 的模型）
export FSG_LLM_ENABLED=1
export FSG_LLM_BASE_URL=http://127.0.0.1:11434/v1
export FSG_LLM_MODEL=qwen2.5:0.5b
./run.sh

# 云端 OpenAI 兼容服务示例
export FSG_LLM_ENABLED=1
export FSG_LLM_BASE_URL=https://api.deepseek.com/v1
export FSG_LLM_MODEL=deepseek-chat
export FSG_LLM_API_KEY=sk-...
```

启动后访问 `GET /api/llm/status` 可看是否启用、模型名与 Key 是否配置（不返回 Key 明文）。在“知识库问答”页把回答引擎切到“LLM 生成”即可。模型回答必须带 `[KB-xx-yy]` 引用，引用编号不在本次检索片段内时整条回答作废并回退抽取式。

### 5.6 证据与复现

| 证据 | 位置 | 说明 |
| --- | --- | --- |
| pytest 原始输出 | [docs/evidence/01-测试报告-pytest.txt](docs/evidence/01-测试报告-pytest.txt) | 33 passed，含运行时间与环境 |
| Harness 结果 | [docs/evidence/02-Harness运行结果.json](docs/evidence/02-Harness运行结果.json) | 31/31 项通过、得分与指标 |
| 页面截图 | [docs/evidence/](docs/evidence/README.md) | 首页、问答、Harness、审计 |
| GitHub 协作截图 | [docs/evidence/](docs/evidence/README.md) | 提交记录、修复分支、CI、Issue #1、PR #2 与合并记录 |
| CI | [.github/workflows/ci.yml](../.github/workflows/ci.yml) | push 时自动安装依赖并跑 pytest + Harness |

## 6 与 FDE 九阶段的关系

| 阶段 | 本作业覆盖情况 |
| --- | --- |
| 01 业务挖掘 | 完成，见 `docs/1-业务挖掘.md` |
| 02 现场调研 | 完成，见 `docs/2-访谈记录.md`、`docs/3-现场调研分析.md` |
| 03 需求定义 | 文档中给出需求候选、优先级与待定义问题，未单独成文 |
| 04 方案设计 | MVP 中以数据模型、权限矩阵、接口边界体现 |
| 05 构建集成 | 完成最小闭环：工单、匹配、审批、交接、审计 |
| 06 测试评估 | Harness 与 33 个 pytest 用例，区分模拟验证与真实验收 |
| 07 客户试点 | 未执行，只有合成演练 |
| 08 上线交接 | 仅实现“班次交接”业务动作，不等于项目上线交接 |
| 09 运营迭代 | 未执行 |

**边界说明**：本作业完成到“构建集成 + 模拟测试”，客户试点、上线与运营属于真实项目阶段，训练环境无法替代。

## 7 证据纪律与已知限制

1. 所有访谈与现场数据来自 FDE 训练中心的**合成演练**，不是上海外服真实业务数据；
2. 4 份原有资料来自上海外服官网公开页面，抓取日期 2026-11-19，属于宣传口径；
3. 官网的“400 家门店、700 人次/月、95% 到岗率”只作为行业参照，未套用到本项目；
4. MVP 未接入真实 WMS、培训台账、候选人库，也未做真实身份认证；
5. 知识库默认使用 BM25 与抽取式回答，优势是可追溯，局限是语义泛化弱；LLM 通道为可选能力，未配置或调用失败时自动回退，不把模型常识当作业务规则；
6. 人员匹配是规则打分，不构成录用、派岗或排班决定；
7. 客户试点、真实验收、上线与运营均未发生，文档中不虚构这些结果。

## 8 AI 辅助说明

本作业的文档整理、代码编写与测试由 AI 编程助手辅助完成。已做的验证是：在本机运行 33 个 pytest 用例、运行 Harness、启动 FastAPI 并通过接口冒烟检查、生成页面截图。未做的验证是：真实客户访谈、真实数据接入、真实用户验收、真实模型效果评估（本机未安装 Ollama，LLM 通道用测试替身验证回退与引用校验）。

AI 辅助不代表本人已独立掌握全部内容，也不代表老师已验收。建议本人复核时：

1. 从零运行一次 MVP，记录自己遇到的错误与解决方法；
2. 手算一条缺口分解，修改一个边界用例并重新运行；
3. 用不同角色登录，验证一次越权被拒绝；
4. 挑一份知识库文档，核对回答中的引用是否真的来自该段落；
5. 用自己的话重写“访谈结论”和“根因分析”，保留证据编号。
