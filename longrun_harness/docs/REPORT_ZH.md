# LongRun Harness 报告（调研与实现）

## 1. 背景与目标
本项目基于 `learn/long-run.md` 的方法论实现“可长期运行、可跨上下文接续”的代理工作流系统。交付目标：

- 可运行框架（CLI + FastAPI）
- 可扩展架构（provider/task plugin）
- 可追溯产物（feature/progress/patch/report/git）
- 可接入其他产品（REST + webhook）

## 2. 关键参考与映射
### 2.1 Anthropic long-running harness
来源：
- https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents

映射：
- initializer agent -> `init` 阶段生成 `.longrun` 资产
- coding agent -> `run session` 单轮增量推进
- progress file -> `.longrun/progress.md`
- feature list -> `.longrun/feature_list.json`

### 2.2 Anthropic quickstart autonomous-coding
来源：
- https://github.com/anthropics/claude-quickstarts/tree/main/autonomous-coding

映射：
- 初始化脚本 -> `templates/coding/init.template.ps1|sh`
- 会话循环 -> `orchestrator.run_session()`
- 结构化产物 -> `reports/*.json|md`

### 2.3 Claude 多上下文最佳实践
来源：
- https://docs.claude.com/en/docs/build-with-claude/prompt-engineering/claude-4-best-practices

映射：
- 首轮与后续轮上下文差异 -> `bootstrap + context_bundle`
- 强制结构化输出 -> `ProviderRequest.output_schema` + `ProviderResponse`

### 2.4 OpenAI Agents / Session 思路
来源：
- https://platform.openai.com/docs/guides/agents/running-agents

映射：
- 可持续会话抽象 -> `sessions` 表与事件流 `events` 表

### 2.5 Durable execution 思路
来源：
- https://langchain-ai.github.io/langgraph/

映射：
- 状态持久化与恢复 -> 文件层 + SQLite 混合存储

## 3. 架构设计
### 3.1 模块划分
- `orchestrator.py`：会话编排核心
- `tasks/`：任务模板插件层
- `providers/`：模型供应商适配层
- `storage/`：文件/SQLite 双后端
- `quality_gate.py`：质量门执行
- `git_ops.py`：版本追踪与提交
- `api.py` / `cli.py`：双入口

### 3.2 数据层设计
文件层（目标项目）：
- `.longrun/feature_list.json`
- `.longrun/progress.md`
- `.longrun/patches/*.patch`
- `.longrun/reports/*.(json|md)`

SQLite（控制平面）：
- `projects`、`sessions`、`events`、`locks`

## 4. 关键实现决策
### 4.1 一轮一特性
`CodingTask.select_next_feature()` 强制选择单个最高优先级未完成项，降低跨会话漂移风险。

### 4.2 Provider-agnostic
`create_provider()` 统一注册，首版支持：
- `mock`（测试与离线）
- `openai`（API key 可用时调用）
- `anthropic`（API key 可用时调用）

无 key 或 SDK 不可用时自动 fallback，保证框架可运行。

### 4.3 失败保护
- 质量门失败 -> 不标记 feature 通过
- 默认回滚尝试 -> `rollback_to_head`
- 报告中记录失败原因和会话轨迹

## 5. 测试覆盖说明
测试集包括：
- `test_models.py`：类型与基本校验
- `test_storage.py`：文件与锁机制
- `test_providers_mock.py`：mock provider 输出契约
- `test_orchestrator.py`：端到端单轮编排
- `test_api.py`：HTTP 生命周期
- `test_cli.py`：CLI 生命周期
- `test_e2e_mock_flow.py`：连续两轮增量验证

## 6. 风险与限制
- 首版未实现分布式队列，单进程并发依赖 SQLite 锁。
- Provider 真实调用依赖外部 SDK 与 API key。
- 未接浏览器自动化验证，质量门默认基于命令执行。

## 7. 后续演进建议
1. 增加异步任务队列与调度（Redis/Celery）。
2. 加入 dedicated test agent / QA agent。
3. 接入浏览器自动化 E2E 以提高“通过判定”可信度。
4. 增加更细粒度的回滚策略（按文件/按补丁）。
