# Step 6: Runner + Reviewer/Corrector 严格审查报告

**审查日期**: 2026-03-22
**审查者**: Claude (Sonnet 4.5)

---

## 第一部分：总体结论

### **需修改 (需修复关键问题后可通过)**

**核心问题**：
1. 模块边界基本清晰，但 `environment.py` 直接使用 `subprocess` 而非通过 `adapters/openfoam/process_utils.py`
2. Artifact 持久化逻辑存在但未被服务层主动调用
3. 缺少与数据库的 Artifact/Event 记录集成
4. 测试使用 Mock，缺少真实 fixture 和集成测试
5. UI 组件存在语法错误

**亮点**：
1. 数据结构设计合理，JSON 可读
2. Reviewer/Corrector 边界诚实保守
3. 白名单 patch 限制正确
4. Step 5 衔接逻辑存在

---

## 第二部分：架构层问题

### 2.1 模块边界问题

#### 问题 A1: Environment 层绕过 Adapters
**位置**: `services/runner/environment.py:96, 159`
**严重程度**: HIGH

```python
# 当前实现 (environment.py)
result = subprocess.run(wsl_cmd, capture_output=True, text=True, timeout=timeout_seconds)
```

**问题**: `environment.py` 直接使用 `subprocess.run()` 而非通过 `adapters/openfoam/process_utils.py` 的 `ProcessManager`。

**影响**:
- 违反分层原则
- `process_utils.py` 被创建但未被消费
- 进程管理逻辑散落在多个位置

**修复建议**:
```python
# environment.py 应该使用 ProcessManager
from adapters.openfoam.process_utils import ProcessManager

class WSLWrapper(EnvironmentWrapper):
    def __init__(self, config: OpenFOAMEnvironment):
        self.config = config
        self._process_manager = ProcessManager()

    def execute(self, command, working_dir, timeout_seconds, env_vars):
        # 构建 WSL 命令
        wsl_cmd = self._build_wsl_command(command, working_dir)
        return self._process_manager.run_command(
            command=wsl_cmd,
            working_dir=working_dir,
            timeout_seconds=timeout_seconds,
        )
```

#### 问题 A2: Log Parsers 未被 Runner 使用
**位置**: `adapters/openfoam/log_parsers.py` vs `services/runner/monitor.py`
**严重程度**: MEDIUM

**问题**: `OpenFOAMLogParser` 存在但 `RuntimeMonitor` 自己实现了日志解析逻辑。

**当前**:
```python
# monitor.py:138-142
residual_pattern = re.compile(
    r"solving\s+for\s+(\w+).*?"
    r"(?:Initial|initial)?\s*residual\s*[=:]\s*([\d.eE+-]+)",
    re.IGNORECASE | re.DOTALL,
)
```

**修复建议**: `RuntimeMonitor` 应该委托给 `OpenFOAMLogParser`。

#### 问题 A3: Runtime Commands 未被消费
**位置**: `adapters/openfoam/runtime_commands.py`
**严重程度**: LOW

**问题**: `OpenFOAMCommands` 类存在但 `RunnerService` 直接使用字符串常量。

---

### 2.2 数据结构问题

#### 问题 B1: RunSessionRecord.metadata 字段类型
**位置**: `services/runner/schemas.py:184`
**严重程度**: MEDIUM

```python
class RunSessionRecord(BaseModel):
    metadata: Dict[str, Any] = Field(default_factory=dict)
```

**问题**: `metadata` 字段在 `RunSession` 中也存在，导致混淆。

**修复建议**: 重命名为 `run_metadata` 或合并到 `RunSession`。

#### 问题 B2: ResidualSummary 缺少序列化测试
**严重程度**: LOW

**问题**: 未验证 `model_dump_json()` 输出是否可被 Step 7 消费。

---

### 2.3 Step 5 -> Step 6 衔接问题

#### 问题 C1: solver_readiness 未被检查
**位置**: `apps/api/routes/runner.py:85-141`
**严重程度**: HIGH

**当前**:
```python
@router.post("/cases/{case_id}/run")
async def start_run(case_id: int, request: RunRequest, ...):
    # 直接开始运行，没有检查 solver_readiness
    if request.run_phase == RunPhase.CHECKMESH:
        record = service.run_checkmesh(...)
    else:
        record = service.run_solver(...)
```

**问题**: API 未在运行前检查 `solver_readiness` 结果。

**修复建议**:
```python
@router.post("/cases/{case_id}/run")
async def start_run(case_id: int, request: RunRequest, ...):
    # 获取 case 生成报告
    case_report = CaseGeneratorService.get_report(case_id)

    # 检查 solver_readiness
    if not case_report.get("solver_readiness", {}).get("solver_ready"):
        if not request.force_run_when_not_ready:
            raise HTTPException(
                status_code=400,
                detail=f"Case not ready: {case_report['solver_readiness'].get('blocking_reasons')}"
            )
```

#### 问题 C2: checkMesh 与 solver 顺序正确
**位置**: `services/runner/service.py:212-256`
**严重程度**: OK

