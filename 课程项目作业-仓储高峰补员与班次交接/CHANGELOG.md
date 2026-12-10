# 迭代记录

本文件按真实提交顺序记录课程项目的版本演进；评委可按 Git 提交历史核对。

## v1.1.2 · 2026-12-10 · Issue/PR 协作流程

- 创建 [Issue #1](https://github.com/Lanren749/personalweb-f25015437--/issues/1)：知识库回答把岗位资格表格压成一行；
- [PR #2](https://github.com/Lanren749/personalweb-f25015437--/pull/2) 保留短规则原文换行并新增回归断言，GitHub CI 2 项检查通过后合并（`e75e10f`）；
- 补充合并前 Issue、PR 页面与合并后 PR 页面截图，更新证据索引。

## v1.1.1 · 2026-12-10 · 隐私修复与评审证据

- 公开探活接口 `GET /api/health` 不再返回本机绝对路径，改为 `data/kb` 相对路径；
- 新增 `tests/test_health.py` 回归测试，pytest 33 项全部通过；
- 修复登录页与主界面同时显示的 `hidden` 样式冲突；
- 新增 GitHub 提交记录、分支对比与 CI 运行截图；健康检查修复通过独立分支提交并合并。

## v1.1 · 2026-12-10 · 评审反馈修订

- 新增可选真实 LLM 通道：OpenAI 兼容 `/chat/completions`，支持 Ollama / DeepSeek / OpenAI；
- LLM 回答必须带 `[KB-xx-yy]` 引用，引用编号由代码校验，未配置、超时或引用非法时自动回退抽取式；
- 新增 `/api/llm/status` 与前端“回答引擎”切换，默认仍为离线抽取式；
- 新增 5 个 LLM 回退与引用校验测试，pytest 从 27 项增至 32 项；
- 新增 `docs/5-系统架构与数据模型.md`：分层架构、数据模型、状态机、时序图、接口契约、权限矩阵；
- 新增 `mvp/run.sh`、`mvp/Makefile` 与 GitHub Actions CI，降低复现门槛；
- 新增 `docs/evidence/`：pytest 原始输出、Harness JSON、运行截图、提交/分支对比/CI 截图与说明；未创建 Issue/PR；
- 修订 README：补充评审维度对照、LLM 配置、证据索引与项目边界。

## v1.0 · 2026-11-26 · MVP 与报价包

- 三份过程文档与四份原有资料完成；
- FastAPI MVP：缺口三分、证书拦截、人员匹配、审批、交接校验、RBAC、哈希链审计；
- 中文 BM25 知识库与抽取式回答、拒答、知识图谱与 Wiki；
- 27 个 pytest 用例、31 项 Harness 检查；
- 六件套企业报价包：成本、人天、Token、部署、ROI、正式报价单。

## v0.1 · 2026-11-19 · 业务挖掘与现场调研

- 完成业务挖掘、六角色访谈记录、现场调研分析；
- 整理上海外服公开资料与证据编号；
- 明确“到岗即上岗”与“班次交接具名确认”两个根因假设。
