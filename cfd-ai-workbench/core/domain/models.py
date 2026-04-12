"""SQLAlchemy ORM models for the Step 1 skeleton."""

from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from .enums import ArtifactStatus, ArtifactType, CaseStatus, EventType


class OptimizationCaseStatus:
    """优化案例状态常量"""
    DRAFT = "draft"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    ARCHIVED = "archived"


class StudyStatus:
    """研究状态常量"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Base(DeclarativeBase):
    """Base class for all ORM models."""


class Project(Base):
    """
    A Project is a container for related CFD cases.

    Projects help organize multiple cases that share a common goal,
    e.g., "External Flow Analysis - Wing Design" or "Internal Flow - Valve Optimization".
    """
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    cases: Mapped[list["Case"]] = relationship(
        "Case", back_populates="project", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Project(id={self.id}, name='{self.name}')>"


class Case(Base):
    """
    A Case represents a single CFD analysis workflow.

    Each case goes through a state machine from upload to completion,
    tracking all artifacts and events along the way.
    """
    __tablename__ = "cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default=CaseStatus.UPLOADED.value
    )

    # Input file information
    input_file_name: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    input_file_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)

    # Workspace location for this case's artifacts
    workspace_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)

    # Failure tracking
    failure_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Simulation parameters (for future use)
    simulation_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    solver: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Metadata (flexible JSON storage for extension)
    metadata_json: Mapped[Optional[dict]] = mapped_column("metadata", JSON, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    project: Mapped["Project"] = relationship("Project", back_populates="cases")
    artifacts: Mapped[list["Artifact"]] = relationship(
        "Artifact", back_populates="case", cascade="all, delete-orphan"
    )
    events: Mapped[list["CaseEvent"]] = relationship(
        "CaseEvent", back_populates="case", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Case(id={self.id}, name='{self.name}', status='{self.status}')>"

    def get_status(self) -> CaseStatus:
        """Get the current status as an enum."""
        return CaseStatus(self.status)

    def set_status(self, status: CaseStatus) -> None:
        """Set the current status from an enum."""
        self.status = status.value

class Artifact(Base):
    """
    An Artifact represents any file or output associated with a case.

    Artifacts include:
    - Input CAD files
    - Quality reports
    - Healed geometry
    - Mesh files
    - OpenFOAM case directories
    - Result files
    - Visualizations
    - Reports
    """
    __tablename__ = "artifacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.id"), nullable=False, index=True
    )
    artifact_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default=ArtifactStatus.PENDING.value
    )

    # The path is relative to the case workspace
    relative_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)

    # Additional fields for direct file access (absolute paths)
    file_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    metadata_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)

    # Flexible metadata for different artifact types
    # Example: for mesh artifacts -> {cell_count: 1000000, quality: 0.8}
    metadata_json: Mapped[Optional[dict]] = mapped_column("metadata", JSON, nullable=True)

    # File size in bytes (optional)
    size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )

    # Relationships
    case: Mapped["Case"] = relationship("Case", back_populates="artifacts")

    def __repr__(self) -> str:
        return f"<Artifact(id={self.id}, type='{self.artifact_type}', path='{self.relative_path}')>"

    def get_artifact_type(self) -> ArtifactType:
        """Get the artifact type as an enum."""
        return ArtifactType(self.artifact_type)

    def get_status(self) -> ArtifactStatus:
        """Get the artifact status as an enum."""
        return ArtifactStatus(self.status)


class CaseEvent(Base):
    """
    A CaseEvent records any state transition or significant event.

    This provides a complete audit trail for each case, enabling:
    - Timeline visualization
    - Debugging failed workflows
    - Recovery and retry logic
    """
    __tablename__ = "case_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cases.id"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)

    # State transition tracking
    from_status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    to_status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Human-readable message
    message: Mapped[str] = mapped_column(Text, nullable=False)

    # Additional structured data
    metadata_json: Mapped[Optional[dict]] = mapped_column("metadata", JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )

    # Relationships
    case: Mapped["Case"] = relationship("Case", back_populates="events")

    def __repr__(self) -> str:
        return f"<CaseEvent(id={self.id}, type='{self.event_type}', message='{self.message[:50]}...')>"

    def get_event_type(self) -> EventType:
        """Get the event type as an enum."""
        return EventType(self.event_type)


# =============================================================================
# Optimization and Parametric Study Models
# =============================================================================

class OptimizationCase(Base):
    """
    优化案例

    存储参数化研究、优化任务和结果的完整案例。
    """
    __tablename__ = "optimization_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)

    # 基本信息
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default=OptimizationCaseStatus.DRAFT
    )

    # 用户信息
    created_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # 参数化研究数据 (JSON 存储)
    parameters: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    objectives: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    constraints: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # 优化配置
    optimization_method: Mapped[str] = mapped_column(
        String(50), nullable=False, default="genetic"
    )
    optimization_config: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # 关联的研究
    study_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)

    # 结果数据
    optimization_result: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # 元数据
    tags: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # List[str] stored as JSON
    parent_case_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_favorite: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def __repr__(self) -> str:
        return f"<OptimizationCase(id={self.id}, case_id='{self.case_id}', name='{self.name}')>"


class ParametricStudy(Base):
    """
    参数化研究

    管理多组参数样本的批量运行。
    """
    __tablename__ = "parametric_studies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    study_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)

    # 基本信息
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default=StudyStatus.PENDING
    )

    # 用户信息
    created_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # 参数定义 (JSON: List[Parameter dict])
    parameters: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # 目标定义 (JSON: List[Objective dict])
    objectives: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # 研究配置
    sampling_method: Mapped[str] = mapped_column(String(50), nullable=False, default="latin_hypercube")
    num_samples: Mapped[int] = mapped_column(Integer, nullable=False, default=10)

    # 并行配置
    parallel: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    num_cores: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # 进度跟踪
    samples_completed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    samples_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # 结果摘要
    sensitivity_results: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    pareto_front: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # 关联案例
    case_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    def __repr__(self) -> str:
        return f"<ParametricStudy(id={self.id}, study_id='{self.study_id}', name='{self.name}')>"


class StudySample(Base):
    """
    研究样本

    存储参数化研究中的单个样本及其结果。
    """
    __tablename__ = "study_samples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sample_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)

    # 关联研究
    study_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("parametric_studies.study_id"),
        nullable=False, index=True
    )

    # 样本索引
    sample_index: Mapped[int] = mapped_column(Integer, nullable=False)

    # 参数值 (JSON: Dict[str, float])
    parameter_values: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # 目标值 (JSON: Dict[str, float])
    objective_values: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # 状态
    status: Mapped[str] = mapped_column(String(50), nullable=False, default=StudyStatus.PENDING)

    # 执行信息
    job_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    execution_time: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # 错误信息
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    def __repr__(self) -> str:
        return f"<StudySample(id={self.id}, sample_id='{self.sample_id}', status='{self.status}')>"


class BenchmarkResult(Base):
    """
    基准测试结果

    存储用于对比的案例结果。
    """
    __tablename__ = "benchmark_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)

    # 基本信息
    case_name: Mapped[str] = mapped_column(String(255), nullable=False)

    # 参数 (JSON: Dict[str, Any])
    parameters: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # 输出结果 (JSON: Dict[str, float])
    outputs: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # 执行信息
    execution_time: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # 网格和求解器信息 (JSON)
    mesh_info: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    solver_info: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # 状态
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="completed")

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )

    def __repr__(self) -> str:
        return f"<BenchmarkResult(id={self.id}, case_id='{self.case_id}', name='{self.case_name}')>"


class MPIJob(Base):
    """
    MPI 并行作业记录

    存储并行作业的状态和结果。
    """
    __tablename__ = "mpi_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)

    # 作业配置
    job_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    solver: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    case_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)

    # 并行配置
    num_cores: Mapped[int] = mapped_column(Integer, nullable=False)
    nodes: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # List[str]
    scheduler: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # 状态
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="pending")

    # 提交信息
    submit_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    start_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # 结果
    exit_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    output_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )

    def __repr__(self) -> str:
        return f"<MPIJob(id={self.id}, job_id='{self.job_id}', status='{self.status}')>"
