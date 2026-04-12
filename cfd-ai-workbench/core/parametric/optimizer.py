"""
优化算法模块

集成遗传算法、贝叶斯优化等优化算法。
"""

from __future__ import annotations

import logging
import random
import asyncio
from typing import (
    Any, Dict, List, Optional, Tuple, Callable, Union
)
from dataclasses import dataclass, field
from datetime import datetime
from abc import ABC, abstractmethod
from enum import Enum

logger = logging.getLogger(__name__)


class OptimizationStatus(Enum):
    """优化状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


@dataclass
class OptimizationConfig:
    """优化配置"""
    max_iterations: int = 100
    max_time_seconds: float = 3600
    tolerance: float = 1e-6
    population_size: int = 50
    mutation_rate: float = 0.1
    crossover_rate: float = 0.8
    elitism_count: int = 2
    seed: Optional[int] = None


@dataclass
class OptimizationResult:
    """优化结果"""
    success: bool
    best_parameters: Dict[str, Any]
    best_value: float
    iterations: int
    evaluation_count: int
    history: List[Dict[str, Any]] = field(default_factory=list)
    status: OptimizationStatus = OptimizationStatus.COMPLETED
    error: Optional[str] = None
    execution_time: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "best_parameters": self.best_parameters,
            "best_value": self.best_value,
            "iterations": self.iterations,
            "evaluation_count": self.evaluation_count,
            "status": self.status.value,
            "error": self.error,
            "execution_time": self.execution_time,
        }


class Individual:
    """遗传算法个体"""

    def __init__(
        self,
        genes: Dict[str, Any],
        fitness: Optional[float] = None,
    ):
        self.genes = genes
        self.fitness = fitness
        self.age = 0

    def __lt__(self, other) -> bool:
        """比较适应度（越小越好）"""
        if self.fitness is None:
            return False
        if other.fitness is None:
            return True
        return self.fitness < other.fitness

    def copy(self) -> "Individual":
        """复制个体"""
        return Individual(self.genes.copy(), self.fitness)


class Optimizer(ABC):
    """优化器基类"""

    def __init__(
        self,
        objective_func: Callable[[Dict[str, Any]], float],
        parameter_bounds: Dict[str, Tuple[float, float]],
        config: OptimizationConfig = None,
    ):
        """
        初始化优化器

        Args:
            objective_func: 目标函数，接受参数字典，返回适应度值
            parameter_bounds: 参数边界 {name: (min, max)}
            config: 优化配置
        """
        self.objective_func = objective_func
        self.parameter_bounds = parameter_bounds
        self.config = config or OptimizationConfig()
        self.history: List[Dict[str, Any]] = []
        self._eval_count = 0
        self._start_time: Optional[datetime] = None

        if self.config.seed:
            random.seed(self.config.seed)

    @abstractmethod
    async def optimize(
        self,
        progress_callback: Optional[Callable] = None,
    ) -> OptimizationResult:
        """执行优化"""
        pass

    def _check_stopping_criteria(self) -> bool:
        """检查停止条件"""
        if self._start_time:
            elapsed = (datetime.utcnow() - self._start_time).total_seconds()
            if elapsed > self.config.max_time_seconds:
                return True
        return len(self.history) >= self.config.max_iterations

    def _is_better(self, value1: float, value2: float) -> bool:
        """比较两个值，判断 value1 是否更好"""
        return value1 < value2

    def _record_evaluation(
        self,
        parameters: Dict[str, Any],
        value: float,
    ) -> None:
        """记录评估结果"""
        self._eval_count += 1
        self.history.append({
            "iteration": len(self.history),
            "parameters": parameters.copy(),
            "value": value,
            "evaluations": self._eval_count,
        })


class GeneticAlgorithmOptimizer(Optimizer):
    """
    遗传算法优化器

    使用选择、交叉、变异操作进行全局优化。
    """

    async def optimize(
        self,
        progress_callback: Optional[Callable] = None,
    ) -> OptimizationResult:
        """执行遗传算法优化"""
        self._start_time = datetime.utcnow()
        start_time = self._start_time

        # 初始化种群
        population = self._initialize_population()

        # 评估初始种群
        for individual in population:
            if individual.fitness is None:
                individual.fitness = await self._evaluate(individual.genes)
                self._record_evaluation(individual.genes, individual.fitness)

        best_individual = min(population, key=lambda ind: ind.fitness or float("inf"))

        # 进化迭代
        iteration = 0
        while iteration < self.config.max_iterations:
            # 检查停止条件
            elapsed = (datetime.utcnow() - start_time).total_seconds()
            if elapsed > self.config.max_time_seconds:
                break

            # 选择
            selected = self._selection(population)

            # 交叉
            offspring = self._crossover(selected)

            # 变异
            self._mutation(offspring)

            # 评估新个体
            for individual in offspring:
                if individual.fitness is None:
                    individual.fitness = await self._evaluate(individual.genes)
                    self._record_evaluation(individual.genes, individual.fitness)

            # 精英保留
            population.sort()
            population = population[:self.config.elitism_count] + offspring
            population = population[:self.config.population_size]

            # 更新最佳个体
            current_best = min(population, key=lambda ind: ind.fitness or float("inf"))
            if current_best.fitness < best_individual.fitness:
                best_individual = current_individual

            # 进度回调
            if progress_callback:
                await progress_callback(iteration, best_individual.fitness, best_individual.genes)

            iteration += 1

        execution_time = (datetime.utcnow() - start_time).total_seconds()

        return OptimizationResult(
            success=True,
            best_parameters=best_individual.genes,
            best_value=best_individual.fitness,
            iterations=iteration,
            evaluation_count=self._eval_count,
            history=self.history,
            execution_time=execution_time,
        )

    def _initialize_population(self) -> List[Individual]:
        """初始化种群"""
        population = []
        for _ in range(self.config.population_size):
            genes = {}
            for param, (min_val, max_val) in self.parameter_bounds.items():
                genes[param] = random.uniform(min_val, max_val)
            population.append(Individual(genes))
        return population

    async def _evaluate(self, genes: Dict[str, Any]) -> float:
        """评估个体"""
        try:
            # 如果目标函数是异步的
            if asyncio.iscoroutinefunction(self.objective_func):
                return await self.objective_func(genes)
            else:
                return self.objective_func(genes)
        except Exception as e:
            logger.error(f"Error evaluating genes {genes}: {e}")
            return float("inf")

    def _selection(self, population: List[Individual]) -> List[Individual]:
        """锦标赛选择"""
        selected = []
        tournament_size = max(3, len(population) // 10)

        for _ in range(len(population)):
            # 随机选择 tournament_size 个个体
            tournament = random.sample(population, min(tournament_size, len(population)))
            # 选择适应度最好的
            selected.append(min(tournament))

        return selected

    def _crossover(self, parents: List[Individual]) -> List[Individual]:
        """单点交叉"""
        offspring = []

        for i in range(0, len(parents) - 1, 2):
            parent1 = parents[i]
            parent2 = parents[i + 1]

            if random.random() < self.config.crossover_rate:
                # 随机交叉点
                child1_genes = {}
                child2_genes = {}

                for param in self.parameter_bounds.keys():
                    if random.random() < 0.5:
                        child1_genes[param] = parent1.genes[param]
                        child2_genes[param] = parent2.genes[param]
                    else:
                        child1_genes[param] = parent2.genes[param]
                        child2_genes[param] = parent1.genes[param]

                offspring.append(Individual(child1_genes))
                offspring.append(Individual(child2_genes))
            else:
                offspring.append(parent1.copy())
                offspring.append(parent2.copy())

        return offspring[:len(parents)]

    def _mutation(self, population: List[Individual]) -> None:
        """高斯变异"""
        for individual in population:
            for param, (min_val, max_val) in self.parameter_bounds.items():
                if random.random() < self.config.mutation_rate:
                    # 高斯变异
                    std = (max_val - min_val) * 0.1
                    mutation = random.gauss(0, std)
                    new_value = individual.genes[param] + mutation
                    individual.genes[param] = max(min_val, min(max_val, new_value))


class BayesianOptimizer(Optimizer):
    """
    贝叶斯优化器

    使用高斯过程代理模型进行高效全局优化。
    """

    def __init__(
        self,
        objective_func: Callable[[Dict[str, Any]], float],
        parameter_bounds: Dict[str, Tuple[float, float]],
        config: OptimizationConfig = None,
    ):
        super().__init__(objective_func, parameter_bounds, config)
        self._evaluated_points: List[Dict[str, Any]] = []
        self._evaluated_values: List[float] = []

    async def optimize(
        self,
        progress_callback: Optional[Callable] = None,
    ) -> OptimizationResult:
        """执行贝叶斯优化"""
        self._start_time = datetime.utcnow()
        start_time = self._start_time

        # 初始采样（随机或拉丁超立方）
        n_initial = min(10, self.config.max_iterations)
        for _ in range(n_initial):
            params = self._random_sample()
            value = await self._evaluate(params)
            self._evaluated_points.append(params)
            self._evaluated_values.append(value)
            self._record_evaluation(params, value)

        best_idx = int(self._evaluated_values.index(min(self._evaluated_values)))
        best_params = self._evaluated_points[best_idx]
        best_value = self._evaluated_values[best_idx]

        # 迭代优化
        iteration = n_initial
        while iteration < self.config.max_iterations:
            elapsed = (datetime.utcnow() - start_time).total_seconds()
            if elapsed > self.config.max_time_seconds:
                break

            # 获取下一个采样点（使用采集函数）
            next_params = self._acquisition_sample()

            # 评估
            value = await self._evaluate(next_params)
            self._evaluated_points.append(next_params)
            self._evaluated_values.append(value)
            self._record_evaluation(next_params, value)

            # 更新最佳
            if value < best_value:
                best_params = next_params
                best_value = value

            # 进度回调
            if progress_callback:
                await progress_callback(iteration, best_value, best_params)

            iteration += 1

        execution_time = (datetime.utcnow() - start_time).total_seconds()

        return OptimizationResult(
            success=True,
            best_parameters=best_params,
            best_value=best_value,
            iterations=iteration,
            evaluation_count=self._eval_count,
            history=self.history,
            execution_time=execution_time,
        )

    def _random_sample(self) -> Dict[str, Any]:
        """随机采样"""
        params = {}
        for param, (min_val, max_val) in self.parameter_bounds.items():
            params[param] = random.uniform(min_val, max_val)
        return params

    def _acquisition_sample(self) -> Dict[str, Any]:
        """
        采集函数采样（简化版）

        完整实现需要高斯过程库，这里使用期望改进（EI）的简化近似
        """
        if len(self._evaluated_values) < 2:
            return self._random_sample()

        # 找到当前最佳值
        best_value = min(self._evaluated_values)

        # 使用加权随机采样偏向低值区域
        weights = []
        for params, value in zip(self._evaluated_points, self._evaluated_values):
            # 距离当前最佳点的距离
            distance = sum(
                abs(params.get(p, 0) - bp.get(p, 0))
                for p, bp in zip(params.keys(), self._evaluated_points)
            )
            # 期望改进近似
            improvement = max(0, best_value - value)
            weights.append(improvement / (distance + 1))

        # 选择最近的低值点并在其附近采样
        best_idx = int(weights.index(max(weights)))
        reference = self._evaluated_points[best_idx]

        # 在参考点附近采样
        new_params = {}
        for param, (min_val, max_val) in self.parameter_bounds.items():
            ref_value = reference.get(param, (min_val + max_val) / 2)
            std = (max_val - min_val) * 0.2
            new_value = random.gauss(ref_value, std)
            new_params[param] = max(min_val, min(max_val, new_value))

        return new_params


class GridSearchOptimizer(Optimizer):
    """
    网格搜索优化器

    在参数空间上进行系统网格搜索。
    """

    def __init__(
        self,
        objective_func: Callable[[Dict[str, Any]], float],
        parameter_bounds: Dict[str, Tuple[float, float]],
        config: OptimizationConfig = None,
        grid_resolution: int = 10,
    ):
        super().__init__(objective_func, parameter_bounds, config)
        self.grid_resolution = grid_resolution

    async def optimize(
        self,
        progress_callback: Optional[Callable] = None,
    ) -> OptimizationResult:
        """执行网格搜索"""
        self._start_time = datetime.utcnow()
        start_time = self._start_time

        # 生成网格点
        grid_points = self._generate_grid()

        best_params = None
        best_value = float("inf")

        # 遍历网格点
        for idx, params in enumerate(grid_points):
            value = await self._evaluate(params)
            self._record_evaluation(params, value)

            if value < best_value:
                best_params = params
                best_value = value

            # 进度回调
            if progress_callback and idx % max(1, len(grid_points) // 100) == 0:
                await progress_callback(idx, best_value, best_params)

        execution_time = (datetime.utcnow() - start_time).total_seconds()

        return OptimizationResult(
            success=True,
            best_parameters=best_params or {},
            best_value=best_value,
            iterations=len(grid_points),
            evaluation_count=self._eval_count,
            history=self.history,
            execution_time=execution_time,
        )

    def _generate_grid(self) -> List[Dict[str, Any]]:
        """生成网格点"""
        import itertools

        param_values = {}
        for param, (min_val, max_val) in self.parameter_bounds.items():
            step = (max_val - min_val) / (self.grid_resolution - 1)
            param_values[param] = [
                min_val + i * step
                for i in range(self.grid_resolution)
            ]

        # 生成所有组合
        keys = list(param_values.keys())
        values = [param_values[k] for k in keys]
        combinations = itertools.product(*values)

        return [
            dict(zip(keys, combo))
            for combo in combinations
        ]


def get_optimizer(
    method: str = "genetic",
    objective_func: Callable[[Dict[str, Any]], float] = None,
    parameter_bounds: Dict[str, Tuple[float, float]] = None,
    config: OptimizationConfig = None,
) -> Optimizer:
    """
    获取优化器

    Args:
        method: 优化方法 (genetic, bayesian, grid)
        objective_func: 目标函数
        parameter_bounds: 参数边界
        config: 优化配置

    Returns:
        Optimizer 实例
    """
    if method == "genetic":
        return GeneticAlgorithmOptimizer(objective_func, parameter_bounds, config)
    elif method == "bayesian":
        return BayesianOptimizer(objective_func, parameter_bounds, config)
    elif method == "grid":
        return GridSearchOptimizer(objective_func, parameter_bounds, config)
    else:
        raise ValueError(f"Unknown optimization method: {method}")


def minimize(
    func: Callable[[Dict[str, Any]], float],
    bounds: Dict[str, Tuple[float, float]],
    method: str = "genetic",
    **kwargs,
) -> OptimizationResult:
    """
    最小化函数

    Args:
        func: 要最小化的函数
        bounds: 参数边界
        method: 优化方法
        **kwargs: 传递给优化器的额外参数

    Returns:
        OptimizationResult

    Example:
        result = minimize(
            lambda x: (x["a"] - 1)**2 + (x["b"] - 2)**2,
            {"a": (0, 5), "b": (0, 5)},
            method="genetic",
        )
        print(result.best_parameters)  # {'a': ~1.0, 'b': ~2.0}
        print(result.best_value)     # ~0.0
    """
    config = OptimizationConfig(**kwargs)
    optimizer = get_optimizer(method, func, bounds, config)

    # 运行同步优化
    import asyncio
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    return loop.run_until_complete(optimizer.optimize())
