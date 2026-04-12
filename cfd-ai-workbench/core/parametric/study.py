"""
参数化研究模块

支持多参数扫描、设计空间探索和参数敏感性分析。
"""

from __future__ import annotations

import json
import logging
import itertools
import asyncio
from pathlib import Path
from typing import (
    Any, Dict, List, Optional, Tuple, Callable, Union, TypeVar
)
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class SamplingMethod(Enum):
    """采样方法"""
    FULL_FACTORIAL = "full_factorial"  # 全因子设计
    LATIN_HYPERCUBE = "latin_hypercube"  # 拉丁超立方采样
    RANDOM = "random"  # 随机采样
    SOBOL = "sobol"  # Sobol 序列
    CENTRAL_COMPOSITE = "central_composite"  # 中心复合设计
    BOX_BEHNKEN = "box_behnken"  # Box-Behnken 设计


class ParameterType(Enum):
    """参数类型"""
    CONTINUOUS = "continuous"  # 连续参数
    DISCRETE = "discrete"  # 离散参数
    CATEGORICAL = "categorical"  # 分类参数
    FIXED = "fixed"  # 固定参数


@dataclass
class Parameter:
    """参数定义"""
    name: str
    param_type: ParameterType
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    default_value: Optional[float] = None
    values: Optional[List[Any]] = None  # 离散/分类参数的候选值
    description: str = ""
    units: str = ""

    def validate(self, value: Any) -> bool:
        """验证参数值"""
        if self.param_type == ParameterType.CONTINUOUS:
            if self.min_value is not None and value < self.min_value:
                return False
            if self.max_value is not None and value > self.max_value:
                return False
        elif self.param_type == ParameterType.DISCRETE:
            if self.values and value not in self.values:
                return False
        elif self.param_type == ParameterType.CATEGORICAL:
            if self.values and value not in self.values:
                return False
        return True

    def get_range(self) -> Tuple[float, float]:
        """获取参数范围"""
        if self.param_type == ParameterType.CONTINUOUS:
            return (self.min_value or 0.0, self.max_value or 1.0)
        elif self.param_type == ParameterType.DISCRETE and self.values:
            return (float(min(self.values)), float(max(self.values)))
        return (0.0, 1.0)


@dataclass
class ParameterSet:
    """参数集（单个设计点）"""
    parameters: Dict[str, Any]
    index: int = 0
    parent_study: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "parameters": self.parameters,
            "parent_study": self.parent_study,
            "metadata": self.metadata,
        }


@dataclass
class StudyResult:
    """研究结果"""
    parameter_set: ParameterSet
    success: bool
    execution_time: float = 0.0
    outputs: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    artifacts: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "parameter_set": self.parameter_set.to_dict(),
            "success": self.success,
            "execution_time": self.execution_time,
            "outputs": self.outputs,
            "error": self.error,
            "artifacts": self.artifacts,
            "created_at": self.created_at.isoformat(),
        }


class ParameterSampler(ABC):
    """参数采样器基类"""

    @abstractmethod
    def generate(
        self,
        parameters: List[Parameter],
        n_samples: int,
    ) -> List[ParameterSet]:
        """生成参数样本"""
        pass


class FullFactorialSampler(ParameterSampler):
    """全因子采样"""

    def generate(
        self,
        parameters: List[Parameter],
        n_samples: int = None,
    ) -> List[ParameterSet]:
        """生成全因子设计的样本"""
        # 为每个参数生成值列表
        param_values = {}
        levels_per_param = {}

        for param in parameters:
            if param.param_type == ParameterType.CONTINUOUS:
                # 默认 5 个水平
                n_levels = n_samples if n_samples and n_samples > 1 else 5
                param_values[param.name] = [
                    param.min_value + i * (param.max_value - param.min_value) / (n_levels - 1)
                    for i in range(n_levels)
                ]
                levels_per_param[param.name] = n_levels
            elif param.param_type in (ParameterType.DISCRETE, ParameterType.CATEGORICAL):
                param_values[param.name] = param.values or []
                levels_per_param[param.name] = len(param_values[param.name])
            else:  # FIXED
                param_values[param.name] = [param.default_value]
                levels_per_param[param.name] = 1

        # 生成所有组合
        keys = list(param_values.keys())
        values = [param_values[k] for k in keys]
        combinations = list(itertools.product(*values))

        # 创建参数集
        parameter_sets = []
        for idx, combo in enumerate(combinations):
            params = dict(zip(keys, combo))
            parameter_sets.append(
                ParameterSet(
                    parameters=params,
                    index=idx,
                    metadata={"sampling_method": "full_factorial"},
                )
            )

        logger.info(f"Generated {len(parameter_sets)} full factorial samples")
        return parameter_sets


