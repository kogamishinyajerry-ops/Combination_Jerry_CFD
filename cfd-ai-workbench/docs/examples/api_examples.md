# API 示例返回

## POST /api/v1/healing/cases/{id}/run

### 请求
```json
{
  "action_plan": null,
  "config": {
    "tolerance_repair": {
      "max_tolerance": 1e-4
    }
  }
}
```

### 成功响应 (200 OK)
```json
{
  "case_id": 1,
  "status": "completed",
  "report": {
    "case_id": 1,
    "source_geometry": "/workspace/.../checked.step",
    "started_at": "2026-03-21T10:30:00",
    "finished_at": "2026-03-21T10:30:15.500000",
    "actions": [...],
    "summary": {
      "actions_run": 6,
      "success_count": 6,
      "failed_count": 0,
      "geometry_stability": "stable",
      "residual_readiness": true,
      "blocking_failures": [],
      "issues_resolved": 0,
      "issues_remaining": 0
    },
    "output_geometry_path": "/workspace/.../healed_1.step",
    "output_geometry_format": "STEP"
  },
  "message": "Healing completed: stable"
}
```

### 失败响应 (400 Bad Request)
```json
{
  "detail": "Case must be in 'cad_checked' or 'healed' state, current: uploaded"
}
```

## GET /api/v1/healing/cases/{id}/report

### 成功响应 (200 OK)
返回完整的 HealingReport JSON（见 healing_report_example.json）

## GET /api/v1/healing/actions

### 成功响应 (200 OK)
```json
{
  "actions": [
    {
      "type": "heal_shapes",
      "name": "Heal Shapes",
      "description": "Comprehensive shape healing using ShapeHealing"
    },
    {
      "type": "sew_faces",
      "name": "Sew Faces",
      "description": "Sew adjacent faces to create shells/solids"
    },
    {
      "type": "remove_duplicates",
      "name": "Remove Duplicates",
      "description": "Remove duplicate geometric entities"
    },
    {
      "type": "tolerance_repair",
      "name": "Tolerance Repair",
      "description": "Fix tolerance issues in geometry"
    },
    {
      "type": "small_feature_cleanup",
      "name": "Small Feature Cleanup",
      "description": "Detect and remove small features"
    },
    {
      "type": "residual_recheck",
      "name": "Residual Recheck",
      "description": "Recheck quality after healing"
    }
  ]
}
```

## POST /api/v1/domain/cases/{id}/build

### 请求
```json
{
  "build_mode": "external_flow",
  "config": {
    "external_flow": {
      "expansion_ratios": [2.0, 1.5, 1.5, 2.0],
      "min_padding": 0.1
    }
  }
}
```

### 成功响应 (200 OK)
```json
{
  "case_id": 1,
  "status": "completed",
  "report": {
    "case_id": 1,
    "build_mode": "external_flow",
    "started_at": "2026-03-21T10:35:00",
    "finished_at": "2026-03-21T10:35:10.200000",
    "summary": {
      "build_mode": "external_flow",
      "success": true,
      "blocking_reason": null,
      "boundary_candidate_count": 5,
      "region_count": 2,
      "volume": 0.125
    },
    "boundary_candidates": [...],
    "region_map": {...},
    "output_domain_geometry_path": "/workspace/.../domain_1.step",
    "output_geometry_format": "STEP"
  },
  "message": "Domain building completed"
}
```

### 失败响应 - Not Ready (400 Bad Request)
```json
{
  "detail": "Geometry not ready for domain building: Geometry is not valid, No solids found"
}
```

## GET /api/v1/domain/cases/{id}/boundaries

### 成功响应 (200 OK)
```json
[
  {
    "candidate_id": "inlet_x_neg",
    "candidate_type": "inlet_candidate",
    "source_entity_refs": ["domain_face:x_neg"],
    "confidence": 0.7,
    "description": "Negative X face (default inlet candidate)",
    "metrics": {
      "face": "x_neg",
      "area": 0.28125,
      "center": [-0.5, 0.0, 0.0]
    }
  },
  ...
]
```

## GET /api/v1/domain/cases/{id}/regions

### 成功响应 (200 OK)
```json
{
  "fluid_regions": [
    {
      "region_id": "fluid_domain",
      "region_type": "fluid_region",
      "volume": 0.125,
      "bounding_box": {
        "min": [-0.5, -0.375, -0.375],
        "max": [0.5, 0.375, 0.375]
      }
    }
  ],
  "obstacle_regions": [...],
  "boundary_groups": {
    "inlet": ["inlet_x_neg"],
    "outlet": ["outlet_x_pos"],
    "walls": ["wall_y_neg", "wall_y_pos", ...],
    "obstacle": ["obstacle_surfaces"]
  },
  "notes": [
    "External flow domain created with bounding box approach",
    "User should verify boundary assignments"
  ]
}
```
