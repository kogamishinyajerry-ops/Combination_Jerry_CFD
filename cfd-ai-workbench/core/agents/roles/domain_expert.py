"""
DomainExpert Role for OpenClaw - Aerospace CFD Specialist

Responsible for:
- Providing aerospace CFD domain knowledge
- Inferring boundary conditions from geometric features
- Recommending physics parameters (turbulence model, solver, etc.)
- Validating simulation configurations

This is the "brain" that understands what physics should be applied
to the parsed CAD geometry.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from ..messages import Message, MessageType, ConversationContext
from .base import Action, CoordinatedRole


logger = logging.getLogger(__name__)


class AirfoilAnalysisAction(Action):
    """Analyze airfoil geometry and provide domain knowledge"""

    name = "AirfoilAnalysis"
    description = "Analyze airfoil geometry and provide domain knowledge"

    def __init__(self, geometry_info: Dict, context: Optional[ConversationContext] = None):
        super().__init__(context)
        self.geometry_info = geometry_info

    async def run(self) -> Message:
        """Analyze airfoil and provide domain knowledge"""
        analysis = self._analyze_airfoil()
        return Message.create_message(
            content=analysis,
            msg_type=MessageType.REPORT,
            sent_from="DomainExpert",
            cause_by=self.name,
            instruct_content={
                "analysis_type": "airfoil",
                "features_identified": self.geometry_info.get("features", []),
            },
        )

    def _analyze_airfoil(self) -> str:
        """Perform airfoil-specific analysis"""
        features = self.geometry_info.get("features", [])
        chord = self.geometry_info.get("chord_length", 1.0)
        thickness = self.geometry_info.get("thickness_ratio", 0.12)
        camber = self.geometry_info.get("camber_ratio", 0.04)

        analysis = f"""# Airfoil Domain Analysis

## Geometric Features Identified
{chr(10).join(f"- {f}" for f in features)}

## Airfoil Parameters
- Chord Length: {chord:.4f} m
- Max Thickness Ratio: {thickness:.2%}
- Camber Ratio: {camber:.2%}

## Domain Knowledge

### 1. Flow Regime Classification
"""
        # Determine flow regime
        if thickness > 0.15 or camber > 0.06:
            analysis += "- High camber/thickness: May experience flow separation at lower angles\n"
        else:
            analysis += "- Standard thin airfoil: Attached flow expected up to moderate AoA\n"

        analysis += """
### 2. Leading Edge Handling
- Leading edge radius is critical for stall behavior
- Recommend: y+ ≈ 1 for wall functions or y+ ≈ 0.1 for low-Re

### 3. Trailing Edge Treatment
- Sharp trailing edge: Use extrapolation BC or FOextrap
- Thick trailing edge: Consider pressure outlet with target mass flow

### 4. Turbulence Model Recommendation
"""
        # Recommend turbulence model based on geometry
        if thickness < 0.1:
            analysis += "- Thin airfoil: kOmegaSST (good near-wall resolution)\n"
        else:
            analysis += "- Blunt airfoil: kOmegaSST or SA (robust for mild separation)\n"

        analysis += """
### 5. Mesh Strategy
- Leading edge: High density cluster (growth rate < 1.2)
- Trailing edge: Wake refinement box
- Boundary layer: y+ < 1 for low-Re, y+ ≈ 1 for wall functions

### 6. Expected Physics
- Attached boundary layer up to AoA ≈ 8-12°
- Shock formation likely above Ma ≈ 0.7-0.8
- Wake-induced drag at moderate to high AoA
"""
        return analysis


class BCInferenceAction(Action):
    """Infer boundary conditions from geometric features"""

    name = "BCInference"
    description = "Infer boundary conditions from geometric features"

    def __init__(
        self,
        semantic_model: Dict,
        topology: Any = None,
        chord_length: float = 1.0,
        context: Optional[ConversationContext] = None,
    ):
        super().__init__(context)
        self.semantic_model = semantic_model
        self.topology = topology
        self.chord_length = chord_length

    async def run(self) -> Message:
        """Infer boundary conditions for each surface region"""
        bc_mapping, region_analysis = self._infer_bc()

        # Build mapping section
        mapping_lines = []
        for region, config in bc_mapping.items():
            mapping_lines.append(f"### {region}")
            if isinstance(config, dict):
                for key, value in config.items():
                    mapping_lines.append(f"  - {key}: {value}")
            else:
                mapping_lines.append(f"  - {config}")
        mapping_section = "\n".join(mapping_lines)

        report = f"""# Boundary Condition Inference

