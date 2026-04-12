"""
可视化处理器

提供 OpenFOAM 结果的可视化处理和数据提取。
"""

from __future__ import annotations

import re
import json
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple, Union
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

logger = logging.getLogger(__name__)


class PlotType(Enum):
    """图表类型"""
    LINE = "line"
    SCATTER = "scatter"
    CONTOUR = "contour"
    VECTOR = "vector"
    ISO_SURFACE = "iso_surface"
    STREAMLINE = "streamline"
    HEATMAP = "heatmap"
    BAR = "bar"
    HISTOGRAM = "histogram"


class FieldType(Enum):
    """场类型"""
    SCALAR = "scalar"
    VECTOR = "vector"
    TENSOR = "tensor"


@dataclass
class ResidualData:
    """残差数据"""
    iterations: List[int]
    values: Dict[str, List[float]]  # solver_name -> [residuals]
    final_values: Dict[str, float]
    converged: Dict[str, bool]
    solver: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "iterations": self.iterations,
            "values": self.values,
            "final_values": self.final_values,
            "converged": self.converged,
            "solver": self.solver,
        }


@dataclass
class FieldData:
    """场数据"""
    name: str
    field_type: FieldType
    min_value: float
    max_value: float
    average_value: float
    time_steps: List[float]
    boundary_data: Dict[str, Dict[str, float]] = field(default_factory=dict)
    internal_data: Optional[Dict[str, Any]] = None


@dataclass
class PlotData:
    """绘图数据"""
    plot_type: PlotType
    x_data: List[float]
    y_data: Union[List[float], List[List[float]]]
    x_label: str = ""
    y_label: str = ""
    title: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "plot_type": self.plot_type.value,
            "x_data": self.x_data,
            "y_data": self.y_data,
            "x_label": self.x_label,
            "y_label": self.y_label,
            "title": self.title,
            "metadata": self.metadata,
        }


class ResidualParser:
    """
    残差解析器

    从 OpenFOAM 日志文件中提取残差数据。
    """

    # 匹配残差行的正则表达式
    RESIDUAL_PATTERNS = [
        # simpleFoam, pimpleFoam 等
        r"Time\s*=\s*(\d+(?:\.\d+)?)\s*.*?",
        # 求解器特定残差
        r"(?:{0}):\s*solving\s+{0},\s+Initial\s+residual\s*=\s*([\d.e+-]+),\s+Final\s+residual\s*=\s*([\d.e+-]+),\s+No\s+iterations\s+(\d+)",
    ]

    def __init__(self):
        self._solvers = {
            "p": "p",
            "U": "Ux",
            "Ux": "Ux",
            "Uy": "Uy",
            "Uz": "Uz",
            "k": "k",
            "epsilon": "epsilon",
            "omega": "omega",
            "nuTilda": "nuTilda",
        }

    def parse_log_file(self, log_path: Path) -> ResidualData:
        """
        解析日志文件

        Args:
            log_path: 日志文件路径

        Returns:
            ResidualData 对象
        """
        if not log_path.exists():
            return ResidualData(
                iterations=[],
                values={},
                final_values={},
                converged={},
            )

        content = log_path.read_text()
        return self.parse_log_content(content)

    def parse_log_content(self, content: str) -> ResidualData:
        """
        解析日志内容

        Args:
            content: 日志内容

        Returns:
            ResidualData 对象
        """
        iterations = []
        residuals = {}

        # 逐行解析
        for line in content.split("\n"):
            # 解析时间步
            time_match = re.search(r"Time\s*=\s*([\d.e+-]+)", line)
            if time_match:
                time = float(time_match.group(1))
                iterations.append(int(time))

            # 解析残差
            # 格式: {solver}: Solving {solver}, Initial residual = {init}, Final residual = {final}, No Iterations {n}
            residual_match = re.search(
                r"(\w+):\s*Solving\s+\w+,\s+Initial\s+residual\s*=\s*([\d.e+-]+),\s+Final\s+residual\s*=\s*([\d.e+-]+)",
                line
            )
            if residual_match:
                solver = residual_match.group(1)
                initial = float(residual_match.group(2))
                final = float(residual_match.group(3))

                if solver not in residuals:
                    residuals[solver] = []
                residuals[solver].append(final)

        # 计算最终值和收敛状态
        final_values = {}
        converged = {}

        for solver, values in residuals.items():
            if values:
                final_values[solver] = values[-1]
                converged[solver] = values[-1] < 1e-6

        return ResidualData(
            iterations=iterations,
            values=residuals,
            final_values=final_values,
            converged=converged,
        )


