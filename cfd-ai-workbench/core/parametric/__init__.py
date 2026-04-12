"""
参数化研究与优化模块

提供参数扫描、设计空间探索、敏感性分析和优化算法集成。
"""

from .study import (
    SamplingMethod,
    ParameterType,
    Parameter,
    ParameterSet,
    StudyResult,
    Objective,
    Constraint,
    ParameterSampler,
    FullFactorialSampler,
    LatinHypercubeSampler,
    RandomSampler,
    ParametricStudy,
    StudyRunner,
    create_parameter,
)
from .optimizer import (
    Optimizer,
    GeneticAlgorithmOptimizer,
    BayesianOptimizer,
    GridSearchOptimizer,
    OptimizationResult,
    get_optimizer,
)

__all__ = [
    # Study
    "SamplingMethod",
    "ParameterType",
    "Parameter",
    "ParameterSet",
    "StudyResult",
    "Objective",
    "Constraint",
    "ParameterSampler",
    "FullFactorialSampler",
    "LatinHypercubeSampler",
    "RandomSampler",
    "ParametricStudy",
    "StudyRunner",
    "create_parameter",
    # Optimizer
    "Optimizer",
    "GeneticAlgorithmOptimizer",
    "BayesianOptimizer",
    "GridSearchOptimizer",
    "OptimizationResult",
    "get_optimizer",
]