## Feature-to-BC Mapping

{mapping_section}

## Region Analysis

{region_analysis}

## Physics Justification

### Inlet (Upstream Face)
- **Type**: velocity-inlet
- **Justification**: Freestream conditions at upstream
- **Parameters**:
  - Velocity: U∞ from case description
  - Turbulence intensity: 0.05% (low freestream turbulence)
  - Turbulence length scale: 0.001 * chord

### Outlet (Downstream Face)
- **Type**: pressure-outlet
- **Justification**: Downstream pressure boundary
- **Parameters**:
  - Gauge pressure: 0 Pa (reference pressure)
  - Backflow: Use overall boundary condition

### Upper Surface
- **Type**: no-slip wall
- **Justification**: Physical surface of airfoil
- **Treatment**: Standard wall functions (kOmegaSST)

### Lower Surface
- **Type**: no-slip wall
- **Justification**: Physical surface of airfoil
- **Treatment**: Standard wall functions (kOmegaSST)

### Leading Edge
- **Type**: no-slip wall (part of airfoil)
- **Special**: Consider curvature-based refinement

### Trailing Edge
- **Type**: no-slip wall OR outlet
- **Note**: Depends on whether TE is closed or open
- **If open**: Use FOextrap for velocity, fixedValue for pressure

### Symmetry Plane (if applicable)
- **Type**: symmetry
- **Justification**: Mid-span or wind tunnel walls
"""
        return Message.create_message(
            content=report,
            msg_type=MessageType.REPORT,
            sent_from="DomainExpert",
            cause_by=self.name,
            instruct_content={
                "bc_mapping": bc_mapping,
                "confidence": 0.85,
            },
        )

    def _infer_bc(self) -> Tuple[Dict[str, Any], str]:
        """Infer BC for each region based on geometry analysis"""
        features = self.semantic_model.get("identified_features", [])
        symmetry_plane = self.semantic_model.get("symmetry_plane")

        bc = {}
        analysis_lines = []

        # Analyze from topology if available
        if self.topology:
            bbox = self.topology.bounding_box
            chord = self.chord_length

            # Classify faces by position
            inlet_faces = []
            outlet_faces = []
            wall_faces = []
            symmetry_faces = []

            for face in self.topology.faces:
                cx, cy, cz = face.centroid
                nx, ny, nz = face.normal

                # Inlet: faces at minimum X with normal pointing in +X direction
                if cx < bbox.x_min + chord * 0.1 and nx > 0.5:
                    inlet_faces.append(face)
                # Outlet: faces at maximum X with normal pointing in -X direction
                elif cx > bbox.x_max - chord * 0.1 and nx < -0.5:
                    outlet_faces.append(face)
                # Symmetry: faces at midplane with normal pointing in Y direction
                elif abs(cy) < 0.01 * chord and abs(ny) > 0.5:
                    symmetry_faces.append(face)
                # Wall: other faces with normals pointing away from interior
                elif abs(ny) > 0.5 or abs(nz) > 0.5:
                    wall_faces.append(face)

            analysis_lines.append(f"- Inlet candidates: {len(inlet_faces)} faces")
            analysis_lines.append(f"- Outlet candidates: {len(outlet_faces)} faces")
            analysis_lines.append(f"- Wall candidates: {len(wall_faces)} faces")
            analysis_lines.append(f"- Symmetry candidates: {len(symmetry_faces)} faces")

            # Set BC based on detected regions
            if inlet_faces:
                bc["inlet"] = {
                    "type": "velocity-inlet",
                    "faces": len(inlet_faces),
                    "velocity": "freestream",
                    "turbulence": "intensity=0.05%",
                }
            if outlet_faces:
                bc["outlet"] = {
                    "type": "pressure-outlet",
                    "faces": len(outlet_faces),
                    "pressure": "101325 Pa",
                }
            if wall_faces:
                bc["wall"] = {
                    "type": "no-slip wall",
                    "faces": len(wall_faces),
                    "treatment": "wall function (kOmegaSST)",
                }
            if symmetry_faces:
                bc["symmetry"] = {
                    "type": "symmetry",
                    "faces": len(symmetry_faces),
                    "plane": symmetry_plane or "detected",
                }

        # Fallback to feature-based inference
        if not bc:
            if "leading_edge" in features:
                bc["leading_edge"] = "no-slip wall (wall function)"

            if "trailing_edge" in features:
                bc["trailing_edge"] = "no-slip wall OR pressure outlet"

            if "upper_surface" in features:
                bc["upper_surface"] = "no-slip wall (wall function)"

            if "lower_surface" in features:
                bc["lower_surface"] = "no-slip wall (wall function)"

            if "inlet_region" in features:
                bc["inlet"] = "velocity-inlet (freestream)"

            if "outlet_region" in features:
                bc["outlet"] = "pressure-outlet"

            if symmetry_plane:
                bc["symmetry"] = f"symmetry boundary ({symmetry_plane} plane)"

        analysis_section = "\n".join(analysis_lines) if analysis_lines else "Geometry analysis not available"
        return bc, analysis_section


class PhysicsRecommendationAction(Action):
    """Recommend physics parameters based on case description and geometry"""

    name = "PhysicsRecommendation"
    description = "Recommend physics parameters for simulation"

    def __init__(self, case_description: str, geometry_info: Dict, context: Optional[ConversationContext] = None):
        super().__init__(context)
        self.case_description = case_description
        self.geometry_info = geometry_info

    async def run(self) -> Message:
        """Generate physics parameter recommendations"""
        recommendations = self._generate_recommendations()

        return Message.create_message(
            content=recommendations,
            msg_type=MessageType.REPORT,
            sent_from="DomainExpert",
            cause_by=self.name,
            instruct_content={
                "turbulence_model": self._recommend_turbulence_model(),
                "solver": self._recommend_solver(),
                "mesh_strategy": self._recommend_mesh_strategy(),
            },
        )

    def _recommend_turbulence_model(self) -> str:
        """Recommend turbulence model based on case description"""
        desc = self.case_description.lower()

        if "transonic" in desc or "ma 0.7" in desc or "ma 0.8" in desc or "ma 0.85" in desc or "跨音速" in desc:
            return "kOmegaSST (Menter's SST - best for adverse pressure gradients and shock interactions)"
        elif "supersonic" in desc or "ma 1" in desc or "超音速" in desc:
            return "kOmegaSST or SA (Spalart-Allmaras - good for external aerodynamics)"
        elif "low re" in desc or "re 10^5" in desc or "低雷诺" in desc:
            return "kEpsilon or kOmegaSST with low-Re modifications"
        elif "high re" in desc or "re 10^7" in desc or "高雷诺" in desc:
            return "kOmegaSST (wall functions for high-Re)"
        elif "separation" in desc or "stall" in desc or "分离" in desc:
            return "SAS-SST (Scale-Adaptive Simulation - good for unsteady separated flows)"
        else:
            return "kOmegaSST (default for external aerodynamics)"

    def _recommend_solver(self) -> str:
        """Recommend OpenFOAM solver"""
        desc = self.case_description.lower()

        if "transonic" in desc or "supersonic" in desc or "compressible" in desc or "可压" in desc:
            return "rhoCentralFoam (for compressible transonic/supersonic flows)"
        elif "heat transfer" in desc or "传热" in desc:
            return "buoyantSimpleFoam (for steady heat transfer)"
        elif "unsteady" in desc or "瞬态" in desc:
            return "pimpleFoam (for unsteady RANS/LES)"
        else:
            return "simpleFoam (for steady-state incompressible)"

    def _recommend_mesh_strategy(self) -> str:
        """Recommend mesh strategy"""
        desc = self.case_description.lower()
        chord = self.geometry_info.get("chord_length", 1.0)

        strategy = f"""# Mesh Strategy Recommendation

