"""
边界条件模板库

提供预定义的边界条件模板和自动匹配功能。
"""

import logging
import yaml
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from ..exceptions import (
    CADProcessingError,
    CADSeverity,
)

logger = logging.getLogger(__name__)


class AircraftType(Enum):
    """飞机类型"""
    COMMERCIAL = "commercial"       # 商用机
    FIGHTER = "fighter"             # 战斗机
    GENERAL_AVIATION = "general"    # 通用航空
    UAV = "uav"                     # 无人机
    GLIDER = "glider"               # 滑翔机


@dataclass
class BCTemplate:
    """边界条件模板"""
    name: str
    boundary_type: str
    component_name: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    description: str = ""
    required: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "type": self.boundary_type,
            "component": self.component_name,
            "parameters": self.parameters,
            "description": self.description,
            "required": self.required,
        }


@dataclass
class AircraftBCTemplate:
    """飞机边界条件模板"""
    name: str
    aircraft_type: AircraftType
    boundary_conditions: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    description: str = ""
    mach_number: float = 0.0
    reynolds_number: float = 0.0
    reference_area: float = 0.0
    reference_length: float = 0.0


# 预定义模板
COMMERCIAL_AIRCRAFT_TEMPLATE = AircraftBCTemplate(
    name="commercial_aircraft",
    aircraft_type=AircraftType.COMMERCIAL,
    description="商用飞机边界条件模板（如 Boeing 737, Airbus A320）",
    mach_number=0.78,
    reynolds_number=1e7,
    reference_area=120.0,  # m^2
    reference_length=30.0,  # m
    boundary_conditions={
        "fuselage_nose": {
            "type": "velocity_inlet",
            "value": [250.0, 0.0, 0.0],
            "unit": "m/s",
            "description": "远场速度入口",
        },
        "fuselage_tail": {
            "type": "pressure_outlet",
            "value": 101325.0,
            "unit": "Pa",
            "description": "压力出口",
        },
        "wing_surfaces": {
            "type": "wall",
            "no_slip": True,
            "description": "机翼表面（无滑移壁面）",
        },
        "fuselage_surface": {
            "type": "wall",
            "no_slip": True,
            "description": "机身表面",
        },
        "symmetry_plane": {
            "type": "symmetry",
            "axis": "z",
            "description": "对称面（对于半模型）",
        },
        "far_field": {
            "type": "far_field",
            "mach_number": 0.78,
            "pressure": 101325.0,
            "description": "远场边界",
        },
    },
)

FIGHTER_AIRCRAFT_TEMPLATE = AircraftBCTemplate(
    name="fighter_aircraft",
    aircraft_type=AircraftType.FIGHTER,
    description="战斗机边界条件模板（如 F-16, F-22）",
    mach_number=1.5,
    reynolds_number=5e7,
    reference_area=50.0,
    reference_length=15.0,
    boundary_conditions={
        "fuselage_nose": {
            "type": "velocity_inlet",
            "value": [510.0, 0.0, 0.0],
            "unit": "m/s",
            "description": "超音速入口（Mach 1.5）",
        },
        "fuselage_tail": {
            "type": "pressure_outlet",
            "value": 101325.0,
            "unit": "Pa",
            "description": "压力出口",
        },
        "wing_surfaces": {
            "type": "wall",
            "no_slip": True,
            "description": "机翼表面",
        },
        "engine_inlet": {
            "type": "mass_flow_inlet",
            "value": 150.0,
            "unit": "kg/s",
            "description": "发动机入口",
        },
        "engine_nozzle": {
            "type": "pressure_inlet",
            "value": 200000.0,
            "unit": "Pa",
            "description": "发动机喷嘴",
        },
    },
)

GENERAL_AVIATION_TEMPLATE = AircraftBCTemplate(
    name="general_aviation",
    aircraft_type=AircraftType.GENERAL_AVIATION,
    description="通用航空飞机模板（如 Cessna 172）",
    mach_number=0.2,
    reynolds_number=5e6,
    reference_area=16.0,
    reference_length=8.0,
    boundary_conditions={
        "fuselage_nose": {
            "type": "velocity_inlet",
            "value": [68.0, 0.0, 0.0],
            "unit": "m/s",
            "description": "低速入口",
        },
        "fuselage_tail": {
            "type": "pressure_outlet",
            "value": 101325.0,
            "unit": "Pa",
            "description": "压力出口",
        },
        "wing_surfaces": {
            "type": "wall",
            "no_slip": True,
            "description": "机翼表面",
        },
    },
)

