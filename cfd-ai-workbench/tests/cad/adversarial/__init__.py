"""
CAD 对抗测试模块

提供挑战性测试用例生成和对抗式训练功能。
"""

from .test_cases import (
    ChallengeDifficulty,
    ChallengeCategory,
    CADChallenge,
    AdversarialCADGenerator,
    ChallengeSuite,
    get_adversarial_generator,
    create_challenge_suite,
    get_all_challenges,
)

from .training import (
    TrainingResult,
    TrainingMetrics,
    TrainingConfig,
    AdversarialTraining,
    run_adversarial_training,
    create_training_suite,
)

__all__ = [
    # Test cases
    "ChallengeDifficulty",
    "ChallengeCategory",
    "CADChallenge",
    "AdversarialCADGenerator",
    "ChallengeSuite",
    "get_adversarial_generator",
    "create_challenge_suite",
    "get_all_challenges",
    # Training
    "TrainingResult",
    "TrainingMetrics",
    "TrainingConfig",
    "AdversarialTraining",
    "run_adversarial_training",
    "create_training_suite",
]
