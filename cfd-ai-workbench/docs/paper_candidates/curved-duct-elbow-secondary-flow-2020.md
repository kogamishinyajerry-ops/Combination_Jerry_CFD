# Curved Duct / 90-Degree Elbow Secondary Flow RANS Validation (Dean Vortex Study)

> **paper_id**: `curved-duct-elbow-secondary-flow-2020`
> **tier**: Tier 1
> **priority**: 3（进阶首选）
> **project_role**: benchmark case
> **data_status**: ⚠️ 部分完整 — curvature ratio Rc/Dh 已知，物理尺度和 2020+ DOI 待查

---

## 基本信息

| 字段 | 内容 |
|------|------|
| **Title** | Curved Duct / 90-Degree Elbow Secondary Flow RANS Validation (Dean Vortex Study) |
| **Year** | 2020+（具体 DOI 待核实）|
| **Search keywords** | `"curved duct" "Dean vortex" "RANS validation" 2020` |
| **Target journals** | International Journal of Heat and Fluid Flow, Journal of Fluids Engineering, Physics of Fluids |
| **Geometry family** | curved_duct_elbow |
| **Flow regime** | internal |
| **Steady/Unsteady** | steady-state |
| **Dimensionality** | **3D (fully 3D — curved duct cannot be approximated as 2D)** |
| **Existing benchmark anchor** | 无（需新建）|
| **Existing fixture alignment** | `services/simple_geometry/elbow_duct_mvp.py`（参考现有弯管 fixture；本文是 Dean vortex 版本的扩展）|

---

## 几何参数

| 参数 | 值 | 单位 | 说明 |
|------|---|------|------|
| `hydraulic_diameter_Dh` | TBD | m | 管道截面水力直径 |
| `curvature_radius_Rc` | TBD | m | 中心线曲率半径；Rc/Dh 为曲率比 |
| `curvature_ratio_Rc_Dh` | TBD | 无量纲 | 通常 0.5–3.0；Dean 数 De = Re × sqrt(Rc/Dh) |
| `bend_angle` | 90 | degrees | 90 度弯管最常见 |
| `inlet_section_length` | ≥ 10 × Dh | m | 上游直管段，确保充分发展入口 |
| `outlet_section_length` | ≥ 10 × Dh | m | 下游直管段 |
| `cross_section_shape` | TBD（矩形或圆形）| — | 矩形 blockMesh 更简单；圆形更真实 |

---

## 边界条件

| 边界 | 类型 | 说明 |
|------|------|------|
| **入口** | **fully_developed_velocity_profile** | ⚠️ **关键复杂性**：必须使用充分发展速度剖面，不能用均匀速度。需要 20D+ 长直管段或 Blasius/tanh 剖面注入。 |
| **出口** | pressure_outlet | 零表压或指定背压 |
| **内壁（inner wall）** | no_slip_wall | 内曲率壁面（凹侧）|
| **外壁（outer wall）** | no_slip_wall | 外曲率壁面（凸侧）|

---

## 关键无量纲数

| 无量纲数 | 值 | 定义 |
|---------|---|------|
| **Re** | ~1000–50000 | Re = U_mean × D_h / nu |
| **Dean number De** | De = Re × sqrt(Rc/Dh) | 曲管流动的主控无量纲参数；De > ~11.6 表示 Dean 不稳定性 / 涡旋形成 |
| **Ro** | Ro = U_mean / (Rc × ω) | Rossby 数；适用于旋转流或强曲率流动 |

---

## Solver 兼容性

| 项目 | 兼容情况 |
|------|---------|
| **Solver** | ✅ simpleFoam（steady-state）|
| **Turbulence model** | ✅ k-epsilon 或 RNG k-epsilon；RNG 对曲率效果更好 |
| **Blocks** | ⚠️ **主要复杂性**：需要多块结构网格 + 弧形段 |

> ⚠️ **3D 警告**：这是**完全 3D** 的情况——不能像空腔或背向台阶那样近似为 2D。blockMesh 需要多块结构网格来逼近弯曲段。这是 Tier 1 中最复杂的案例。

