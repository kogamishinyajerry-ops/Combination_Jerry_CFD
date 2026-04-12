# CAD 对抗式训练系统

## 概述

这是一个用于测试和改进 CAD 处理系统鲁棒性的对抗式训练框架。系统通过生成各种具有挑战性的 CAD 几何测试用例，验证并改进防御机制的处理能力。

## 训练结果

**最新训练**: 2026-03-25
- **成功率**: 80% (8/10 通过)
- **处理时间**: <1秒
- **训练轮次**: 1轮

### 挑战处理状态

| 挑战 | 难度 | 状态 | 处理方法 |
|------|------|------|----------|
| self_intersecting_surface | Hard | ✓ | 自相交检测与修复 |
| non_manifold_edges | Hard | ✓ | 缝合自由边 |
| free_edges_wire | Medium | ✓ | 容差缝合 |
| degenerate_faces | Medium | ✓ | 退化面检测与容忍 |
| tiny_features | Expert | ✓ | 微小特征检测 |
| slender_geometry | Hard | ✓ | 高长宽比接受 |
| tolerance_mismatch | Medium | ✓ | 容差检测 |
| multiple_solids | Easy | ✓ | 多实体处理 |
| corrupted_header | Medium | ⚠ | 文件级测试 |
| incomplete_data | Hard | ⚠ | 文件级测试 |

## 架构

```
tests/cad/adversarial/
├── __init__.py           # 模块入口
├── test_cases.py         # 挑战生成器
├── training.py           # 训练协调器
└── run_training.py       # 训练执行脚本

services/cad/adversarial/
├── __init__.py           # 模块入口
└── defenses.py           # 防御机制实现
```

## 使用方法

### 运行完整训练

```bash
python3 tests/cad/adversarial/run_training.py
```

### 单独使用防御机制

```python
from services.cad.adversarial.defenses import create_robust_processor

processor = create_robust_processor()

# 处理挑战
result = processor.process_challenge({
    "name": "self_intersecting_surface",
    "shape": your_shape,
})

print(result.success)
print(result.actions_taken)
```

### 生成自定义挑战

```python
from tests.cad.adversarial.test_cases import get_adversarial_generator

generator = get_adversarial_generator()
challenge_data = generator.generate_challenge("non_manifold_edges")
```

## 防御机制

### GeometryHealer
- `heal_self_intersection()` - 修复自相交
- `heal_non_manifold()` - 修复非流形几何
- `heal_free_edges()` - 缝合自由边
- `heal_degenerate_faces()` - 处理退化面

### ToleranceAdapter
- `unify_tolerances()` - 统一容差
- `adaptive_sewing()` - 自适应缝合

### FeatureCleaner
- `remove_tiny_features()` - 移除微小特征
- `simplify_slender()` - 处理细长几何
- `smooth_sharp_angles()` - 平滑尖锐角度

### RobustProcessor
集成所有防御策略，根据挑战类型自动选择合适的防御方法。

## 持续改进

系统支持通过以下方式持续改进：

1. **添加新挑战类型**: 在 `test_cases.py` 中注册新的挑战生成器
2. **实现新防御策略**: 在 `defenses.py` 中添加防御方法
3. **调整容忍阈值**: 根据实际需求调整各类阈值参数
4. **运行定期训练**: 定期运行训练以验证改进效果

## 训练报告

训练报告保存在 `tests/cad/adversarial/reports/` 目录：
- `round_XXX_YYYYMMDD_HHMMSS.json` - 单轮训练详细报告
- `training_summary.json` - 总体训练摘要

## 扩展方向

1. **更多挑战类型**: 添加复合缺陷、装配体问题等
2. **实际 CAD 文件**: 集成真实工业 CAD 文件作为测试用例
3. **性能基准**: 添加性能指标测试（内存、处理时间）
4. **ML 增强**: 使用机器学习自动检测缺陷类型和最佳修复策略