class FieldDataExtractor:
    """
    场数据提取器

    从 OpenFOAM 场文件中提取数据用于可视化。
    """

    def extract_scalar_field(
        self,
        case_path: Path,
        field_name: str,
        time: float = None,
    ) -> Optional[FieldData]:
        """
        提取标量场数据

        Args:
            case_path: 案例路径
            field_name: 场名称 (p, U, k, etc.)
            time: 时间步，None 表示最后一个

        Returns:
            FieldData 对象
        """
        # 确定时间目录
        time_dirs = self._get_time_dirs(case_path)
        if not time_dirs:
            return None

        time_dir = time if time is not None else time_dirs[-1]
        field_path = case_path / str(time_dir) / field_name

        if not field_path.exists():
            return None

        # 解析场文件
        try:
            content = field_path.read_text()
            return self._parse_scalar_field(content, field_name)
        except Exception as e:
            logger.error(f"Error parsing field file {field_path}: {e}")
            return None

    def extract_vector_field(
        self,
        case_path: Path,
        field_name: str = "U",
        time: float = None,
    ) -> Optional[FieldData]:
        """
        提取向量场数据

        Args:
            case_path: 案例路径
            field_name: 场名称 (通常为 U)
            time: 时间步

        Returns:
            FieldData 对象
        """
        time_dirs = self._get_time_dirs(case_path)
        if not time_dirs:
            return None

        time_dir = time if time is not None else time_dirs[-1]
        field_path = case_path / str(time_dir) / field_name

        if not field_path.exists():
            return None

        try:
            content = field_path.read_text()
            return self._parse_vector_field(content, field_name)
        except Exception as e:
            logger.error(f"Error parsing vector field {field_path}: {e}")
            return None

    def _get_time_dirs(self, case_path: Path) -> List[float]:
        """获取时间目录列表"""
        time_dirs = []

        for entry in (case_path).iterdir():
            if entry.is_dir() and entry.name.isdigit():
                time_dirs.append(float(entry.name))

        return sorted(time_dirs)

    def _parse_scalar_field(self, content: str, name: str) -> FieldData:
        """解析标量场"""
        # 提取内部场值
        values = []
        boundary_values = {}

        # 解析非均匀场
        in_internal = False
        current_boundary = None

        for line in content.split("\n"):
            line = line.strip()

            if line.startswith("internalField"):
                in_internal = True
                continue

            if line.startswith("boundaryField"):
                in_internal = False
                continue

            if in_internal:
                # 非均匀列表
                if line.startswith("nonuniform List<scalar>"):
                    continue
                if line.strip().isdigit():
                    count = int(line.strip())
                    continue
                # 数值
                try:
                    val = float(line.strip("()"))
                    if val not in [0.0, 1.0]:  # 过滤过常见的边界值
                        values.append(val)
                except ValueError:
                    pass

            # 边界值
            if line.strip().startswith("value"):
                current_boundary = True

        if values:
            return FieldData(
                name=name,
                field_type=FieldType.SCALAR,
                min_value=min(values),
                max_value=max(values),
                average_value=sum(values) / len(values),
                time_steps=[],
            )

        # 默认返回
        return FieldData(
            name=name,
            field_type=FieldType.SCALAR,
            min_value=0.0,
            max_value=1.0,
            average_value=0.5,
            time_steps=[],
        )

    def _parse_vector_field(self, content: str, name: str) -> FieldData:
        """解析向量场"""
        magnitudes = []

        # 简化解析 - 提取向量分量
        for line in content.split("\n"):
            line = line.strip()
            # 匹配 (x y z) 格式
            match = re.search(r"\(([\d.e+-]+)\s+([\d.e+-]+)\s+([\d.e+-]+)\)", line)
            if match:
                x, y, z = float(match.group(1)), float(match.group(2)), float(match.group(3))
                magnitude = (x**2 + y**2 + z**2)**0.5
                magnitudes.append(magnitude)

        if magnitudes:
            return FieldData(
                name=name,
                field_type=FieldType.VECTOR,
                min_value=min(magnitudes),
                max_value=max(magnitudes),
                average_value=sum(magnitudes) / len(magnitudes),
                time_steps=[],
            )

        return FieldData(
            name=name,
            field_type=FieldType.VECTOR,
            min_value=0.0,
            max_value=1.0,
            average_value=0.0,
            time_steps=[],
        )