**确认**: `run_full()` 正确实现了 checkMesh -> solver 顺序，并检查 `mesh_ok`。

---

### 2.4 Reviewer/Corrector 边界问题

#### 问题 D1: 边界诚实 ✓
**确认**:
- `LogClassifier` 仅使用规则匹配
- 未伪装 LLM 智能修复
- 白名单仅 3 个 patcher

#### 问题 D2: PatcherRegistry 注册机制问题
**位置**: `services/reviewer_corrector/patchers/base.py:84-107`
**严重程度**: MEDIUM

```python
class PatcherRegistry:
    _patchers: Dict[PatchType, type[BasePatcher]] = {}

    @classmethod
    def register(cls, patcher_class: type[BasePatcher]):
        instance = patcher_class()  # 创建实例
        cls._patchers[instance.patch_type] = patcher_class
        return patcher_class
```

**问题**:
1. 装饰器在模块导入时执行，顺序依赖导入顺序
2. 无运行时验证

**修复建议**: 添加显式注册函数和验证。

---

### 2.5 状态机与 Artifact 问题

#### 问题 E1: 缺少 CaseEvent 写入
**位置**: 整个 Step 6
**严重程度**: HIGH

**问题**: 运行过程中未创建 `CaseEvent` 记录。

**影响**: 无法追踪状态转换历史。

**修复建议**:
```python
# service.py
def run_solver(self, case_id, case_dir, solver_name, run_config):
    # 创建事件
    from core.orchestrator.state_machine import CaseStateMachine

    state_machine = CaseStateMachine(db)
    state_machine.transition(
        case=case,
        new_status=CaseStatus.RUNNING,
        message=f"Starting {solver_name}",
        event_type=EventType.RUN_STARTED,
    )
```

#### 问题 E2: Artifact 模型未更新
**位置**: `core/domain/models.py`
**严重程度**: MEDIUM

**问题**: `ArtifactType` 枚举缺少 runner/reviewer 相关类型：
- `RUN_SESSION`
- `REVIEW_REPORT`
- `RESIDUAL_DATA`

#### 问题 E3: ArtifactStore 未被服务主动调用
**位置**: `services/runner/service.py:117-118`
**严重程度**: MEDIUM

**当前**:
```python
# Persist to disk
if run_config.save_logs_to_artifacts:
    self._persist_session(case_id, session_id, record, result)
```

**问题**: `_persist_session()` 仅保存到文件系统，未创建 `Artifact` 数据库记录。

---

## 第三部分：实现层问题

### 3.1 错误处理问题

#### 问题 F1: 异常被静默吞掉
**位置**: `services/runner/service.py:307-309`
**严重程度**: HIGH

```python
def _persist_session(self, ...):
    try:
        store = self._get_artifact_store()
        store.save_run_session(...)
    except Exception:
        pass  # 静默吞掉异常
```

**修复建议**:
```python
except Exception as e:
    logger.warning(f"Failed to persist session: {e}")
    record.notes.append(f"Warning: Artifact persistence failed: {e}")
```

#### 问题 F2: ExecutionResult 缺少 Pydantic 验证
**位置**: `services/runner/environment.py:15-44`
**严重程度**: LOW

**问题**: `ExecutionResult` 是普通类而非 Pydantic 模型，无法自动验证。

---

### 3.2 API 路由问题

#### 问题 G1: 缺少 background task 实现
**位置**: `apps/api/routes/runner.py:89-90`
**严重程度**: MEDIUM

```python
@router.post("/cases/{case_id}/run")
async def start_run(
    background_tasks: BackgroundTasks,  # 声明了但未使用
    ...
):
    # 同步执行，阻塞请求
    record = service.run_solver(...)
```

**问题**: `BackgroundTasks` 被注入但未使用，运行是同步的。

**修复建议**:
```python
async def start_run(..., background_tasks: BackgroundTasks):
    def run_in_background():
        record = service.run_solver(...)
        # 保存结果到内存/数据库

    background_tasks.add_task(run_in_background)
    return RunResponse(
        session_id="pending",  # 会话 ID 稍后可用
        status="started",
        message="Run started in background",
    )
```

#### 问题 G2: 缺少会话状态端点
**严重程度**: LOW

**问题**: 无法查询运行进度，只有完成后才能获取结果。

---

### 3.3 Patch 实现问题

#### 问题 H1: BoundaryPatcher 正则表达式脆弱
**位置**: `services/reviewer_corrector/patchers/boundary_patch.py:151`
**严重程度**: MEDIUM

```python
bf_match = re.search(r"boundaryField\s*\{(.*?)\n\}", content, re.DOTALL)
```

**问题**:
1. 无法处理嵌套 `{}`
2. 无法处理 `#include` 语句
3. 假设单行结尾 `}`

**修复建议**: 使用专用 OpenFOAM 字典解析器。

#### 问题 H2: Patch 未创建备份
**位置**: 所有 patcher
**严重程度**: MEDIUM

