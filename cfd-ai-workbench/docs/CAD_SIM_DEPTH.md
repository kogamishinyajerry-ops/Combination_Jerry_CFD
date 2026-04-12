# CAD + Simulation 深度语义理解系统

**方向**: 从"几何检查"到"语义理解"的根本性跨越
**目标**: 让系统真正理解CAD是什么，并自动配置物理正确的仿真

---

## 核心愿景

```
输入:
  - CAD几何 (STEP/IGES/BREP) - 飞机机翼
  - 算例描述: "跨音速客机翼型，马赫0.85，翼展3m，襟翼收上"

输出:
  - 完整的OpenFOAM仿真配置
  - 自动识别的边界条件 (前缘/后缘/上下表面/襟翼)
  - 自动推荐的湍流模型和网格策略
  - 参数化的几何修改能力 (襟翼下偏20度)
```

---

## 系统架构

### 层级设计

```
┌─────────────────────────────────────────────────────────────────────┐
│                    User Input Layer                                   │
│         CAD Geometry + Case Description (Natural Language)             │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    CAD Semantic Parser                                │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                │
│  │ Topological │  │  Geometric  │  │   Feature   │                │
│  │   Parser    │  │  Analyzer   │  │ Recognizer  │                │
│  └─────────────┘  └─────────────┘  └─────────────┘                │
│         │                │                │                          │
│         └────────────────┼────────────────┘                        │
│                          ▼                                          │
│              ┌─────────────────────┐                                │
│              │  Semantic Geometry  │                                │
│              │       Model         │                                │
│              │  (What is this?)   │                                │
│              └─────────────────────┘                                │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                Physics Mapping Engine                                  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                │
│  │  Boundary   │  │  Physics   │  │   Mesh    │                │
│  │ Condition   │  │  Parameter │  │  Strategy │                │
│  │  Inference  │  │   Engine   │  │   Planner  │                │
│  └─────────────┘  └─────────────┘  └─────────────┘                │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                 OpenFOAM Case Generator                              │
│  - 自动边界条件 (inlet, outlet, wall, symmetry)                     │
│  - 自动网格策略 (boundary layer, leading edge refinement)             │
│  - 自动物理模型 (turbulence model, solver selection)                 │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 核心模块

### 1. CAD语义解析器 (CAD Semantic Parser)

**目标**: 理解"这是什么几何"

#### 1.1 拓扑解析器 (Topological Parser)
```python
输入: STEP/BREP文件
输出:
  - 实体列表 (solids)
  - 面列表 (faces) + 法矢 + 面积
  - 边列表 (edges) + 曲率 + 长度
  - 顶点列表 (vertices)
  - 拓扑关系图 (face-adjacency graph)
```

#### 1.2 几何分析器 (Geometric Analyzer)
```python
计算:
  - 主曲率 (principal curvatures) - 识别柱面/球面/平面
  - 高斯曲率 - 识别鞍点/极值点
  - 表面积 + 体积
  - Bounding box + Centroid
  - 对称性检测 (mirror symmetry plane)
```

#### 1.3 特征识别器 (Feature Recognizer)

**核心**: 识别机翼、襟翼、翼梁等部件

```python
识别能力:
  ├── 翼型截面识别 (Airfoil Profile)
  │   └── 提取: 弦线、前缘角、后缘角、弯度、厚度
  ├── 翼面识别 (Wing Surface)
  │   └── 识别: 上表面/下表面/前缘/后缘
  ├── 翼肋识别 (Rib Structure)
  │   └── 识别: 加强筋位置和形状
  ├── 活动面识别 (Movable Surfaces)
  │   └── 识别: 襟翼/副翼/前缘缝翼
  └── 连接点识别 (Junction Points)
      └── 识别: 翼根/翼尖/发动机挂载点
```

---

### 2. 物理映射引擎 (Physics Mapping Engine)

**目标**: 知道"该怎么设置物理边界条件"

#### 2.1 边界条件推理器 (BC Inference)
```python
基于几何特征自动推断:
  - 前缘 (Leading Edge) → 驻点/高曲率区 → 网格加密
  - 后缘 (Trailing Edge) → 出口/可能的速度亏损区
  - 上表面 (Upper Surface) → 加速区 → 可能的边界层分离
  - 下表面 (Lower Surface) → 压力恢复区
  - 翼尖 (Wing Tip) → 对称面或出口(开环翼尖)
```

#### 2.2 物理参数引擎 (Physics Parameter Engine)
```python
基于算例描述和几何特征:
  - 推荐湍流模型:
    - 跨音速(Ma>0.7) → kOmegaSST
    - 低速(Re<10^6) → kEpsilon
    - 大分离 → SAS-SST
  - 推荐网格策略:
    - y+ ≈ 1 (墙体函数) 或 y+ ≈ 0.1 (低雷诺数)
    - 前缘网格密度
    - 尾流区网格
  - 推荐求解器:
    - 不可压缩 → simpleFoam
    - 可压缩 → rhoCentralFoam / sonicFoam
```

---

### 3. 几何参数化引擎 (Geometry Parameterization Engine)

**目标**: 能够"修改CAD"

```python
参数化能力:
  - 襟翼偏角: flap_deflection = 0° to 40°
  - 发动机推力角: thrust_angle = -10° to +10°
  - 翼展折叠: wing_fold_angle = 0° to 90°
  - 攻角: angle_of_attack = -5° to +20°