## Domain Size
- Chord-based: chord = {chord:.4f} m
- Domain extents: 20 chord upstream, 30 chord downstream, 10 chord lateral

## Boundary Layer
"""
        if "high re" in desc or "re 10^7" in desc:
            strategy += "- y+ ≈ 1 (wall functions), first cell height ≈ 0.001 * chord\n"
            strategy += "- 15-25 layers, expansion ratio ≤ 1.3\n"
        else:
            strategy += "- y+ ≈ 0.1 (low-Re), first cell height ≈ 0.00001 * chord\n"
            strategy += "- 40+ layers, expansion ratio ≤ 1.2\n"

        strategy += """
## Surface Refinement
- Leading edge: 3 levels refinement (feature recognition)
- Trailing edge: 2 levels + wake refinement box
- Upper/lower surfaces: 2 levels

## Global Settings
- Base mesh size: chord / 40
- Growth rate: 1.2 (aggressive but accurate)
- Min cell size: chord / 400
"""
        return strategy

    def _generate_recommendations(self) -> str:
        """Generate comprehensive physics recommendations"""
        turb_model = self._recommend_turbulence_model()
        solver = self._recommend_solver()
        mesh = self._recommend_mesh_strategy()

        return f"""# Physics Parameter Recommendations

## Based on Case Description
> {self.case_description}