class LatinHypercubeSampler(ParameterSampler):
    """拉丁超立方采样"""

    def __init__(self, seed: int = None):
        import random
        self.random = random.Random(seed)

    def generate(
        self,
        parameters: List[Parameter],
        n_samples: int,
    ) -> List[ParameterSet]:
        """生成拉丁超立方样本"""
        # 过滤连续参数
        continuous_params = [
            p for p in parameters
            if p.param_type == ParameterType.CONTINUOUS
        ]

        if not continuous_params:
            return FullFactorialSampler().generate(parameters, n_samples)

        # 生成拉丁超立方样本
        n_dims = len(continuous_params)
        samples = []

        for i in range(n_samples):
            sample = {}
            for j, param in enumerate(continuous_params):
                # 每个维度划分 n_samples 个区间，随机选择一个
                permuted = self.random.sample(range(n_samples), n_samples)
                interval = permuted[i]
                # 在区间内随机采样
                offset = self.random.random()
                value = param.min_value + (interval + offset) * (param.max_value - param.min_value) / n_samples
                sample[param.name] = value

            # 处理离散/分类参数
            for param in parameters:
                if param.param_type in (ParameterType.DISCRETE, ParameterType.CATEGORICAL):
                    if param.values:
                        sample[param.name] = self.random.choice(param.values)
                elif param.param_type == ParameterType.FIXED:
                    sample[param.name] = param.default_value

            samples.append(sample)

        parameter_sets = [
            ParameterSet(
                parameters=params,
                index=idx,
                metadata={"sampling_method": "latin_hypercube"},
            )
            for idx, params in enumerate(samples)
        ]

        logger.info(f"Generated {len(parameter_sets)} Latin hypercube samples")
        return parameter_sets


class RandomSampler(ParameterSampler):
    """随机采样"""

    def __init__(self, seed: int = None):
        import random
        self.random = random.Random(seed)

    def generate(
        self,
        parameters: List[Parameter],
        n_samples: int,
    ) -> List[ParameterSet]:
        """生成随机样本"""
        parameter_sets = []

        for idx in range(n_samples):
            params = {}
            for param in parameters:
                if param.param_type == ParameterType.CONTINUOUS:
                    params[param.name] = self.random.uniform(
                        param.min_value or 0.0,
                        param.max_value or 1.0
                    )
                elif param.param_type in (ParameterType.DISCRETE, ParameterType.CATEGORICAL):
                    if param.values:
                        params[param.name] = self.random.choice(param.values)
                else:  # FIXED
                    params[param.name] = param.default_value

            parameter_sets.append(
                ParameterSet(
                    parameters=params,
                    index=idx,
                    metadata={"sampling_method": "random"},
                )
            )

        logger.info(f"Generated {len(parameter_sets)} random samples")
        return parameter_sets


@dataclass
class Objective:
    """优化目标"""
    name: str
    target: str  # 最大化/最小化 "minimize" or "maximize"
    weight: float = 1.0
    threshold: Optional[float] = None  # 目标阈值

    def __post_init__(self):
        if self.target not in ("minimize", "maximize"):
            raise ValueError(f"Invalid target: {self.target}")