class VisualizationDataGenerator:
    """
    可视化数据生成器

    为前端生成可用于绘图的数据。
    """

    def __init__(self):
        self.residual_parser = ResidualParser()
        self.field_extractor = FieldDataExtractor()

    def generate_residual_plot(
        self,
        case_path: Path,
        solver_name: str = "simpleFoam",
    ) -> Optional[PlotData]:
        """
        生成残差曲线图数据

        Args:
            case_path: 案例路径
            solver_name: 求解器名称

        Returns:
            PlotData 对象
        """
        log_path = self._find_solver_log(case_path, solver_name)
        if not log_path:
            return None

        residual_data = self.residual_parser.parse_log_file(log_path)

        if not residual_data.iterations:
            return None

        # 生成多系列数据（多个变量）
        y_data = []
        labels = []

        for var_name, values in residual_data.values.items():
            if values and len(values) == len(residual_data.iterations):
                y_data.append(values)
                labels.append(var_name)

        return PlotData(
            plot_type=PlotType.LINE,
            x_data=residual_data.iterations,
            y_data=y_data,
            x_label="Iteration",
            y_label="Residual",
            title=f"Residuals - {solver_name}",
            metadata={
                "labels": labels,
                "converged": residual_data.converged,
                "final_values": residual_data.final_values,
            },
        )

    def generate_convergence_history(
        self,
        case_path: Path,
    ) -> Dict[str, Any]:
        """
        生成收敛历史数据

        Args:
            case_path: 案例路径

        Returns:
            收敛历史字典
        """
        # 查找所有求解器日志
        logs = list(case_path.glob("log.*"))
        convergence_data = {}

        for log_path in logs:
            solver_name = log_path.stem.replace("log.", "")
            residual_data = self.residual_parser.parse_log_file(log_path)

            if residual_data.iterations:
                convergence_data[solver_name] = {
                    "iterations": residual_data.iterations,
                    "final_residuals": residual_data.final_values,
                    "converged": residual_data.converged,
                }

        return convergence_data

    def generate_boundary_profile(
        self,
        case_path: Path,
        field_name: str,
        boundary_name: str,
        time: float = None,
    ) -> Optional[PlotData]:
        """
        生成边界分布图数据

        Args:
            case_path: 案例路径
            field_name: 场名称
            boundary_name: 边界名称
            time: 时间步

        Returns:
            PlotData 对象
        """
        field_data = self.field_extractor.extract_scalar_field(
            case_path, field_name, time
        )

        if not field_data:
            return None

        # 边界数据
        boundary_data = field_data.boundary_data.get(boundary_name, {})
        x_data = list(range(len(boundary_data)))
        y_data = list(boundary_data.values())

        return PlotData(
            plot_type=PlotType.LINE,
            x_data=x_data,
            y_data=y_data,
            x_label="Position",
            y_label=field_name,
            title=f"{field_name} profile at {boundary_name}",
        )

    def generate_time_series(
        self,
        case_path: Path,
        field_name: str,
        probe_point: Optional[Tuple[float, float, float]] = None,
    ) -> Optional[PlotData]:
        """
        生成时间序列数据

        Args:
            case_path: 案例路径
            field_name: 场名称
            probe_point: 探针位置

        Returns:
            PlotData 对象
        """
        time_dirs = self.field_extractor._get_time_dirs(case_path)

        if not time_dirs:
            return None

        values = []

        for time_dir in time_dirs:
            field_data = self.field_extractor.extract_scalar_field(
                case_path, field_name, time_dir
            )

            if field_data:
                values.append(field_data.average_value)

        return PlotData(
            plot_type=PlotType.LINE,
            x_data=time_dirs,
            y_data=values,
            x_label="Time (s)",
            y_label=field_name,
            title=f"{field_name} vs Time",
        )

    def _find_solver_log(self, case_path: Path, solver_name: str) -> Optional[Path]:
        """查找求解器日志文件"""
        # 常见日志文件名
        log_names = [
            f"log.{solver_name}",
            f"log.{solver_name}.txt",
            f"{solver_name}.log",
        ]

        for log_name in log_names:
            log_path = case_path / log_name
            if log_path.exists():
                return log_path

        return None


# 全局实例
_visualization_generator: Optional[VisualizationDataGenerator] = None


def get_visualization_generator() -> VisualizationDataGenerator:
    """获取全局可视化数据生成器"""
    global _visualization_generator
    if _visualization_generator is None:
        _visualization_generator = VisualizationDataGenerator()
    return _visualization_generator