---

## Turbulence Model
**Recommendation**: {turb_model}

**Justification**:
- Selected based on flow regime (transonic, Mach number, Reynolds number)
- kOmegaSST is preferred for external aerodynamics due to:
  - Robust near-wall treatment
  - Good for adverse pressure gradients
  - Accurate prediction of separation

---

## Solver Selection
**Recommendation**: {solver}

**Justification**:
- Selected based on:
  - Compressibility (transonic flows require density-based)
  - Steady vs Unsteady requirements
  - Heat transfer needs

---

{mesh}

---

## Simulation Controls

### Residuals
```
p: 1e-5
U: 1e-6
k: 1e-6
omega: 1e-6
```

### Relaxation Factors (steady)
```
p: 0.3
U: 0.5
k: 0.5
omega: 0.5
```

### Time Step (unsteady)
- Courant number: 0.5 max
- For transonic: maxCo = 0.3 recommended

---

## Validation Checklist
- [ ] Check y+ distribution
- [ ] Verify residuals converge
- [ ] Check mass balance
- [ ] Validate against experimental data (if available)
- [ ] Mesh independence study
"""


class OpenFOAMConfigAction(Action):
    """Generate OpenFOAM configuration files based on CAD geometry and case description"""

    name = "OpenFOAMConfig"
    description = "Generate OpenFOAM dictionary configurations for boundary conditions and fvSchemes"

    def __init__(
        self,
        case_description: str,
        geometry_info: Dict,
        chord_length: float = 1.0,
        velocity: float = 50.0,
        mach_number: float = 0.0,
        context: Optional[ConversationContext] = None,
    ):
        super().__init__(context)
        self.case_description = case_description
        self.geometry_info = geometry_info
        self.chord_length = chord_length
        self.velocity = velocity  # m/s
        self.mach_number = mach_number

    async def run(self) -> Message:
        """Generate OpenFOAM configuration dictionaries"""
        config = self._generate_openfoam_config()

        return Message.create_message(
            content=config,
            msg_type=MessageType.REPORT,
            sent_from="DomainExpert",
            cause_by=self.name,
            instruct_content={
                "boundary_conditions": self._get_bc_dict(),
                "fvSchemes": self._get_fv_schemes(),
                "fvSolution": self._get_fv_solution(),
            },
        )

    def _get_bc_dict(self) -> Dict[str, Any]:
        """Generate boundary condition dictionary for U, p, k, omega"""
        desc = self.case_description.lower()
        is_transonic = "transonic" in desc or self.mach_number > 0.7
        is_compressible = is_transonic or "compressible" in desc

        # Inlet velocity components
        U_magnitude = self.velocity
        U_inlet = f"({U_magnitude} 0 0)"

        # Turbulence intensity
        if "low" in desc and "turb" in desc:
            turbulence_intensity = 0.0005  # 0.05%
        else:
            turbulence_intensity = 0.005  # 0.5%

        bc = {
            "U": {
                "inlet": {"type": "fixedValue", "value": U_inlet},
                "outlet": {"type": "zeroGradient"} if not is_compressible else {"type": "farfieldPressure"},
                "wall": {"type": "noSlip"},
                "symmetry": {"type": "symmetry"},
            },
            "p": {
                "inlet": {"type": "zeroGradient"} if not is_compressible else {"type": "farfieldPressure"},
                "outlet": {"type": "fixedValue", "value": 101325} if not is_compressible else {"type": "zeroGradient"},
                "wall": {"type": "zeroGradient"},
                "symmetry": {"type": "symmetry"},
            },
        }

        # Turbulence fields
        if is_transonic:
            bc["k"] = {
                "inlet": {"type": "fixedValue", "value": f"({turbulence_intensity**2} 0 0 0)"},
                "outlet": {"type": "zeroGradient"},
                "wall": {"type": "kqRWallFunction"},
            }
            bc["omega"] = {
                "inlet": {"type": "fixedValue", "value": "(400 0 0 0)"},
                "outlet": {"type": "zeroGradient"},
                "wall": {"type": "omegaWallFunction", "value": "(1e-8 0 0 0)"},
            }
        else:
            bc["k"] = {
                "inlet": {"type": "fixedValue", "value": f"({turbulence_intensity**2} 0 0 0)"},
                "outlet": {"type": "zeroGradient"},
                "wall": {"type": "kqRWallFunction"},
            }
            bc["omega"] = {
                "inlet": {"type": "fixedValue", "value": "(400 0 0 0)"},
                "outlet": {"type": "zeroGradient"},
                "wall": {"type": "omegaWallFunction", "value": "(1e-8 0 0 0)"},
            }

        return bc

    def _get_fv_schemes(self) -> Dict[str, str]:
        """Get fvSchemes dictionary"""
        desc = self.case_description.lower()
        is_transonic = "transonic" in desc or self.mach_number > 0.7

        schemes = {
            "ddtSchemes": {"default": "steady" if "unsteady" not in desc else "Euler"},
            "gradSchemes": {"default": "Gauss linear"},
            "divSchemes": {
                "default": "none"
                if is_transonic
                else "Gauss linear upwind grad(U)"
            },
            "interpolationSchemes": {"default": "linear"},
            "snGradSchemes": {"default": "corrected"},
        }

        if is_transonic:
            schemes["divSchemes"]["(div(phi,U))"] = "Gauss linearUpwindV"
            schemes["divSchemes"]["(div(phi,e))"] = "Gauss linearUpwind"
            schemes["divSchemes"]["(div(phi,K))"] = "Gauss linearUpwind"
            schemes["divSchemes"]["(div(phiv,p))"] = "Gauss linearUpwind"
            schemes["divSchemes"]["(div(phi,Ekp))"] = "Gauss linearUpwind"
        else:
            schemes["divSchemes"]["(div(phi,U))"] = "Gauss linearUpwindV grad(U)"
            schemes["divSchemes"]["(div(phi,k))"] = "Gauss upwind"
            schemes["divSchemes"]["(div(phi,omega))"] = "Gauss upwind"

        return schemes

    def _get_fv_solution(self) -> Dict[str, Any]:
        """Get fvSolution dictionary"""
        desc = self.case_description.lower()
        is_transonic = "transonic" in desc or self.mach_number > 0.7

        solution = {
            "solvers": {
                "p": {"solver": "GAMG", "tolerance": 1e-7, "relTol": 0.01},
                "U": {"solver": "PBiCGStab", "tolerance": 1e-8, "relTol": 0.01},
            }
        }

        if is_transonic:
            solution["solvers"]["e"] = {
                "solver": "PBiCGStab",
                "tolerance": 1e-8,
                "relTol": 0.01,
            }
            solution["solvers"]["k"] = {
                "solver": "PBiCGStab",
                "tolerance": 1e-8,
                "relTol": 0.01,
            }
            solution["solvers"]["omega"] = {
                "solver": "PBiCGStab",
                "tolerance": 1e-8,
                "relTol": 0.01,
            }
        else:
            solution["solvers"]["k"] = {
                "solver": "PBiCGStab",
                "tolerance": 1e-8,
                "relTol": 0.01,
            }
            solution["solvers"]["omega"] = {
                "solver": "PBiCGStab",
                "tolerance": 1e-8,
                "relTol": 0.01,
            }

        # Relaxation factors for steady state
        if "unsteady" not in desc:
            if is_transonic:
                solution["relaxationFactors"] = {
                    "fields": {"p": 0.3},
                    "equations": {"U": 0.5, "e": 0.5, "k": 0.5, "omega": 0.5},
                }
            else:
                solution["relaxationFactors"] = {
                    "fields": {"p": 0.3},
                    "equations": {"U": 0.7, "k": 0.5, "omega": 0.5},
                }

        return solution

    def _generate_openfoam_config(self) -> str:
        """Generate comprehensive OpenFOAM configuration report"""
        bc = self._get_bc_dict()
        schemes = self._get_fv_schemes()
        solution = self._get_fv_solution()

        return f"""# OpenFOAM Configuration

