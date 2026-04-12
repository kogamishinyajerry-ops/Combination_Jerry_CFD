"""
业务逻辑错误类

处理 CAD 处理、网格生成、仿真等业务逻辑相关的错误。
"""

from .base import CFDWorkbenchError, ErrorCategory, ErrorSeverity


class CADProcessingError(CFDWorkbenchError):
    """
    CAD 处理错误

    当 CAD 文件处理、几何修复、组件识别失败时抛出。
    """

    def __init__(
        self,
        message: str,
        *,
        file_name: Optional[str] = None,
        file_format: Optional[str] = None,
        processing_stage: str = "",
        **kwargs,
    ):
        kwargs.setdefault("category", ErrorCategory.BUSINESS_LOGIC)
        super().__init__(message, **kwargs)

        self.file_name = file_name
        self.file_format = file_format
        self.processing_stage = processing_stage

        if file_name:
            self.with_detail("file", file_name)
        if file_format:
            self.with_detail("format", file_format)
        if processing_stage:
            self.with_detail("stage", processing_stage)

    @staticmethod
    def unsupported_format(file_name: str, file_format: str) -> "CADProcessingError":
        """不支持的文件格式"""
        return CADProcessingError(
            f"Unsupported CAD file format: {file_format}",
            file_name=file_name,
            file_format=file_format,
            suggestions=[
                "Use STEP (.stp, .step) or IGES (.igs, .iges) format",
                "Verify file is exported from CAD software properly",
            ],
        )

    @staticmethod
    def geometry_invalid(file_name: str, reason: str) -> "CADProcessingError":
        """几何体无效"""
        return CADProcessingError(
            f"Invalid geometry in {file_name}: {reason}",
            file_name=file_name,
            processing_stage="validation",
            suggestions=[
                "Check CAD model for errors",
                "Run geometry healing tools",
                "Ensure proper export settings",
            ],
        )


class MeshGenerationError(CFDWorkbenchError):
    """
    网格生成错误

    当网格生成、质量检查失败时抛出。
    """

    def __init__(
        self,
        message: str,
        *,
        mesh_type: str = "",
        stage: str = "",  # surface, volume, quality_check
        **kwargs,
    ):
        kwargs.setdefault("category", ErrorCategory.BUSINESS_LOGIC)
        super().__init__(message, **kwargs)

        self.mesh_type = mesh_type
        self.stage = stage

        if mesh_type:
            self.with_detail("mesh_type", mesh_type)
        if stage:
            self.with_detail("stage", stage)

    @staticmethod
    def quality_check_failed(quality_metric: str, actual_value: float, threshold: float) -> "MeshGenerationError":
        """质量检查失败"""
        return MeshGenerationError(
            f"Mesh quality check failed: {quality_metric} = {actual_value:.3f} (threshold: {threshold:.3f})",
            stage="quality_check",
            details={"metric": quality_metric, "actual": actual_value, "threshold": threshold},
            suggestions=[
                "Check geometry quality",
                "Adjust mesh size parameters",
                "Review CAD model for issues",
            ],
        )


class SimulationError(CFDWorkbenchError):
    """
    仿真错误

    当 OpenFOAM 仿真设置失败或求解出错时抛出。
    """

    def __init__(
        self,
        message: str,
        *,
        solver: str = "",
        case_directory: str = "",
        log_file: str = "",
        exit_code: Optional[int] = None,
        **kwargs,
    ):
        kwargs.setdefault("category", ErrorCategory.BUSINESS_LOGIC)
        super().__init__(message, **kwargs)

        self.solver = solver
        self.case_directory = case_directory
        self.log_file = log_file
        self.exit_code = exit_code

        if solver:
            self.with_detail("solver", solver)
        if case_directory:
            self.with_detail("case_dir", case_directory)
        if exit_code is not None:
            self.with_detail("exit_code", exit_code)

    @staticmethod
    def solver_failed(solver: str, exit_code: int, log_snippet: str = "") -> -> "SimulationError":
        """求解器失败"""
        return SimulationError(
            f"Solver '{solver}' failed with exit code {exit_code}",
            solver=solver,
            exit_code=exit_code,
            details={"log_snippet": log_snippet[:200]} if log_snippet else None,
            suggestions=[
                "Check solver log file for errors",
                "Verify case setup and boundary conditions",
                "Ensure proper mesh quality",
                "Review solver compatibility",
            ],
        )


class PostProcessingError(CFDWorkbenchError):
    """
    后处理错误

    当结果处理、可视化生成、报告生成失败时抛出。
    """

    def __init__(
        self,
        message: str,
        *,
        processing_type: str = "",  # plot, report, export
        **kwargs,
    ):
        kwargs.setdefault("category", ErrorCategory.BUSINESS_LOGIC)
        super().__init__(message, **kwargs)

        self.processing_type = processing_type

        if processing_type:
            self.with_detail("type", processing_type)
