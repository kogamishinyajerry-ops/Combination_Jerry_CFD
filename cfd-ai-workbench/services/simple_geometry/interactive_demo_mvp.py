"""Single-case interactive live demo adapter for the simple-geometry MVP.

This module intentionally favors a reliable, stage-friendly single-case flow over
feature breadth.  It wires one real backward-facing-step path into explicit demo
steps so a UI can reveal producer export, planning, mesh, solver, QA, delivery,
and governance status one button at a time.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path
import re
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session, sessionmaker

from adapters.openfoam.docker_client import OpenFOAMDockerClient
from core.domain.enums import CaseStatus
from core.domain.models import Base, Case
from core.storage.database import get_engine
from core.storage.paths import PathManager
import core.storage.paths as paths_module
from services.case_planner import CasePlannerService
from services.foam_case_generator import CaseGenerationConfig, FoamCaseGeneratorService
from services.runner import RunnerService

from .backward_facing_step_mvp import BackwardFacingStepMVPService
from .regression_lane import DEMO_GRADE_MESH_PROFILE, SimpleGeometryRegressionLane


STEP_DEFINITIONS = [
    {
        "id": "case_preview",
        "label": "1. 案例预览",
        "question": "我们这次要演示的内部流动物理现象是什么？",
        "delivery_label": "演示会话清单",
    },
    {
        "id": "geometry_preprocess",
        "label": "2. 几何 / CAD 预处理",
        "question": "上游几何智能链路是否真的导出了可用 bundle？",
        "delivery_label": "导出的 canonical bundle",
    },
    {
        "id": "bundle_review",
        "label": "3. Bundle 交付确认",
        "question": "到底有哪些产物跨过了 producer → runtime 的契约边界？",
        "delivery_label": "Bundle 产物清单",
    },
    {
        "id": "planning",
        "label": "4. Case Planning",
        "question": "runtime planning 是如何把 bundle 意图翻译成 solver-ready 计划的？",
        "delivery_label": "Planning 产物",
    },
    {
        "id": "mesh",
        "label": "5. 网格生成 + checkMesh",
        "question": "我们生成了怎样的网格，它真的可以运行吗？",
        "delivery_label": "网格报告与 blockMeshDict",
    },
    {
        "id": "solver",
        "label": "6. 求解器运行 + 残差",
        "question": "求解器是否真的推进了，还是只是脚本结束了？",
        "delivery_label": "求解日志与残差序列",
    },
    {
        "id": "qa",
        "label": "7. 物理 / QA 检查",
        "question": "mesh、numerics 和 physics 三层判据对这次运行给出了什么结论？",
        "delivery_label": "QA 判据汇总",
    },
    {
        "id": "delivery",
        "label": "8. 交付判定",
        "question": "为什么我们可以在这里停下并交付这次结果？",
        "delivery_label": "交付判据面板",
    },
    {
        "id": "intervention",
        "label": "9. Intervention / 治理边界",
        "question": "受治理约束的 advisory chain 是否触发了？如果没有，为什么？",
        "delivery_label": "治理状态摘要",
    },
]

REFERENCE_ASSETS = {
    "mesh_structure_panel": "mesh_structure_panel.png",
    "internal_flow_feature_panel": "internal_flow_feature_panel.png",
    "delivery_decision_panel": "delivery_decision_panel.png",
    "bfs_validation_board": "bfs_validation_board.png",
}

RESIDUAL_PATTERN = re.compile(
    r"Solving\s+for\s+(\w+),\s+Initial\s+residual\s*=\s*([0-9eE+\-.]+)",
    re.IGNORECASE,
)


class InteractiveDemoError(RuntimeError):
    """Raised when the interactive demo session cannot progress."""


class BackwardFacingStepInteractiveDemoService:
    """Single-case, step-by-step interactive demo service for backward-facing-step."""

    fixture_name = "backward_facing_step"

    def __init__(
        self,
        *,
        repo_root: Path | None = None,
        producer_repo_root: Path | None = None,
        container_name: str = "cfd-openfoam",
    ) -> None:
        self.repo_root = Path(repo_root or Path(__file__).resolve().parents[2]).resolve()
        self.path_manager = PathManager(self.repo_root)
        self.session_root = self.path_manager.workspace / "interactive_demo" / self.fixture_name
        self.session_root.mkdir(parents=True, exist_ok=True)
        self.regression_lane = SimpleGeometryRegressionLane(
            repo_root=self.repo_root,
            producer_repo_root=producer_repo_root,
            container_name=container_name,
        )
        self.mvp_service = BackwardFacingStepMVPService(
            repo_root=self.repo_root,
            container_name=container_name,
        )
        self.container_name = container_name
        self.docs_asset_root = self.repo_root / "docs" / "demo_assets" / "generated"

    def create_session(self) -> dict[str, Any]:
        session_id = datetime.utcnow().strftime("%Y%m%d_%H%M%S_") + uuid4().hex[:8]
        session_dir = self.session_root / session_id
        session_dir.mkdir(parents=True, exist_ok=True)
        (session_dir / "step_artifacts").mkdir(parents=True, exist_ok=True)

        state = {
            "session_id": session_id,
            "fixture_name": self.fixture_name,
            "flow_regime": "internal_flow",
            "mesh_profile": DEMO_GRADE_MESH_PROFILE,
            "status": "ready",
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
            "session_dir": str(session_dir),
            "producer_repo_root": str(self.regression_lane.producer_repo_root),
            "consumer_repo_root": str(self.repo_root),
            "steps": [
                {
                    "id": spec["id"],
                    "label": spec["label"],
                    "question": spec["question"],
                    "delivery_label": spec["delivery_label"],
                    "status": "pending",
                    "started_at": None,
                    "finished_at": None,
                    "error_message": None,
                }
                for spec in STEP_DEFINITIONS
            ],
            "active_step_id": None,
            "display": {
                "kind": "case_preview",
                "title": "Backward-facing-step 单案例交互式 Live Demo",
                "summary": "用一个真实 internal-flow 案例，把几何、网格、求解、QA 和交付理由逐步展开。",
                "source": "interactive_demo_mvp",
                "content": {
                    "why_this_case": [
                        "突然扩张会形成清楚的分离与回流叙事。",
                        "台阶边缘、台阶后低速 pocket 和下游再发展都很适合现场讲解。",
                        "现有 demo-grade mesh 与流场图已经让这个案例具备舞台可见性。",
                    ],
                    "boundary": "这是一个保守的演示操作台，不是生产调度平台，也不是任意 CAD 上传系统。",
                },
            },
            "deliverables": [],
            "logs": [
                "交互式演示会话已创建。",
                "当前页面已经绑定到一条真实 backward-facing-step 链路，并使用 demo-grade mesh 提升展示可读性。",
            ],
            "context": {
                "bundle_dir": str(session_dir / "bundle"),
                "db_path": str(session_dir / "interactive_demo.db"),
                "session_manifest": str(session_dir / "session_manifest.json"),
                "step_artifacts_dir": str(session_dir / "step_artifacts"),
            },
        }
        self._write_json(Path(state["context"]["session_manifest"]), {
            "session_id": session_id,
            "fixture_name": self.fixture_name,
            "mesh_profile": DEMO_GRADE_MESH_PROFILE,
            "created_at": state["created_at"],
        })
        self._save_state(state)
        return state

    def get_session(self, session_id: str) -> dict[str, Any]:
        return self._load_state(session_id)

    def run_step(self, session_id: str, step_id: str) -> dict[str, Any]:
        state = self._load_state(session_id)
        step = self._get_step(state, step_id)
        if step["status"] == "completed":
            return state

        self._ensure_step_is_next(state, step_id)
        step["status"] = "running"
        step["started_at"] = datetime.utcnow().isoformat()
        step["error_message"] = None
        state["active_step_id"] = step_id
        state["status"] = "running"
        self._append_log(state, f"开始执行步骤：{step['label']}。")
        self._save_state(state)

        try:
            handler = getattr(self, f"_run_{step_id}")
            result = handler(state)
            state["display"] = result["display"]
            state["deliverables"] = result["deliverables"]
            step["status"] = "completed"
            step["finished_at"] = datetime.utcnow().isoformat()
            step["conclusion"] = result.get("conclusion")
            state["status"] = "ready"
            self._append_log(state, f"步骤完成：{step['label']}。")
            self._save_state(state)
            return state
        except Exception as exc:  # noqa: BLE001 - UI needs the true error
            step["status"] = "failed"
            step["finished_at"] = datetime.utcnow().isoformat()
            step["error_message"] = str(exc)
            state["status"] = "failed"
            self._append_log(state, f"步骤失败：{step['label']}。原因：{exc}")
            self._save_state(state)
            raise

    # ------------------------------------------------------------------
    # Step implementations
    # ------------------------------------------------------------------

    def _run_case_preview(self, state: dict[str, Any]) -> dict[str, Any]:
        manifest_path = Path(state["context"]["session_manifest"])
        return {
            "display": {
                "kind": "case_preview",
                "title": "为什么选择 backward-facing-step 作为主讲案例",
                "summary": "我们选用一个回流与再发展结构都很清楚的 internal-flow 案例，让观众能把几何、网格、求解和 QA 讲成一条完整链路。",
                "source": "interactive_demo_mvp",
                "content": {
                    "physical_story": [
                        "上游流道在台阶处进入突然扩张。",
                        "台阶后会形成低速 pocket 与分离区。",
                        "下游流动会逐步再发展，因此网格、求解和物理检查都更容易解释。",
                    ],
                    "demo_scope": [
                        "只演示一个 fixture",
                        "每个按钮背后都是真实后端工序",
                        "demo-grade mesh 只服务展示，不代表工业级签署",
                    ],
                },
            },
            "deliverables": [
                self._deliverable(
                    label="Session manifest",
                    summary="为 backward-facing-step 创建了一个单案例演示会话，并启用了 demo-grade mesh 展示模式。",
                    path=manifest_path,
                    preview=self._preview_json(manifest_path),
                )
            ],
            "conclusion": "观众现在已经知道这次要跑哪个案例，以及为什么它在物理上适合做现场主讲。",
        }

    def _run_geometry_preprocess(self, state: dict[str, Any]) -> dict[str, Any]:
        bundle_dir = Path(state["context"]["bundle_dir"])
        export_summary = self.regression_lane._export_bundle(  # noqa: SLF001 - thin demo adapter
            fixture_name=self.fixture_name,
            output_dir=bundle_dir,
        )
        self.regression_lane._apply_mesh_profile_overlay(  # noqa: SLF001 - runtime-owned demo overlay
            fixture_name=self.fixture_name,
            bundle_dir=bundle_dir,
            mesh_profile=state["mesh_profile"],
        )
        state["context"]["export_summary"] = export_summary
        semantics_path = bundle_dir / "geometry_semantics.json"
        repair_plan_path = bundle_dir / "repair_plan.json"
        semantics = json.loads(semantics_path.read_text(encoding="utf-8"))
        state["context"]["bundle_identity"] = {
            "case_id": int(semantics["case_id"]),
            "project_id": int(semantics["project_id"]),
            "geometry_id": str(semantics["geometry_id"]),
        }
        return {
            "display": {
                "kind": "json",
                "title": "几何预处理已产出 canonical bundle",
                "summary": "这一步调用了真实 producer 导出路径，并在 runtime 侧叠加了 demo mesh overlay，以提升舞台可见性。",
                "source": "aircraft-cad-report export + runtime demo overlay",
                "content": {
                    "export_summary": export_summary,
                    "geometry_identity": state["context"]["bundle_identity"],
                },
            },
            "deliverables": [
                self._deliverable(
                    label="geometry_semantics.json",
                    summary="几何语义身份与 canonical 几何元数据已经跨过 producer 边界。",
                    path=semantics_path,
                    preview=self._preview_json(semantics_path),
                ),
                self._deliverable(
                    label="repair_plan.json",
                    summary="producer 侧的 repair intent 已经以结构化产物形式导出。",
                    path=repair_plan_path,
                    preview=self._preview_json(repair_plan_path),
                ),
            ],
            "conclusion": "上游几何智能链路确实执行了，而且真的产出了 runtime 可消费的 bundle。",
        }

    def _run_bundle_review(self, state: dict[str, Any]) -> dict[str, Any]:
        bundle_dir = Path(state["context"]["bundle_dir"])
        files = [
            "geometry_semantics.json",
            "repair_plan.json",
            "mesh_strategy.json",
            "bc_strategy.json",
            "initial_field_priors.json",
        ]
        manifest = {
            "bundle_dir": str(bundle_dir),
            "files": [
                {
                    "name": name,
                    "exists": (bundle_dir / name).exists(),
                    "size_bytes": (bundle_dir / name).stat().st_size if (bundle_dir / name).exists() else 0,
                }
                for name in files
            ],
        }
        manifest_path = Path(state["context"]["step_artifacts_dir"]) / "bundle_manifest.json"
        self._write_json(manifest_path, manifest)
        return {
            "display": {
                "kind": "bundle_manifest",
                "title": "Bundle 交付确认：5 个 canonical 产物已跨过契约边界",
                "summary": "这一步把 producer → runtime 的契约边界显式摊开，先让观众看到系统真正收到了什么。",
                "source": "bundle export output",
                "content": manifest,
            },
            "deliverables": [
                self._deliverable(
                    label=name,
                    summary=f"canonical bundle 产物：{name}",
                    path=bundle_dir / name,
                    preview=self._preview_json(bundle_dir / name),
                )
                for name in files
            ],
            "conclusion": "现在可以明确看到，在 planning 和 meshing 之前，runtime 到底接收了哪些正式产物。",
        }

    def _run_planning(self, state: dict[str, Any]) -> dict[str, Any]:
        bundle_dir = Path(state["context"]["bundle_dir"])
        identity = self.mvp_service._load_bundle_identity(bundle_dir)  # noqa: SLF001 - reuse existing helper
        with self._open_db(state) as db:
            paths_module._path_manager = PathManager(self.repo_root)
            project = self.mvp_service._create_project(  # noqa: SLF001
                db,
                project_id=identity["project_id"],
                project_name="Interactive Demo MVP",
            )
            case = self.mvp_service._create_case(  # noqa: SLF001
                db,
                case_id=identity["case_id"],
                project_id=project.id,
                case_name="Backward Facing Step Interactive Demo",
                geometry_id=identity["geometry_id"],
            )
            runtime_inputs = self.mvp_service._write_runtime_inputs(  # noqa: SLF001
                bundle_dir=bundle_dir,
                project_id=project.id,
                case_id=case.id,
            )
            planner = CasePlannerService()
            plan = planner.plan_case_with_intake(
                case=case,
                db=db,
                mesh_readiness_path=str(runtime_inputs["mesh_readiness"]),
                patch_map_path=str(runtime_inputs["patch_map"]),
                user_overrides=self.mvp_service._build_user_overrides(bundle_dir),  # noqa: SLF001
                geometry_bundle_path=str(bundle_dir),
            )
            report_paths = planner.get_report_paths(project.id, case.id)

        state["context"].update(
            {
                "project_id": identity["project_id"],
                "case_id": identity["case_id"],
                "geometry_id": identity["geometry_id"],
                "solver_name": plan.solver.value,
                "patch_map_path": str(runtime_inputs["patch_map"]),
                "mesh_readiness_path": str(runtime_inputs["mesh_readiness"]),
                "case_plan_path": str(report_paths["case_plan"]),
                "case_generation_report_path": str(report_paths["case_generation_report"]),
                "physics_plan_path": str(report_paths["physics_plan"]),
                "case_manifest_path": str(report_paths["case_manifest"]),
            }
        )
        planning_summary_path = Path(state["context"]["step_artifacts_dir"]) / "planning_summary.json"
        planning_summary = {
            "project_id": identity["project_id"],
            "case_id": identity["case_id"],
            "geometry_id": identity["geometry_id"],
            "solver": plan.solver.value,
            "warnings": plan.warnings,
            "runtime_inputs": {key: str(value) for key, value in runtime_inputs.items()},
        }
        self._write_json(planning_summary_path, planning_summary)

        return {
            "display": {
                "kind": "planning_summary",
                "title": "Runtime planning 已把 bundle 意图翻译成 solver-ready 计划",
                "summary": "planner 消费了真实 bundle 产物，并写出了 runtime inputs、case plan 与 generation metadata。",
                "source": "CasePlannerService",
                "content": planning_summary,
            },
            "deliverables": [
                self._deliverable(
                    label="patch_map.json",
                    summary="runtime 持有的 bundle BC intent → OpenFOAM patches 映射。",
                    path=Path(state["context"]["patch_map_path"]),
                    preview=self._preview_json(Path(state["context"]["patch_map_path"])),
                ),
                self._deliverable(
                    label="mesh_readiness.json",
                    summary="runtime adapter 写出的 mesh readiness 产物。",
                    path=Path(state["context"]["mesh_readiness_path"]),
                    preview=self._preview_json(Path(state["context"]["mesh_readiness_path"])),
                ),
                self._deliverable(
                    label="case_plan.json",
                    summary="这个案例的 solver、boundary 与 runtime planning 视图。",
                    path=Path(state["context"]["case_plan_path"]),
                    preview=self._preview_json(Path(state["context"]["case_plan_path"])),
                ),
            ],
            "conclusion": "bundle 语义现在已经真正转成了可执行的 runtime planning 产物。",
        }

    def _run_mesh(self, state: dict[str, Any]) -> dict[str, Any]:
        with self._open_db(state) as db:
            generator = FoamCaseGeneratorService(config=CaseGenerationConfig(overwrite_existing=True))
            generation = generator.generate_case(
                case_id=int(state["context"]["case_id"]),
                case_plan_path=state["context"]["case_plan_path"],
                mesh_readiness_path=state["context"]["mesh_readiness_path"],
                patch_map_path=state["context"]["patch_map_path"],
                output_dir=str(Path(state["context"]["case_plan_path"]).parent),
                db=db,
            )
            case_dir = Path(generation.case_directory)
            docker = OpenFOAMDockerClient(
                container_name=self.container_name,
                workspace_host=self.repo_root,
            )
            container_case_dir = self.mvp_service._to_container_case_dir(case_dir)  # noqa: SLF001
            blockmesh_path = case_dir / "log.blockMesh"
            blockmesh_result = docker.execute(
                command="blockMesh",
                working_dir=container_case_dir,
                timeout=600,
                save_log=blockmesh_path,
            )
            if not blockmesh_result.success:
                raise InteractiveDemoError(blockmesh_result.stderr or blockmesh_result.stdout or "blockMesh failed")

            checkmesh_path = case_dir / "log.checkMesh"
            checkmesh_result = docker.execute(
                command="checkMesh",
                working_dir=container_case_dir,
                timeout=600,
                save_log=checkmesh_path,
            )
            if not checkmesh_result.success:
                raise InteractiveDemoError(checkmesh_result.stderr or checkmesh_result.stdout or "checkMesh failed")

            runner = RunnerService(db_session=db)
            mesh_metrics = runner.monitor.check_mesh_quality(checkmesh_result.stdout + checkmesh_result.stderr)

        state["context"].update(
            {
                "generated_case_path": str(case_dir),
                "blockmesh_log_path": str(blockmesh_path),
                "checkmesh_log_path": str(checkmesh_path),
                "mesh_metrics": mesh_metrics,
                "case_generation_report_path": state["context"].get("case_generation_report_path"),
            }
        )
        self._append_log(state, f"Mesh generated at {case_dir}.")
        self._append_log(
            state,
            f"checkMesh 判定：mesh_ok={mesh_metrics.get('mesh_ok')}，cells={mesh_metrics.get('n_cells')}。",
        )

        return {
            "display": {
                "kind": "image",
                "title": "结构化网格与 checkMesh 证据",
                "summary": "左侧网格图是舞台友好的结构视图，下方卡片则来自本次会话真实生成的 mesh 与 checkMesh 结果。",
                "source": "reference mesh panel + live blockMesh/checkMesh outputs",
                "image_key": "mesh_structure_panel",
                "image_caption": "这张图解释的是：台阶附近生成出来的 structured mesh 实际长什么样。",
                "metrics": mesh_metrics,
            },
            "deliverables": [
                self._deliverable(
                    label="blockMeshDict",
                    summary="本次 live session 真实生成的 OpenFOAM mesh dictionary。",
                    path=case_dir / "system" / "blockMeshDict",
                    preview=self._preview_text(case_dir / "system" / "blockMeshDict"),
                ),
                self._deliverable(
                    label="log.blockMesh",
                    summary="本次会话的真实 mesh generation log。",
                    path=blockmesh_path,
                    preview=self._preview_text(blockmesh_path),
                ),
                self._deliverable(
                    label="log.checkMesh",
                    summary="本次生成 case 的 mesh quality verdict。",
                    path=checkmesh_path,
                    preview=self._preview_text(checkmesh_path),
                ),
            ],
            "conclusion": "现在既能看到网格长什么样，也能看到真实 checkMesh 证据说明它确实可运行。",
        }

    def _run_solver(self, state: dict[str, Any]) -> dict[str, Any]:
        case_dir = Path(state["context"]["generated_case_path"])
        with self._open_db(state) as db:
            case = db.query(Case).filter(Case.id == int(state["context"]["case_id"])).first()
            if case is None:
                raise InteractiveDemoError("Case record not found for solver step.")

            runner = RunnerService(db_session=db)
            preflight = runner.run_preflight(
                case_id=case.id,
                case_dir=case_dir,
                db=db,
                case_status=case.status,
                physics_plan_path=Path(state["context"]["physics_plan_path"]),
                case_manifest_path=Path(state["context"]["case_manifest_path"]),
            )
            if not preflight.can_proceed:
                raise InteractiveDemoError("Preflight blocked solver execution.")

            mesh_validation = runner.run_mesh_validation(
                case_id=case.id,
                case_dir=case_dir,
                db=db,
                case_status=case.status,
                checkmesh_output=Path(state["context"]["checkmesh_log_path"]).read_text(encoding="utf-8"),
                metrics=state["context"]["mesh_metrics"],
            )
            if not mesh_validation.can_proceed:
                raise InteractiveDemoError("Mesh validation blocked solver execution.")

            docker = OpenFOAMDockerClient(
                container_name=self.container_name,
                workspace_host=self.repo_root,
            )
            solver_name = state["context"]["solver_name"]
            solver_log_path = case_dir / f"log.{solver_name}"
            solver_result = docker.execute(
                command=solver_name,
                working_dir=self.mvp_service._to_container_case_dir(case_dir),  # noqa: SLF001
                timeout=1800,
                save_log=solver_log_path,
            )
            if not solver_result.success:
                raise InteractiveDemoError(solver_result.stderr or solver_result.stdout or f"{solver_name} failed")

            log_content = solver_result.stdout + "\n" + solver_result.stderr
            session_id = f"interactive-{state['session_id']}"
            runtime_status, residual_summary = runner.monitor.analyze_log(
                log_content=log_content,
                session_id=session_id,
                case_id=case.id,
            )
            forces_summary = runner.monitor.parse_forces_summary(log_content)

        residual_series = self._extract_residual_series(Path(solver_log_path))
        solver_summary_path = Path(state["context"]["step_artifacts_dir"]) / "solver_summary.json"
        solver_summary = {
            "solver_name": state["context"]["solver_name"],
            "runtime_status": runtime_status.model_dump(mode="json"),
            "residual_summary": residual_summary.model_dump(mode="json"),
            "force_summary": forces_summary,
            "preflight_report": preflight.model_dump(mode="json"),
            "mesh_validation_report": mesh_validation.model_dump(mode="json"),
        }
        self._write_json(solver_summary_path, solver_summary)
        state["context"].update(
            {
                "solver_log_path": str(solver_log_path),
                "runtime_status": runtime_status.model_dump(mode="json"),
                "residual_summary": residual_summary.model_dump(mode="json"),
                "forces_summary": forces_summary,
                "preflight_report": preflight.model_dump(mode="json"),
                "mesh_validation_report": mesh_validation.model_dump(mode="json"),
                "solver_summary_path": str(solver_summary_path),
            }
        )
        self._append_log(state, f"求解完成，convergence hint={residual_summary.convergence_hint}。")

        return {
            "display": {
                "kind": "residual_chart",
                "title": "求解器运行与残差监视",
                "summary": "这张曲线来自本次会话的真实 solver log。先通过 preflight 和 mesh validation，再由 simpleFoam 真实推进。",
                "source": "live solver log",
                "series": residual_series,
                "runtime_status": runtime_status.model_dump(mode="json"),
                "residual_summary": residual_summary.model_dump(mode="json"),
            },
            "deliverables": [
                self._deliverable(
                    label="log.simpleFoam",
                    summary="本次 demo session 真实生成的 solver log。",
                    path=solver_log_path,
                    preview=self._preview_text(Path(solver_log_path)),
                ),
                self._deliverable(
                    label="solver_summary.json",
                    summary="由 solver log 提取出的结构化 runtime status 与 residual summary。",
                    path=solver_summary_path,
                    preview=self._preview_json(solver_summary_path),
                ),
            ],
            "conclusion": "求解器确实推进了，页面现在展示的是本次真实会话留下来的残差历史。",
        }

    def _run_qa(self, state: dict[str, Any]) -> dict[str, Any]:
        with self._open_db(state) as db:
            case = db.query(Case).filter(Case.id == int(state["context"]["case_id"])).first()
            if case is None:
                raise InteractiveDemoError("Case record not found for QA step.")
            runner = RunnerService(db_session=db)
            session_id = f"interactive-{state['session_id']}"
            numerics = runner.run_numerics_validation(
                case_id=case.id,
                db=db,
                case_status=CaseStatus.RUNNING.value,
                session_id=session_id,
                runtime_status=state["context"]["runtime_status"],
                residual_summary=state["context"]["residual_summary"],
            )
            physics = runner.run_physics_validation(
                case_id=case.id,
                db=db,
                case_status=CaseStatus.NUMERICALLY_VALID.value,
                session_id=session_id,
                runtime_status=state["context"]["runtime_status"],
                residual_summary=state["context"]["residual_summary"],
                forces_summary=state["context"]["forces_summary"],
            )
            db.refresh(case)
            case_status = case.status

        qa_summary_path = Path(state["context"]["step_artifacts_dir"]) / "qa_summary.json"
        qa_summary = {
            "preflight_passed": bool(state["context"]["preflight_report"].get("can_proceed")),
            "mesh_validation_passed": bool(state["context"]["mesh_validation_report"].get("can_proceed")),
            "numerics_can_proceed": bool(numerics.can_proceed),
            "physics_can_proceed": bool(physics.can_proceed),
            "case_status": case_status,
            "intervention_generated": case_status == CaseStatus.NEEDS_REVIEW.value,
            "preflight_report_path": self._artifact_path_or_none(state["context"]["preflight_report"]),
        }
        self._write_json(qa_summary_path, qa_summary)
        state["context"].update(
            {
                "numerics_report": numerics.model_dump(mode="json"),
                "physics_report": physics.model_dump(mode="json"),
                "case_status": case_status,
                "qa_summary": qa_summary,
                "qa_summary_path": str(qa_summary_path),
            }
        )

        return {
            "display": {
                "kind": "image",
                "title": "Backward-facing-step 的 Physics / QA 判据",
                "summary": "这一步把真实 QA 结果与 internal-flow 主图放在一起，让观众把判据和流动结构对应起来。",
                "source": "live QA reports + reference internal-flow panel",
                "image_key": "internal_flow_feature_panel",
                "image_caption": "这张图解释了 QA 判据到底在保护什么：清楚的台阶、回流 pocket 和下游再发展结构。",
                "qa_summary": qa_summary,
            },
            "deliverables": [
                self._deliverable(
                    label="numerics_validation_report",
                    summary="本次会话的真实 numerics gate 结果。",
                    path=Path(self.path_manager.workspace / f"artifacts/case_{state['context']['case_id']}/numerics_validation/numerics_validation_report.json"),
                    preview=self._preview_json(Path(self.path_manager.workspace / f"artifacts/case_{state['context']['case_id']}/numerics_validation/numerics_validation_report.json")),
                ),
                self._deliverable(
                    label="physics_validation_report",
                    summary="本次会话的真实 physics gate 结果。",
                    path=Path(self.path_manager.workspace / f"artifacts/case_{state['context']['case_id']}/physics_validation/physics_validation_report.json"),
                    preview=self._preview_json(Path(self.path_manager.workspace / f"artifacts/case_{state['context']['case_id']}/physics_validation/physics_validation_report.json")),
                ),
                self._deliverable(
                    label="qa_summary.json",
                    summary="本次 live session 的 mesh / numerics / physics 判据汇总。",
                    path=qa_summary_path,
                    preview=self._preview_json(qa_summary_path),
                ),
            ],
            "conclusion": "现在可以明确看到：mesh、numerics 和 physics 判据来自真实 QA 服务，不是前端自己编的状态灯。",
        }

    def _run_delivery(self, state: dict[str, Any]) -> dict[str, Any]:
        qa = state["context"]["qa_summary"]
        allowed = bool(
            qa["preflight_passed"]
            and qa["mesh_validation_passed"]
            and qa["numerics_can_proceed"]
            and qa["physics_can_proceed"]
        )
        delivery = {
            "allowed_to_deliver": allowed,
            "mesh_gate": qa["mesh_validation_passed"],
            "numerics_gate": qa["numerics_can_proceed"],
            "physics_gate": qa["physics_can_proceed"],
            "objective_gate": allowed,
            "objective_scope": "MVP demo delivery objective",
            "why_stop_here": (
                "Not because the solver merely stopped, but because mesh, numerics, physics, and the current demo objective all allow us to stop here."
                if allowed
                else "One or more gates did not allow demo delivery."
            ),
        }
        delivery_path = Path(state["context"]["step_artifacts_dir"]) / "delivery_decision.json"
        self._write_json(delivery_path, delivery)
        state["context"]["delivery_decision"] = delivery

        return {
            "display": {
                "kind": "delivery_board",
                "title": "交付判定：为什么这次可以在这里收口",
                "summary": "这是一个基于真实 QA 输出拼起来的 demo decision board，用来把“为什么现在可以停”讲清楚。",
                "source": "demo orchestration adapter over real QA outputs",
                "delivery": delivery,
            },
            "deliverables": [
                self._deliverable(
                    label="delivery_decision.json",
                    summary="由真实 QA 判据推导出来的 interactive demo 交付理由。",
                    path=delivery_path,
                    preview=self._preview_json(delivery_path),
                ),
            ],
            "conclusion": "现在收口理由已经明确：不是因为 solver 恰好结束了，而是因为各层 gate 允许交付。",
        }

    def _run_intervention(self, state: dict[str, Any]) -> dict[str, Any]:
        qa = state["context"]["qa_summary"]
        triggered = bool(qa.get("intervention_generated"))
        governance = {
            "triggered": triggered,
            "stage": "idle" if not triggered else "needs_review",
            "explanation": (
                "No intervention was triggered in this live demo because the case stayed green and never entered needs_review."
                if not triggered
                else "Intervention artifacts were generated because a QA gate escalated the case to needs_review."
            ),
            "boundary": "Advisory-only, non-executing. This path explains and escalates; it does not auto-change solver settings.",
        }
        governance_path = Path(state["context"]["step_artifacts_dir"]) / "intervention_status.json"
        self._write_json(governance_path, governance)
        state["context"]["intervention_status"] = governance

        return {
            "display": {
                "kind": "governance",
                "title": "Intervention / 治理状态",
                "summary": "即使治理链这次没有触发，我们也要把它显式展示出来。green path 下，正确答案就是“没有触发”。",
                "source": "demo orchestration adapter over QA outcome",
                "content": governance,
            },
            "deliverables": [
                self._deliverable(
                    label="intervention_status.json",
                    summary="本次 live demo session 的治理状态摘要。",
                    path=governance_path,
                    preview=self._preview_json(governance_path),
                ),
            ],
            "conclusion": "观众现在可以明确看到：治理链是存在的，但它只在失败路径激活，而且始终保持 advisory-only。",
        }

    # ------------------------------------------------------------------
    # Session utilities
    # ------------------------------------------------------------------

    def reference_asset_path(self, asset_key: str) -> Path:
        filename = REFERENCE_ASSETS.get(asset_key)
        if filename is None:
            raise InteractiveDemoError(f"Unknown reference asset: {asset_key}")
        path = self.docs_asset_root / filename
        if not path.exists():
            raise InteractiveDemoError(f"Reference asset not found: {path}")
        return path

    def session_file_path(self, session_id: str, relative_path: str) -> Path:
        state = self._load_state(session_id)
        root = Path(state["session_dir"]).resolve()
        candidate = (root / relative_path).resolve()
        if root not in candidate.parents and candidate != root:
            raise InteractiveDemoError("Requested file path is outside the session directory.")
        if not candidate.exists():
            raise InteractiveDemoError(f"Session file not found: {candidate}")
        return candidate

    def _ensure_step_is_next(self, state: dict[str, Any], step_id: str) -> None:
        steps = state["steps"]
        ids = [step["id"] for step in steps]
        if step_id not in ids:
            raise InteractiveDemoError(f"Unknown step: {step_id}")
        target_index = ids.index(step_id)
        for step in steps[:target_index]:
            if step["status"] != "completed":
                raise InteractiveDemoError(f"Step '{step['label']}' must complete before '{step_id}'.")

    def _get_step(self, state: dict[str, Any], step_id: str) -> dict[str, Any]:
        for step in state["steps"]:
            if step["id"] == step_id:
                return step
        raise InteractiveDemoError(f"Unknown step: {step_id}")

    def _session_dir(self, session_id: str) -> Path:
        return self.session_root / session_id

    def _state_path(self, session_id: str) -> Path:
        return self._session_dir(session_id) / "session_state.json"

    def _load_state(self, session_id: str) -> dict[str, Any]:
        path = self._state_path(session_id)
        if not path.exists():
            raise InteractiveDemoError(f"Interactive demo session not found: {session_id}")
        return json.loads(path.read_text(encoding="utf-8"))

    def _save_state(self, state: dict[str, Any]) -> None:
        state["updated_at"] = datetime.utcnow().isoformat()
        path = self._state_path(state["session_id"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    def _append_log(self, state: dict[str, Any], message: str) -> None:
        timestamp = datetime.utcnow().strftime("%H:%M:%S")
        state.setdefault("logs", []).append(f"[{timestamp}] {message}")
        state["logs"] = state["logs"][-40:]

    def _write_json(self, path: Path, payload: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def _deliverable(
        self,
        *,
        label: str,
        summary: str,
        path: Path,
        preview: str,
    ) -> dict[str, Any]:
        return {
            "label": label,
            "summary": summary,
            "path": str(path),
            "preview": preview,
        }

    def _preview_json(self, path: Path, *, limit: int = 1200) -> str:
        payload = json.loads(path.read_text(encoding="utf-8"))
        text = json.dumps(payload, indent=2)
        return text[:limit] + ("\n..." if len(text) > limit else "")

    def _preview_text(self, path: Path, *, lines: int = 18, chars: int = 1400) -> str:
        text = path.read_text(encoding="utf-8", errors="ignore")
        chunk = "\n".join(text.splitlines()[:lines])
        return chunk[:chars] + ("\n..." if len(chunk) > chars else "")

    def _open_db(self, state: dict[str, Any]):
        engine = get_engine(db_path=Path(state["context"]["db_path"]))
        Base.metadata.create_all(bind=engine)
        session_local = sessionmaker(bind=engine)

        class _DBContext:
            def __enter__(self_inner) -> Session:
                self_inner.session = session_local()
                return self_inner.session

            def __exit__(self_inner, exc_type, exc, tb) -> None:
                self_inner.session.close()

        return _DBContext()

    def _extract_residual_series(self, log_path: Path, *, max_points: int = 160) -> dict[str, Any]:
        series: dict[str, list[dict[str, float]]] = defaultdict(list)
        counters: dict[str, int] = defaultdict(int)
        for line in log_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            match = RESIDUAL_PATTERN.search(line)
            if not match:
                continue
            field = match.group(1)
            counters[field] += 1
            residual = max(float(match.group(2)), 1.0e-12)
            series[field].append({"x": counters[field], "y": residual})

        payload = []
        colors = {
            "p": "#ef4444",
            "Ux": "#3b82f6",
            "Uy": "#14b8a6",
            "Uz": "#8b5cf6",
            "k": "#f59e0b",
            "epsilon": "#22c55e",
        }
        for field, points in series.items():
            if len(points) > max_points:
                stride = max(1, len(points) // max_points)
                points = points[::stride]
            payload.append(
                {
                    "field": field,
                    "color": colors.get(field, "#94a3b8"),
                    "points": points,
                }
            )
        return {
            "series": payload,
            "y_scale": "log10",
        }

    @staticmethod
    def _artifact_path_or_none(report_payload: dict[str, Any]) -> str | None:
        metadata = report_payload.get("metadata", {})
        artifact_paths = metadata.get("artifact_paths", {})
        if artifact_paths:
            return next(iter(artifact_paths.values()))
        return None
