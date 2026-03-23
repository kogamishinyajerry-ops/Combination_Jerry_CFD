# Action Selection 逻辑说明

## 映射关系

### Step 2 Issue Type → Step 3 Healing Action

| Step 2 Issue Type | Step 3 Healing Action | 说明 |
|-------------------|---------------------|------|
| `duplicate_shape` | `REMOVE_DUPLICATES` | 检测到重复实体 |
| `overlapping_solid` | `REMOVE_DUPLICATES` | 重叠实体 |
| `loose_faces` | `SEW_FACES` | 松散面 |
| `non_manifold` | `SEW_FACES` | 非流形几何 |
| `gap_edges` | `SEW_FACES` | 缝隙边 |
| `tolerance_mismatch` | `TOLERANCE_REPAIR` | 容差不匹配 |
| `invalid_tolerance` | `TOLERANCE_REPAIR` | 无效容差 |
| `sliver_faces` | `SMALL_FEATURE_CLEANUP` | 狭窄面 |
| `short_edges` | `SMALL_FEATURE_CLEANUP` | 短边 |
| `small_features` | `SMALL_FEATURE_CLEANUP` | 小特征 |
| `orientation_issue` | `HEAL_SHAPES` | 方向问题 |
| `non_closed` | `HEAL_SHAPES` | 非封闭 |
| `degenerated` | `HEAL_SHAPES` | 退化 |
| `self_intersection` | `HEAL_SHAPES` | 自相交 |
| `invalid_shape` | `HEAL_SHAPES` | 无效形状 |

### 执行顺序

Healing actions 按以下顺序执行：

1. **HEAL_SHAPES** - 首先修复结构性问题
2. **SEW_FACES** - 缝合面形成壳体/实体
3. **REMOVE_DUPLICATES** - 移除重复实体
4. **TOLERANCE_REPAIR** - 修复容差问题
5. **SMALL_FEATURE_CLEANUP** - 清理小特征
6. **RESIDUAL_RECHECK** - 最终质量检查（始终执行）

### 默认计划（无 Quality Report）

```python
[
    HealingActionType.HEAL_SHAPES,
    HealingActionType.SEW_FACES,
    HealingActionType.TOLERANCE_REPAIR,
    HealingActionType.RESIDUAL_RECHECK,
]
```

### 自定义计划

用户可通过 API 指定自定义 action_plan：

```python
POST /api/v1/healing/cases/{id}/run
{
    "action_plan": ["remove_duplicates", "sew_faces", "residual_recheck"],
    "config": {}
}
```

## Readiness 判断

### Ready for Domain Building 的条件

1. 所有 critical actions 执行成功
2. RESIDUAL_RECHECK 返回 `is_ready: true`
3. 无 blocking_failures

### Blocking Failures 列表

- "Geometry is not valid"
- "No solids found"
- "Insufficient faces for valid solid"
- 其他来自 residual recheck 的严重问题
