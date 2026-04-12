"""
CAD 对抗式训练系统

实现自动化的训练循环，持续改进 CAD 处理能力。
"""

import logging
import json
import time
import threading
from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
from pathlib import Path

from services.cad.adversarial.defenses import RobustProcessor, DefenseResult
from tests.cad.adversarial.test_cases import (
    AdversarialCADGenerator,
    ChallengeSuite,
    ChallengeDifficulty,
    CADChallenge,
)

logger = logging.getLogger(__name__)


@dataclass
class TrainingResult:
    """训练结果"""
    round: int
    challenge_name: str
    processor_name: str
    success: bool
    processing_time: float
    quality_score: float
    errors: List[str]
    improvements_needed: List[str]
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "round": self.round,
            "challenge": self.challenge_name,
            "processor": self.processor_name,
            "success": self.success,
            "processing_time": self.processing_time,
            "quality_score": self.quality_score,
            "errors": self.errors,
            "improvements": self.improvements_needed,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class TrainingMetrics:
    """训练指标"""
    total_rounds: int = 0
    total_challenges: int = 0
    challenges_passed: int = 0
    challenges_failed: int = 0
    success_rate: float = 0.0
    average_processing_time: float = 0.0
    by_difficulty: Dict[str, Dict[str, float]] = field(default_factory=dict)
    by_category: Dict[str, Dict[str, float]] = field(default_factory=dict)
    
    def update(self, result: TrainingResult):
        """更新指标"""
        self.total_challenges += 1
        
        if result.success:
            self.challenges_passed += 1
        else:
            self.challenges_failed += 1
        
        self.success_rate = self.challenges_passed / self.total_challenges
        
        # 按难度统计
        # 这里简化处理
        if "expert" in result.challenge_name.lower():
            diff = "expert"
        elif "hard" in result.challenge_name.lower():
            diff = "hard"
        elif "medium" in result.challenge_name.lower():
            diff = "medium"
        else:
            diff = "easy"
        
        if diff not in self.by_difficulty:
            self.by_difficulty[diff] = {"total": 0, "passed": 0}
        
        self.by_difficulty[diff]["total"] += 1
        if result.success:
            self.by_difficulty[diff]["passed"] += 1
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_rounds": self.total_rounds,
            "total_challenges": self.total_challenges,
            "challenges_passed": self.challenges_passed,
            "challenges_failed": self.challenges_failed,
            "success_rate": self.success_rate,
            "average_processing_time": self.average_processing_time,
            "by_difficulty": self.by_difficulty,
            "by_category": self.by_category,
        }


class TrainingConfig:
    """训练配置"""
    max_rounds: int = 100
    challenges_per_round: int = 10
    target_success_rate: float = 0.95
    save_results: bool = True
    results_dir: str = "tests/cad/adversarial/results"
    
    # 自动改进配置
    auto_improve: bool = True
    improvement_threshold: float = 0.1  # 成功率提升超过此值时停止改进


