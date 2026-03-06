# LongRun Harness 使用说明书（中文）

## 1. 项目定位
LongRun Harness 用于把“长程代理任务”落地为可持续运行的工程系统。核心目标：

- 跨上下文窗口接续（feature list + progress + report）
- 单次会话增量推进（默认每轮只做一个 feature）
- 会话产物可追溯（patch + git + report）
- 可扩展接入（新 provider / 新任务模板 / 外部系统 REST + webhook）

## 2. 安装与环境
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

可选环境变量见 `.env.example`：
- `OPENAI_API_KEY`
- `ANTHROPIC_API_KEY`
- `LONGRUN_DB_PATH`

## 3. CLI 使用
### 3.1 初始化项目
```powershell
python -m longrun.cli init --project-root F:\path\to\target --task-template coding --provider mock
```

返回 JSON 中包含：
- `project.project_id`
- 初始化产物路径（`bootstrap_artifacts`）

### 3.2 运行会话
```powershell
python -m longrun.cli run --project-id <project_id> --session-budget 1 --auto-commit true
```

关键参数：
- `--session-budget`：连续运行轮数（默认 1）
- `--auto-commit`：成功后自动提交（true/false）
- `--dry-run`：仅演练，不落地写入

### 3.3 查看状态
```powershell
python -m longrun.cli status --project-id <project_id>
```

### 3.4 获取报告
```powershell
python -m longrun.cli report --project-id <project_id> --format json
python -m longrun.cli report --project-id <project_id> --format md
```

### 3.5 启动 API
```powershell
python -m longrun.cli serve --host 127.0.0.1 --port 8000
```

## 4. FastAPI 接口
- `POST /v1/projects`：创建项目与初始化
- `GET /v1/projects/{project_id}`：查询项目状态
- `POST /v1/projects/{project_id}/sessions/run`：触发会话
- `GET /v1/projects/{project_id}/sessions/{session_id}`：查询会话明细
- `GET /v1/projects/{project_id}/reports/latest`：获取最新报告
- `POST /v1/projects/{project_id}/webhook`：更新 webhook 地址

## 5. 目标项目目录产物
初始化后在目标项目生成：
- `.longrun/feature_list.json`
- `.longrun/progress.md`
- `.longrun/init.ps1`
- `.longrun/init.sh`
- `.longrun/patches/`
- `.longrun/reports/`

## 6. 默认执行策略
- 单轮只推进一个未完成特性（优先级高者优先）。
- 质量门失败时不标记 `passes=true`。
- 默认尝试回滚到会话前基线（可配置）。
- 成功后默认自动提交并记录 commit hash。

## 7. 配置项说明（项目级）
可在 `init` 时通过 `--config-file` 注入 YAML，支持：
- `auto_rollback_on_failure`：失败时是否尝试回滚
- `quality_gate_retries`：质量门重试次数
- `quality_gate_timeout_s`：质量门命令超时
- `quality_gate_commands`：附加质量门命令
- `webhook_timeout_s`：webhook 请求超时

示例见：`examples/sample_project_config.yaml`

## 8. 扩展指南
### 8.1 新增 Provider
1. 在 `src/longrun/providers/` 下新增适配器，继承 `BaseProvider`。
2. 实现 `generate(ProviderRequest) -> ProviderResponse`。
3. 在 `providers/base.py` 的 `create_provider()` 中注册。

### 8.2 新增任务模板
1. 在 `src/longrun/tasks/` 新建 `<name>_task.py`，实现 `TaskPlugin` 五个方法。
2. 在 `orchestrator.py` 的 `task_plugins` 注册。
3. 在 `templates/<name>/` 提供模板文件。

### 8.3 接入外部产品
1. 由产品系统调用 `POST /sessions/run` 触发异步轮次。
2. 用 `GET /projects/{id}` 拉取实时状态。
3. 配置 webhook 接收会话完成事件，驱动产品侧流程。

## 9. 故障排查
- `Unsupported provider`：确认 provider 已注册。
- `Project is locked`：已有会话运行中，等待释放锁。
- `No pending feature`：`feature_list.json` 已全部通过。
- `git commit failed`：检查仓库权限、身份配置、冲突状态。
- `webhook timeout`：检查 URL、网络和服务端超时设置。