---

## 可提取指标

| 指标 | 期望值 | 数据来源 | Tolerance |
|------|--------|---------|-----------|
| **secondary_flow_velocity_contour** | 截面速度矢量显示双对称 Dean 涡旋 | PIV/LDV 数据 | 定性+半定量 |
| **Dean_number_critical** | De_crit ≈ 11.6（层流工况）| Baldwin et al. / Taylor et al. JFM 1990 | 定性 |
| **circumferential_velocity_Utheta** | Dean 涡旋特征的速度分量 | 验证论文 PIV 数据 | TBD |
| **pressure_drop_across_bend** | K × 0.5 × ρ × U_mean²；K 为损失系数 | Darcy-Weisbach 或直接测量 | 10% |

---

## 复现风险评估

| 风险项 | 级别 | 缓解 |
|--------|------|------|
| 具体 2020+ DOI 尚未找到 | 中 | Taylor et al. JFM 1990 是规范参考（但属于历史文献 pre-2020）|
| 完全 3D 多块网格 | 高 | 弯曲段可使用多块直线段逼近圆弧，或使用 `arc` 关键字 |
| 入口 fully-developed BC | 高 | 优先使用加长直管段方案（20D+）|
| Dean 涡旋定性验证 | 中 | 截面速度矢量可视化是主要验证手段 |

---

## 与现有 Fixture 的关系

| 现有 Fixture | 物理对比 |
|-------------|---------|
| `elbow_duct_mvp.py` | 现有 fixture 是简单 90° 弯管；本文在此基础上增加 Dean vortex 物理（高 De 数下显著）|

---

## Notes for Codex（执行提示）

1. **这是 Tier 1 中最复杂的案例**：完全 3D + 弯曲几何 + Dean 涡旋物理。比空腔、背向台阶、收缩管道都复杂。**做完空腔之后再考虑这个**。
2. **定义物理是 Dean 涡旋**：由离心力在曲管中形成的双对称涡旋。这与压力梯度驱动的分离有本质区别。
3. **不要尝试 2D 建模**：曲管流动没有 2D 近似。需要完整 3D 网格。
4. **入口 BC 是主要难点**：fully-developed profile 需要 20D+ 入口直管段让流动自然发展，或直接注入 Blasius 剖面。直管段方案在 blockMesh 中更简单。
5. **弯曲段网格**：blockMesh 可以用 `arc` 关键字处理圆弧，或用多个直线块逼近（更多单元格但更容易生成）。多块（4-16 个块）逼近弯曲段是常见做法。
6. **主要验证指标是定性的**：Dean 涡旋对在截面速度矢量中可见。次要指标：压力损失系数 K。

---

## Notes for Learning Loop（学习闭环）

1. **这是 Tier 1 最进阶的案例**：完全 3D + 弯曲几何 + Dean 涡旋物理。在完成空腔流之后进行。
2. **核心物理机制**：离心力在曲管中产生二次环流（Dean 涡旋）。这与压力梯度驱动分离的机制有本质不同。
3. **实用技能**：弯曲几何的多块结构网格生成是 CFD 从业者的重要技能。
4. **通向更复杂流动的桥梁**：本文案例也是向离心泵蜗壳、HVAC 弯管等更复杂流动的过渡。

---

## 后续动作

- [ ] 搜索具体 2020+ DOI：`"curved duct" "Dean vortex" "RANS validation" 2020` in Int. J. Heat and Fluid Flow / JFE / PoF
- [ ] 确定物理尺度（Dh 以米为单位）
- [ ] 获取 Taylor et al. JFM 1990 作为 Dean 涡旋参考数据
- [ ] 确定入口 fully-developed BC 策略（加长直管段 vs Blasius 注入）
- [ ] 在 `comparison.py` 中新建 `curved_duct_dean_vortex` benchmark 定义
- [ ] 确认 blockMesh 中弯曲段的多块网格策略
- [ ] 创建 `curved_duct_benchmark_mvp.py`