class AdversarialTraining:
    """
    对抗式训练主控
    
    协调挑战生成器和处理器，执行训练循环。
    """
    
    def __init__(
        self,
        config: Optional[TrainingConfig] = None,
        generator: Optional[AdversarialCADGenerator] = None,
        processors: Optional[Dict[str, Callable]] = None,
    ):
        self.config = config or TrainingConfig()
        self.generator = generator or AdversarialCADGenerator()
        self.processors = processors or {}
        self.metrics = TrainingMetrics()
        self.results: List[TrainingResult] = []
        
        # 注册默认处理器
        self._register_default_processors()
        
        # 创建结果目录
        Path(self.config.results_dir).mkdir(parents=True, exist_ok=True)
    
    def _register_default_processors(self):
        """注册默认处理器"""
        robust_processor = RobustProcessor()
        self.processors["robust"] = robust_processor.process_challenge
    
    def run_round(self, round_num: int) -> List[TrainingResult]:
        """执行一轮训练"""
        logger.info(f"=== Training Round {round_num} ===")
        round_results = []
        
        # 随机选择挑战
        challenges = self._select_challenges()
        
        for challenge in challenges:
            # 选择处理器
            processor_name, processor = self._select_processor(challenge)
            
            # 执行挑战
            result = self._run_challenge(
                challenge,
                processor,
                processor_name,
                round_num,
            )
            
            round_results.append(result)
            self.metrics.update(result)
            self.results.append(result)
        
        # 保存本轮结果
        if self.config.save_results:
            self._save_round_results(round_num, round_results)
        
        return round_results
    
    def run_training(
        self,
        max_rounds: Optional[int] = None,
        callback: Optional[Callable] = None,
    ) -> TrainingMetrics:
        """运行完整训练"""
        max_rounds = max_rounds or self.config.max_rounds
        
        logger.info(f"Starting adversarial training: {max_rounds} rounds")
        
        for round_num in range(1, max_rounds + 1):
            self.metrics.total_rounds = round_num
            
            # 执行一轮
            round_results = self.run_round(round_num)
            
            # 检查是否达到目标
            if self.metrics.success_rate >= self.config.target_success_rate:
                logger.info(
                    f"Target success rate {self.config.target_success_rate} reached! "
                    f"Stopping at round {round_num}"
                )
                break
            
            # 自动改进
            if self.config.auto_improve and self._should_improve(round_results):
                improvements = self._generate_improvements(round_results)
                self._apply_improvements(improvements)
            
            # 回调
            if callback:
                callback(round_num, self.metrics, round_results)
        
        # 生成最终报告
        self._generate_final_report()
        
        return self.metrics
    
    def _select_challenges(self) -> List[CADChallenge]:
        """选择本轮挑战"""
        all_challenges = self.generator.challenges
        
        # 优先选择失败的挑战
        failed_challenges = [
            c for c in all_challenges
            if any(
                r.challenge_name == c.name and not r.success
                for r in self.results[-10:]  # 最近10次结果
            )
        ]
        
        # 随机添加新挑战
        import random
        remaining_slots = self.config.challenges_per_round - len(failed_challenges)
        new_challenges = [
            c for c in all_challenges
            if c not in failed_challenges
        ]
        random.shuffle(new_challenges)
        
        selected = failed_challenges + new_challenges[:remaining_slots]
        
        return selected[:self.config.challenges_per_round]
    
    def _select_processor(
        self,
        challenge: CADChallenge,
    ) -> tuple:
        """选择处理器"""
        # 简化：总是使用robust处理器
        # 实际可以根据挑战类型选择
        return "robust", self.processors["robust"]
    
    def _run_challenge(
        self,
        challenge: CADChallenge,
        processor: Callable,
        processor_name: str,
        round_num: int,
    ) -> TrainingResult:
        """运行单个挑战"""
        result = TrainingResult(
            round=round_num,
            challenge_name=challenge.name,
            processor_name=processor_name,
            success=False,
            processing_time=0.0,
            quality_score=0.0,
            errors=[],
            improvements_needed=[],
        )
        
        try:
            # 生成挑战用例
            test_case = challenge.generate()
            
            if test_case.get("error"):
                result.errors.append(f"Generation error: {test_case['error']}")
                return result
            
            # 处理挑战
            start_time = time.time()
            defense_result = processor(test_case)
            result.processing_time = time.time() - start_time
            
            # 记录结果
            result.success = defense_result.success
            result.quality_score = 1.0 if defense_result.success else 0.0
            result.errors = defense_result.remaining_issues
            result.improvements_needed = (
                defense_result.remaining_issues
                if not defense_result.success
                else []
            )
            
            # 记录动作
            if hasattr(defense_result, 'actions_taken'):
                logger.info(
                    f"Challenge '{challenge.name}': "
                    f"{'✓' if result.success else '✗'} "
                    f"({result.processing_time:.2f}s) "
                    f"Actions: {', '.join(defense_result.actions_taken)}"
                )
        
        except Exception as e:
            result.errors.append(f"Processing error: {str(e)}")
            logger.error(f"Challenge '{challenge.name}' failed: {e}")
        
        return result
    
    def _should_improve(self, results: List[TrainingResult]) -> bool:
        """判断是否需要改进"""
        if not results:
            return False
        
        # 计算成功率
        success_rate = sum(r.success for r in results) / len(results)
        
        # 如果成功率低于阈值，需要改进
        return success_rate < self.config.target_success_rate
    
    def _generate_improvements(
        self,
        results: List[TrainingResult],
    ) -> List[str]:
        """生成改进建议"""
        improvements = []
        
        # 分析失败案例
        failed = [r for r in results if not r.success]
        
        for result in failed:
            for issue in result.improvements_needed:
                if issue not in improvements:
                    improvements.append(issue)
        
        # 生成通用建议
        if len(failed) > len(results) * 0.5:
            improvements.append("consider_algorithm_redesign")
        
        return improvements
    
    def _apply_improvements(self, improvements: List[str]):
        """应用改进"""
        logger.info(f"Applying {len(improvements)} improvements...")
        
        for improvement in improvements:
            logger.info(f"  - {improvement}")
            # 这里可以调用改进函数
            # 例如：调整参数、更换算法等
    
    def _save_round_results(
        self,
        round_num: int,
        results: List[TrainingResult],
    ):
        """保存本轮结果"""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        file_path = Path(self.config.results_dir) / f"round_{round_num}_{timestamp}.json"
        
        data = {
            "round": round_num,
            "timestamp": timestamp,
            "results": [r.to_dict() for r in results],
            "metrics": self.metrics.to_dict(),
        }
        
        with open(file_path, "w") as f:
            json.dump(data, f, indent=2)
        
        logger.info(f"Saved round results to {file_path}")
    
    def _generate_final_report(self):
        """生成最终报告"""
        file_path = Path(self.config.results_dir) / "final_report.json"
        
        report = {
            "training_summary": self.metrics.to_dict(),
            "detailed_results": [r.to_dict() for r in self.results],
            "suggestions": self._generate_improvements(self.results),
            "generated_at": datetime.utcnow().isoformat(),
        }
        
        with open(file_path, "w") as f:
            json.dump(report, f, indent=2)
        
        # 同时生成可读报告
        self._generate_readable_report()
        
        logger.info(f"Final report saved to {file_path}")
    
    def _generate_readable_report(self):
        """生成可读报告"""
        file_path = Path(self.config.results_dir) / "report.txt"
        
        lines = [
            "=" * 60,
            "CAD 对抗式训练报告",
            "=" * 60,
            "",
            f"训练轮次: {self.metrics.total_rounds}",
            f"总挑战数: {self.metrics.total_challenges}",
            f"通过: {self.metrics.challenges_passed}",
            f"失败: {self.metrics.challenges_failed}",
            f"成功率: {self.metrics.success_rate:.1%}",
            "",
            "-" * 40,
            "按难度分类:",
            "-" * 40,
        ]
        
        for diff, stats in self.metrics.by_difficulty.items():
            total = stats["total"]
            passed = stats["passed"]
            rate = passed / total if total > 0 else 0
            lines.append(f"  {diff}: {passed}/{total} ({rate:.1%})")
        
        lines.extend([
            "",
            "-" * 40,
            "改进建议:",
            "-" * 40,
        ])
        
        suggestions = self._generate_improvements(self.results)
        for i, suggestion in enumerate(suggestions, 1):
            lines.append(f"  {i}. {suggestion}")
        
        with open(file_path, "w") as f:
            f.write("\n".join(lines))
        
        logger.info(f"Readable report saved to {file_path}")