@dataclass
class Constraint:
    """约束条件"""
    name: str
    expression: str  # 约束表达式
    lower_bound: Optional[float] = None
    upper_bound: Optional[float] = None

    def evaluate(self, params: Dict[str, Any]) -> bool:
        """评估约束是否满足"""
        # 简化实现 - 实际应用中可能需要更复杂的表达式解析
        if self.lower_bound is not None:
            for value in params.values():
                if isinstance(value, (int, float)) and value < self.lower_bound:
                    return False
        if self.upper_bound is not None:
            for value in params.values():
                if isinstance(value, (int, float)) and value > self.upper_bound:
                    return False
        return True


class ParametricStudy:
    """
    参数化研究

    支持参数扫描、设计空间探索和敏感性分析。
    """

    def __init__(
        self,
        name: str,
        parameters: List[Parameter],
        objectives: List[Objective] = None,
        constraints: List[Constraint] = None,
    ):
        self.name = name
        self.parameters = parameters
        self.objectives = objectives or []
        self.constraints = constraints or []
        self.results: List[StudyResult] = []
        self.created_at = datetime.utcnow()

    def generate_samples(
        self,
        method: SamplingMethod = SamplingMethod.FULL_FACTORIAL,
        n_samples: int = None,
        seed: int = None,
    ) -> List[ParameterSet]:
        """生成参数样本"""
        if method == SamplingMethod.FULL_FACTORIAL:
            sampler = FullFactorialSampler()
        elif method == SamplingMethod.LATIN_HYPERCUBE:
            sampler = LatinHypercubeSampler(seed=seed)
        elif method == SamplingMethod.RANDOM:
            sampler = RandomSampler(seed=seed)
        else:
            raise ValueError(f"Unsupported sampling method: {method}")

        # 过滤掉固定参数
        variable_params = [p for p in self.parameters if p.param_type != ParameterType.FIXED]

        return sampler.generate(variable_params, n_samples)

    def add_result(self, result: StudyResult) -> None:
        """添加研究结果"""
        self.results.append(result)

    def get_best_result(self, objective: Objective) -> Optional[StudyResult]:
        """获取最佳结果"""
        successful_results = [r for r in self.results if r.success]

        if not successful_results:
            return None

        if objective.target == "minimize":
            return min(successful_results, key=lambda r: r.outputs.get(objective.name, float("inf")))
        else:
            return max(successful_results, key=lambda r: r.outputs.get(objective.name, float("-inf")))

    def get_pareto_front(self) -> List[StudyResult]:
        """获取帕累托前沿（多目标优化）"""
        if not self.objectives:
            return []

        successful = [r for r in self.results if r.success]
        if not successful:
            return []

        pareto = []
        for result in successful:
            is_dominated = False

            for other in successful:
                if result == other:
                    continue

                # 检查是否被 other 支配
                worse_or_equal = 0
                strictly_worse = 0

                for obj in self.objectives:
                    result_value = result.outputs.get(obj.name, 0)
                    other_value = other.outputs.get(obj.name, 0)

                    if obj.target == "minimize":
                        if result_value > other_value:
                            worse_or_equal += 1
                            strictly_worse += 1
                        elif result_value == other_value:
                            worse_or_equal += 1
                    else:  # maximize
                        if result_value < other_value:
                            worse_or_equal += 1
                            strictly_worse += 1
                        elif result_value == other_value:
                            worse_or_equal += 1

                if worse_or_equal == len(self.objectives) and strictly_worse > 0:
                    is_dominated = True
                    break

            if not is_dominated:
                pareto.append(result)

        return pareto

    def analyze_sensitivity(
        self,
        parameter_name: str,
        output_name: str,
    ) -> Dict[str, float]:
        """
        分析参数敏感性

        Args:
            parameter_name: 参数名称
            output_name: 输出名称

        Returns:
            敏感性指标字典
        """
        # 提取参数值和输出值
        param_values = []
        output_values = []

        for result in self.results:
            if result.success and parameter_name in result.parameter_set.parameters:
                param_values.append(result.parameter_set.parameters[parameter_name])
                output_values.append(result.outputs.get(output_name, 0))

        if len(param_values) < 2:
            return {"sensitivity": 0.0, "correlation": 0.0}

        # 计算相关性
        import statistics
        try:
            n = len(param_values)
            mean_x = statistics.mean(param_values)
            mean_y = statistics.mean(output_values)

            numerator = sum((x - mean_x) * (y - mean_y) for x, y in zip(param_values, output_values))
            denominator_x = sum((x - mean_x) ** 2 for x in param_values)
            denominator_y = sum((y - mean_y) ** 2 for y in output_values)

            if denominator_x == 0 or denominator_y == 0:
                correlation = 0.0
            else:
                correlation = numerator / (denominator_x * denominator_y) ** 0.5

            # 敏感性 = 相关系数的绝对值
            sensitivity = abs(correlation)

            return {
                "sensitivity": sensitivity,
                "correlation": correlation,
                "n_samples": n,
            }

        except (statistics.StatisticsError, ValueError):
            return {"sensitivity": 0.0, "correlation": 0.0}

    def export_results(self, path: Path) -> None:
        """导出研究结果"""
        data = {
            "study_name": self.name,
            "parameters": [
                {
                    "name": p.name,
                    "type": p.param_type.value,
                    "min": p.min_value,
                    "max": p.max_value,
                    "description": p.description,
                }
                for p in self.parameters
            ],
            "objectives": [
                {"name": o.name, "target": o.target, "weight": o.weight}
                for o in self.objectives
            ],
            "results": [r.to_dict() for r in self.results],
            "created_at": self.created_at.isoformat(),
        }

        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2))

    def get_summary(self) -> Dict[str, Any]:
        """获取研究摘要"""
        successful = [r for r in self.results if r.success]
        failed = [r for r in self.results if not r.success]

        total_time = sum(r.execution_time for r in self.results)

        return {
            "name": self.name,
            "total_runs": len(self.results),
            "successful": len(successful),
            "failed": len(failed),
            "success_rate": len(successful) / len(self.results) if self.results else 0,
            "total_execution_time": total_time,
            "avg_execution_time": total_time / len(self.results) if self.results else 0,
            "objectives": [o.name for o in self.objectives],
            "created_at": self.created_at.isoformat(),
        }