UAV_TEMPLATE = AircraftBCTemplate(
    name="uav",
    aircraft_type=AircraftType.UAV,
    description="无人机模板",
    mach_number=0.1,
    reynolds_number=1e5,
    reference_area=1.0,
    reference_length=1.0,
    boundary_conditions={
        "propeller_disk": {
            "type": "fan_boundary",
            "pressure_jump": 100.0,
            "unit": "Pa",
            "description": "螺旋桨滑流面",
        },
        "wing_surfaces": {
            "type": "wall",
            "no_slip": True,
        },
    },
)


class BCTemplateLibrary:
    """
    边界条件模板库
    
    管理和提供预定义的边界条件模板。
    """
    
    def __init__(self):
        self.templates: Dict[str, AircraftBCTemplate] = {}
        self.custom_templates: Dict[str, AircraftBCTemplate] = {}
        
        # 加载默认模板
        self._load_default_templates()
    
    def _load_default_templates(self):
        """加载默认模板"""
        self.templates["commercial"] = COMMERCIAL_AIRCRAFT_TEMPLATE
        self.templates["fighter"] = FIGHTER_AIRCRAFT_TEMPLATE
        self.templates["general"] = GENERAL_AVIATION_TEMPLATE
        self.templates["uav"] = UAV_TEMPLATE
    
    def get_template(self, name: str) -> Optional[AircraftBCTemplate]:
        """获取模板"""
        return self.templates.get(name) or self.custom_templates.get(name)
    
    def get_templates_by_type(
        self,
        aircraft_type: AircraftType,
    ) -> List[AircraftBCTemplate]:
        """按飞机类型获取模板"""
        return [
            t for t in list(self.templates.values()) + list(self.custom_templates.values())
            if t.aircraft_type == aircraft_type
        ]
    
    def add_template(self, template: AircraftBCTemplate):
        """添加自定义模板"""
        self.custom_templates[template.name] = template
        logger.info(f"Added custom template: {template.name}")
    
    def remove_template(self, name: str):
        """移除模板"""
        if name in self.custom_templates:
            del self.custom_templates[name]
        else:
            logger.warning(f"Cannot remove built-in template: {name}")
    
    def list_templates(self) -> List[str]:
        """列出所有模板名称"""
        return list(self.templates.keys()) + list(self.custom_templates.keys())
    
    def save_to_yaml(self, file_path: str):
        """保存模板到 YAML"""
        data = {
            name: {
                "name": template.name,
                "aircraft_type": template.aircraft_type.value,
                "description": template.description,
                "mach_number": template.mach_number,
                "reynolds_number": template.reynolds_number,
                "reference_area": template.reference_area,
                "reference_length": template.reference_length,
                "boundary_conditions": template.boundary_conditions,
            }
            for name, template in self.custom_templates.items()
        }
        
        with open(file_path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, default_flow_style=False, allow_unicode=True)
    
    def load_from_yaml(self, file_path: str):
        """从 YAML 加载模板"""
        with open(file_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        
        for name, template_data in data.items():
            template = AircraftBCTemplate(
                name=template_data["name"],
                aircraft_type=AircraftType(template_data["aircraft_type"]),
                description=template_data.get("description", ""),
                mach_number=template_data.get("mach_number", 0.0),
                reynolds_number=template_data.get("reynolds_number", 0.0),
                reference_area=template_data.get("reference_area", 0.0),
                reference_length=template_data.get("reference_length", 0.0),
                boundary_conditions=template_data.get("boundary_conditions", {}),
            )
            self.add_template(template)


class TemplateMatcher:
    """
    模板匹配器
    
    根据组件特征自动匹配最佳边界条件模板。
    """
    
    def __init__(
        self,
        library: Optional[BCTemplateLibrary] = None,
    ):
        self.library = library or BCTemplateLibrary()
    
    def match(
        self,
        components: List[str],
        aircraft_type: Optional[AircraftType] = None,
    ) -> Optional[AircraftBCTemplate]:
        """
        匹配最佳模板
        
        Args:
            components: 组件名称列表
            aircraft_type: 飞机类型（可选）
            
        Returns:
            匹配的模板
        """
        if aircraft_type:
            templates = self.library.get_templates_by_type(aircraft_type)
            if templates:
                return templates[0]
        
        # 根据组件匹配
        best_template = None
        best_score = 0
        
        for template in list(self.library.templates.values()) + list(self.library.custom_templates.values()):
            score = self._calculate_match_score(components, template)
            if score > best_score:
                best_score = score
                best_template = template
        
        return best_template if best_score > 0.3 else None
    
    def apply_template(
        self,
        template: AircraftBCTemplate,
        component_faces: Dict[str, List[int]],
    ) -> Dict[int, Dict[str, Any]]:
        """
        应用模板到组件
        
        Args:
            template: 边界条件模板
            component_faces: 组件到面的映射 {component_name: [face_ids]}
            
        Returns:
            面到边界条件的映射 {face_id: boundary_condition}
        """
        boundary_conditions = {}
        
        for component_name, face_ids in component_faces.items():
            # 查找匹配的边界条件
            for bc_name, bc_data in template.boundary_conditions.items():
                # 简单名称匹配
                if component_name.lower() in bc_name.lower() or bc_name.lower() in component_name.lower():
                    for face_id in face_ids:
                        boundary_conditions[face_id] = bc_data
                    break
        
        return boundary_conditions
    
    def _calculate_match_score(
        self,
        components: List[str],
        template: AircraftBCTemplate,
    ) -> float:
        """计算匹配分数"""
        score = 0.0
        total = len(template.boundary_conditions)
        
        for component in components:
            for bc_name in template.boundary_conditions:
                if component.lower() in bc_name.lower() or bc_name.lower() in component.lower():
                    score += 1.0
                    break
        
        return score / max(total, 1)
    
    def suggest_parameters(
        self,
        template: AircraftBCTemplate,
        component: str,
    ) -> Dict[str, Any]:
        """建议参数"""
        for bc_name, bc_data in template.boundary_conditions.items():
            if component.lower() in bc_name.lower():
                return bc_data
        
        return {}


class TemplateEditor:
    """
    模板编辑器
    
    用于创建和编辑边界条件模板。
    """
    
    def __init__(self, library: Optional[BCTemplateLibrary] = None):
        self.library = library or BCTemplateLibrary()
    
    def create_template(
        self,
        name: str,
        aircraft_type: AircraftType,
        description: str = "",
    ) -> AircraftBCTemplate:
        """创建新模板"""
        template = AircraftBCTemplate(
            name=name,
            aircraft_type=aircraft_type,
            description=description,
        )
        return template
    
    def add_boundary_condition(
        self,
        template: AircraftBCTemplate,
        component_name: str,
        bc_type: str,
        parameters: Dict[str, Any],
    ):
        """添加边界条件"""
        bc_data = {
            "type": bc_type,
            **parameters
        }
        template.boundary_conditions[component_name] = bc_data
    
    def remove_boundary_condition(
        self,
        template: AircraftBCTemplate,
        component_name: str,
    ):
        """移除边界条件"""
        if component_name in template.boundary_conditions:
            del template.boundary_conditions[component_name]
    
    def save_template(self, template: AircraftBCTemplate):
        """保存模板到库"""
        self.library.add_template(template)
    
    def validate_template(self, template: AircraftBCTemplate) -> List[str]:
        """验证模板"""
        errors = []
        
        if not template.name:
            errors.append("Template name is required")
        
        if not template.boundary_conditions:
            errors.append(f"Template '{template.name}' has no boundary conditions")
        
        for component, bc_data in template.boundary_conditions.items():
            if "type" not in bc_data:
                errors.append(f"Boundary condition '{component}' missing type")
        
        return errors


def get_default_library() -> BCTemplateLibrary:
    """获取默认模板库"""
    return BCTemplateLibrary()


def get_template_for_aircraft(aircraft_type: str) -> Optional[AircraftBCTemplate]:
    """根据飞机类型获取模板"""
    library = BCTemplateLibrary()
    return library.get_template(aircraft_type)