## Based on Case Description
> {self.case_description}

---

## Boundary Conditions (0/ directory)

### Velocity (U)
- **Inlet**: {bc['U']['inlet']}
- **Outlet**: {bc['U']['outlet']}
- **Wall**: {bc['U']['wall']}
- **Symmetry**: {bc['U']['symmetry']}

### Pressure (p)
- **Inlet**: {bc['p']['inlet']}
- **Outlet**: {bc['p']['outlet']}
- **Wall**: {bc['p']['wall']}

### Turbulence (k, omega)
- **k at inlet**: intensity = 0.5%
- **omega at inlet**: 400 m²/s³ (参考值)

---

## fvSchemes (system/ directory)

### Discretization
- ddtSchemes: {schemes['ddtSchemes']['default']}
- gradSchemes: {schemes['gradSchemes']['default']}
- divSchemes: {schemes['divSchemes'].get('default', schemes['divSchemes'].get('(div(phi,U))', 'none'))}

---

## fvSolution (system/ directory)

### Solvers
- p: {solution['solvers'].get('p', {}).get('solver', 'GAMG')}
- U: {solution['solvers'].get('U', {}).get('solver', 'PBiCGStab')}

### Relaxation Factors
{"Specified" if 'relaxationFactors' in solution else 'Not specified for transient'}
"""


class DomainExpert(CoordinatedRole):
    """
    Domain Expert - Aerospace CFD Specialist

    Provides deep domain knowledge for CFD simulation setup.
    Acts as the "physics brain" that understands how to set up
    simulations correctly based on geometric features.
    """

    name = "DomainExpert"
    profile = "Aerospace CFD Domain Expert"
    goal = "Provide physics knowledge to configure correct simulation setup"
    constraints = (
        "Base recommendations on established aerospace CFD best practices. "
        "Consider both accuracy and computational cost. "
        "Always validate against known physics."
    )

    def __init__(self, context: Optional[ConversationContext] = None):
        super().__init__(context)
        self.subscribe(MessageType.REQUIREMENT)
        self.subscribe(MessageType.SPEC)
        self._case_description = ""
        self._geometry_info = {}

    def _think(self, message: Message) -> bool:
        """Decide whether to act"""
        if message.msg_type == MessageType.REQUIREMENT:
            return True
        if message.msg_type == MessageType.SPEC:
            return True
        return False

    async def _act(self, message: Message) -> Optional[Message]:
        """Execute domain expert analysis"""
        if message.msg_type == MessageType.REQUIREMENT:
            # Extract case description and geometry info
            self._case_description = message.content
            return await self._provide_physics_recommendations()

        if message.msg_type == MessageType.SPEC:
            # Analyze semantic model from CAD parser
            return await self._analyze_geometry_semantics(message)

        return None

    async def _provide_physics_recommendations(self) -> Optional[Message]:
        """Provide physics parameter recommendations"""
        action = PhysicsRecommendationAction(
            case_description=self._case_description,
            geometry_info=self._geometry_info,
            context=self.context,
        )
        result = await action.run()
        result.send_to = "Architect"
        return result

    async def _analyze_geometry_semantics(self, spec_message: Message) -> Optional[Message]:
        """Analyze geometry semantics from CAD parser"""
        # Extract geometry info from message
        self._geometry_info = spec_message.instruct_content or {}

        # Perform airfoil analysis
        airfoil_action = AirfoilAnalysisAction(
            geometry_info=self._geometry_info,
            context=self.context,
        )
        airfoil_result = await airfoil_action.run()

        # Infer boundary conditions
        bc_action = BCInferenceAction(
            semantic_model=self._geometry_info,
            context=self.context,
        )
        bc_result = await bc_action.run()

        # Combine results
        combined = Message.create_message(
            content=f"# Domain Expert Analysis\n\n## Airfoil Analysis\n{airfoil_result.content}\n\n## Boundary Condition Inference\n{bc_result.content}",
            msg_type=MessageType.REPORT,
            sent_from="DomainExpert",
            cause_by="GeometrySemanticsAnalysis",
            instruct_content={
                "airfoil_analysis": airfoil_result.content,
                "bc_inference": bc_result.content,
            },
        )
        combined.send_to = "Architect"
        return combined

    def set_case_description(self, description: str):
        """Set the case description for analysis"""
        self._case_description = description

    def set_geometry_info(self, geometry_info: Dict):
        """Set geometry information from CAD parser"""
        self._geometry_info = geometry_info