class ContinuousTrainer(AdversarialTraining):
    """
    持续训练器
    
    支持后台持续运行的训练系统。
    """
    
    def __init__(
        self,
        config: Optional[TrainingConfig] = None,
        check_interval: int = 300,  # 秒
    ):
        super().__init__(config)
        self.check_interval = check_interval
        self._running = False
        self._thread: Optional[threading.Thread] = None
    
    def start_background(self):
        """启动后台训练"""
        if self._running:
            logger.warning("Training already running")
            return
        
        self._running = True
        
        def training_loop():
            while self._running:
                try:
                    self.run_round(0)  # round number will be tracked internally
                    
                    # 等待下次检查
                    time.sleep(self.check_interval)
                
                except Exception as e:
                    logger.error(f"Training loop error: {e}")
                    time.sleep(60)  # 出错后等待1分钟
        
        self._thread = threading.Thread(target=training_loop, daemon=True)
        self._thread.start()
        
        logger.info("Background training started")
    
    def stop_background(self):
        """停止后台训练"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=10)
        logger.info("Background training stopped")


# 便捷函数
def run_adversarial_training(
    rounds: int = 10,
    save_results: bool = True,
) -> TrainingMetrics:
    """运行对抗式训练"""
    config = TrainingConfig(max_rounds=rounds, save_results=save_results)
    trainer = AdversarialTraining(config)
    return trainer.run_training()


def create_training_suite(
    custom_challenges: Optional[List[CADChallenge]] = None,
) -> AdversarialTraining:
    """创建自定义训练套件"""
    generator = AdversarialCADGenerator()
    
    if custom_challenges:
        generator.challenges.extend(custom_challenges)
    
    return AdversarialTraining(generator=generator)
