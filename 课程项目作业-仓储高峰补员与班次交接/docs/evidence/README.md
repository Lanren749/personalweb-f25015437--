# 证据索引

本目录保存可复核的原始证据，文件名直接标注用途，便于评审按关键词检索。

## 1 测试与 Harness

| 文件 | 内容 | 复核方式 |
| --- | --- | --- |
| `01-测试报告-pytest.txt` | 32 个 pytest 用例的原始输出、运行时间、Python 版本与平台 | `cd mvp && python3 -m pytest -q` |
| `02-Harness运行结果.json` | 31 项自动检查的完整 JSON、得分与检索/引用/拒答指标 | `cd mvp && python3 -m app.harness` |

当前结果：`32 passed`；Harness 31/31 通过，得分 100，检索首位命中率 0.9、引用覆盖率 1.0、拒答准确率 1.0。

## 2 页面运行截图

截图由本机启动的 MVP（`http://127.0.0.1:8123`）实际渲染后采集，不是设计稿。

| 文件 | 页面 | 说明 |
| --- | --- | --- |
| `03-运行截图-登录页.png` | 登录页 | 6 类演示账号，默认排期协调员 |
| `04-运行截图-工单看板.png` | 工单看板 | 缺口分解、覆盖/培训/技能缺口 |
| `05-运行截图-知识库问答-抽取式.png` | 知识库问答 | 带引用回答、置信度、拒答机制 |
| `06-运行截图-Harness检查.png` | Harness | 31 项检查全部通过、指标卡 |
| `07-运行截图-审计哈希链.png` | 权限与审计 | 哈希链校验通过、操作者/动作/对象 |

## 3 提交与协作证据

| 文件 | 内容 | 说明 |
| --- | --- | --- |
| `08-Git提交记录截图.png` | GitHub 提交历史 | 展示 11-19、11-26、12-10 三个阶段的提交与提交信息 |
| `09-分支对比截图-健康检查修复.png` | 分支对比页 | `fix/health-path-leak` 比 main 多 1 个提交、2 个文件改动，可合并 |
| `10-CI运行截图.png` | GitHub Actions | `project-ci` 在 main 上运行成功，pytest 与 Harness 均通过 |

> **Issue / PR 截图说明**：本次修复已推到 `fix/health-path-leak` 分支，但当前执行环境的浏览器未登录 GitHub，无法在不借用他人账号的情况下创建真实 Issue/PR。为避免用分支对比截图冒充 PR 截图，本目录暂不放置 `Issue` / `PR` 命名的图片。登录 GitHub 后可按以下步骤补齐（约 1 分钟）：
>
> 1. 打开 `https://github.com/Lanren749/personalweb-f25015437--/compare/main...fix/health-path-leak`，点击 **Create pull request**；
> 2. 标题建议：`fix: 健康检查接口不再暴露本机绝对路径`；描述写明“公开探活接口返回绝对路径，改为相对路径并加回归测试，33 passed”；
> 3. 在 PR 页面截图保存为 `11-PR截图-健康检查路径修复.png`；如需 Issue，可先建 Issue 再关联 PR，保存为 `12-Issue截图-健康检查路径泄露.png`。

## 4 复现环境

- Python：3.12.8
- 操作系统：macOS（Darwin arm64）
- 依赖：`fastapi`、`uvicorn`、`pytest`、`httpx`（见 `mvp/requirements.txt`）
- 默认不启用 LLM；本机未安装 Ollama，因此 LLM 通道通过测试替身验证“引用校验 + 失败回退”，页面截图展示默认抽取式结果。