每修改一个参数:
  1. 修改CAD几何 (几何变换)
  2. 重新识别特征
  3. 重新推断边界条件
  4. 更新仿真配置
```

---

## 多智能体团队架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                          Team                                         │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │              Shared Context: Project Context                  │  │
│  │  - CAD geometry model                                        │  │
│  │  - Case description                                         │  │
│  │  - Semantic interpretation                                   │  │
│  │  - Physics mapping result                                    │  │
│  │  - Simulation config                                        │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                              │                                       │
│    ┌────────────┬────────────┴────────────┬────────────┐           │
│    │            │                         │            │             │
│    ▼            ▼                         ▼            ▼           │
│ ┌──────┐  ┌─────────┐            ┌────────────┐  ┌──────────┐     │
│ │  PM  │  │Architect│            │  Domain    │  │  Coder  │     │
│ │      │  │         │            │  Expert    │  │          │     │
│ └──────┘  └─────────┘            └────────────┘  └──────────┘     │
│    │            │                         │            │             │
└────│────────────│─────────────────────────│────────────│────────────┘
     │            │                         │            │
     ▼            ▼                         ▼            ▼
```

### 角色定义

| 角色 | 职责 | 关键能力 |
|------|------|---------|
| **ProjectManager** | 项目总进度、里程碑 | 阶段规划、任务分解 |
| **Architect** | 系统架构设计 | 模块接口、技术路线 |
| **DomainExpert** | 航空CFD领域知识 | 翼型知识、物理推理、BC推断 |
| **CADParser** | CAD几何解析 | 拓扑解析、特征识别、参数化 |
| **Coder** | 代码实现 | OpenFOAM配置生成、网格策略 |
| **Evaluator** | 测试验证 | 仿真结果验证、知识库评估 |

---

## 开发阶段

### Phase A: CAD语义基础 (3-4周)
```
目标: 建立翼型识别和基础特征提取

Milestones:
- [ ] 拓扑解析器 (读取STEP/BREP，提取面/边/顶点)
- [ ] 曲率分析器 (主曲率、高斯曲率)
- [ ] 翼型截面识别 (NACA翼型拟合)
- [ ] 前缘/后缘自动标注
- [ ] 翼面分割 (上表面/下表面)
```

### Phase B: 物理语义映射 (3-4周)
```
目标: 建立几何特征到物理BC的映射

Milestones:
- [ ] 边界条件推理规则库
- [ ] 物理参数推荐引擎
- [ ] 对称性检测和边界映射
- [ ] 翼尖边界处理策略
```

### Phase C: 深度特征识别 (4-6周)
```
目标: 识别复杂几何特征

Milestones:
- [ ] 襟翼/副翼自动识别
- [ ] 翼梁/翼肋结构识别
- [ ] 发动机挂载区域识别
- [ ] 多翼面联合分析
```

### Phase D: 参数化与优化 (4-6周)
```
目标: 支持几何参数修改和仿真优化

Milestones:
- [x] 几何变换引擎 (旋转/平移/缩放) ✅
- [x] 襟翼偏角参数化 ✅
- [x] 攻角参数化 ✅
- [x] 自动重新网格生成 ✅ (2026-03-24)

实现:
- AutoReconfigurator class in services/cad_sim_integrator/reconfigurator.py
- BCUpdate, MeshUpdate, SimulationComparison dataclasses
- update_flap_deflection(): BC adaptation for high deflection
- update_angle_of_attack(): velocity component updates
- calculate_mesh_update_for_aoa(): mesh refinement planning
- compare_simulations(): parameter sweep analysis
```

### Phase E: 知识库与自学习 (长期)
```
目标: 建立领域知识库

Milestones:
- [ ] 翼型数据库 (UIUC NACA数据库)
- [ ] 边界条件经验规则
- [ ] 网格设置最佳实践
- [ ] 仿真参数推荐历史
```

---

## 技术参考

### 航空CFD领域知识

**翼型参数**:
- 弦长 (chord): 1-5m for typical aircraft
- 弯度 (camber): 1-6% for typical airfoils
- 厚度 (thickness): 3-21% for NACA 4-digit

**流动状态**:
- 亚音速: Ma < 0.3
- 跨音速: 0.3 < Ma < 1.0
- 超音速: Ma > 1.0

**雷诺数**:
- 小型飞机: Re ~ 10^6
- 大型客机: Re ~ 10^7 to 10^8

**典型边界条件**:
- 进口: velocity-inlet (给来流速度+方向)
- 出口: pressure-outlet
- 壁面: no-slip wall
- 对称面: symmetry

---

## 成功指标

| 指标 | 目标 |
|------|------|
| CAD识别准确率 | > 90% (标准翼型) |
| BC推断准确率 | > 85% (有经验规则) |
| 参数化修改时间 | < 5秒 (简单变换) |
| 网格生成时间 | < 30秒 (标准翼型) |
| 仿真配置完整性 | 100% (无需手动补充) |

---

*这是一个长期核心方向，需要持续迭代和优化。*