class StudyRunner:
    """
    研究运行器

    执行参数化研究的所有样本。
    """

    def __init__(self, max_concurrent: int = 4):
        self.max_concurrent = max_concurrent

    async def run_study(
        self,
        study: ParametricStudy,
        executor: Callable[[ParameterSet], StudyResult],
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> ParametricStudy:
        """
        运行参数化研究

        Args:
            study: 参数化研究
            executor: 执行单个样本的函数
            progress_callback: 进度回调 (current, total)

        Returns:
            更新后的研究
        """
        samples = study.generate_samples()
        total = len(samples)

        logger.info(f"Starting parametric study '{study.name}' with {total} samples")

        # 分批执行
        semaphore = asyncio.Semaphore(self.max_concurrent)

        async def run_sample(sample: ParameterSet) -> StudyResult:
            async with semaphore:
                try:
                    # 如果 executor 是协程函数
                    if asyncio.iscoroutinefunction(executor):
                        result = await executor(sample)
                    else:
                        result = executor(sample)

                    if progress_callback:
                        progress_callback(len(study.results) + 1, total)

                    return result

                except Exception as e:
                    logger.error(f"Error executing sample {sample.index}: {e}")
                    return StudyResult(
                        parameter_set=sample,
                        success=False,
                        error=str(e),
                    )

        # 并发执行所有样本
        tasks = [run_sample(sample) for sample in samples]
        results = await asyncio.gather(*tasks)

        # 添加到研究
        for result in results:
            study.add_result(result)

        logger.info(f"Study '{study.name}' completed: {len([r for r in results if r.success])}/{total} successful")

        return study


def create_parameter(
    name: str,
    param_type: Union[ParameterType, str],
    min_value: float = None,
    max_value: float = None,
    values: List[Any] = None,
    default: Any = None,
    description: str = "",
) -> Parameter:
    """便捷函数：创建参数"""
    if isinstance(param_type, str):
        param_type = ParameterType(param_type)

    return Parameter(
        name=name,
        param_type=param_type,
        min_value=min_value,
        max_value=max_value,
        values=values,
        default_value=default,
        description=description,
    )