**问题**: 修改文件前未创建 `.bak` 备份。

---

## 第四部分：测试层问题

### 4.1 测试覆盖率问题

#### 问题 I1: 无真实 OpenFOAM 集成测试
**严重程度**: HIGH

**当前测试**:
```python
# test_runner.py
def test_run_solver_success(runner_service, mock_env_wrapper, sample_solver_output, tmp_path):
    # Mock the execute result
    result = ExecutionResult(
        command="simpleFoam",
        exit_code=0,
        stdout=sample_solver_output,
        ...
    )
    mock_env_wrapper.return_value.execute.return_value = result
```

**问题**: 所有测试使用 Mock，无真实 OpenFOAM 调用。

**缺失测试**:
1. 真实 checkMesh 输出解析
2. 真实 simpleFoam 残差解析
3. 真实 patch 应用效果
4. 真实 retry 流程

#### 问题 I2: 无 fixture 数据
**严重程度**: MEDIUM

**问题**: 缺少真实 OpenFOAM 日志 fixture 文件。

**修复建议**:
```
tests/fixtures/
├── logs/
│   ├── checkmesh_ok.log
│   ├── checkmesh_fail.log
│   ├── simplefoam_converged.log
│   ├── simplefoam_diverged.log
│   └── boundary_error.log
├── cases/
│   └── minimal_case/
│       ├── 0/
│       ├── constant/
│       └── system/
```

### 4.2 smoke_test 问题

#### 问题 J1: smoke test 仅测试导入
**位置**: `tests/test_step6_smoke.py`
**严重程度**: MEDIUM

```python
def test_import_runner_service(self):
    from services.runner import RunnerService
    assert RunnerService is not None
```

**问题**: 仅测试模块可导入，未测试功能。

---

## 第五部分：必须立即修复项

### 优先级 1 (阻塞 Step 7)

| 问题 | 位置 | 影响 |
|------|------|------|
| **Artifact/Event 数据库记录缺失** | 整个 Step 6 | Step 7 无法获取输入 |
| **solver_readiness 未检查** | `apps/api/routes/runner.py` | 可能运行不 ready 的 case |
| **BackgroundTasks 未使用** | `apps/api/routes/runner.py` | 请求阻塞 |

### 优先级 2 (影响稳定性)

| 问题 | 位置 | 影响 |
|------|------|------|
| 异常被静默吞掉 | `service.py:307` | 难以调试 |
| Patcher 无备份 | 所有 patcher | 无法回滚 |
| 环境层绕过 adapters | `environment.py` | 架构不一致 |

---

## 第六部分：可以延后修复项

### 优先级 3 (改进项)

| 问题 | 位置 | 说明 |
|------|------|------|
| Log 解析重复实现 | `monitor.py` vs `log_parsers.py` | 可在 v2 统一 |
| Runtime Commands 未使用 | `runtime_commands.py` | 可在 v2 集成 |
| 缺少实时日志流 | 整体 | v2 功能 |
| Patch 正则脆弱 | `boundary_patch.py` | 可在 v2 改进 |
| 无嵌套 {} 处理 | `boundary_patch.py` | 可在 v2 改进 |

### 优先级 4 (测试改进)

| 问题 | 说明 |
|------|------|
| 添加真实日志 fixture | 创建 `tests/fixtures/logs/` |
| 添加最小 case fixture | 创建 `tests/fixtures/cases/` |
| 集成测试 | 真实 OpenFOAM 调用 |
| 端到端测试 | API -> Runner -> Reviewer |

---

## 第七部分：是否允许进入 Step 7

### **条件性允许**

**必须先修复**:
1. ✅ Artifact 数据库记录创建
2. ✅ CaseEvent 写入
3. ✅ solver_readiness 检查
4. ✅ BackgroundTasks 正确使用

**修复后验证**:
```bash
# 验证命令
pytest tests/test_step6_smoke.py -v
pytest tests/test_runner.py -v
pytest tests/test_reviewer.py -v

# 手动验证
curl -X POST http://localhost:8000/api/v1/runner/cases/1/run \
  -H "Content-Type: application/json" \
  -d '{"run_phase": "solver", "solver_name": "simpleFoam"}'

# 检查数据库
sqlite3 workspace/cfd_ai_workbench.db \
  "SELECT * FROM artifacts WHERE artifact_type = 'run_session';"
```

**允许条件**:
- 上述 4 项修复完成
- smoke test 通过
- 能成功运行一个 minimal case
- Artifact 和 Event 记录可见

---

## 附录：快速修复脚本

```python
# fix_step6_critical.py
"""快速修复关键问题"""

# 1. 在 runner service 添加 Event 写入
# 2. 在 runner service 添加 Artifact 记录
# 3. 在 API 路由添加 readiness 检查
# 4. 修复 BackgroundTasks 使用

# 详见: docs/step6_critical_fixes.md
```

---

**审查完成时间**: 2026-03-22
**建议复审时间**: 修复后 24 小时内
