"""
CAD + Simulation Integrator

Takes a STEP/IGES file and case description, returns:
- Semantic model of the geometry
- Boundary conditions inferred from geometry
- Physics recommendations
- OpenFOAM configuration dictionaries
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import logging
import sys
from pathlib import Path

# Add project root to path for imports
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from services.cad_semantic_parser import CADSemanticParser
from core.agents.roles.domain_expert import (
    BCInferenceAction,
    PhysicsRecommendationAction,
    OpenFOAMConfigAction,
)

logger = logging.getLogger(__name__)


@dataclass
class BoundaryConditionRegion:
    """A boundary condition region on the geometry"""
    name: str
    bc_type: str  # "velocity-inlet", "pressure-outlet", "no-slip wall", "symmetry"
    face_count: int
    properties: Dict[str, Any] = field(default_factory=dict)


@dataclass
class OpenFOAMConfig:
    """Generated OpenFOAM configuration"""
    boundary_conditions: Dict[str, Any]
    fv_schemes: Dict[str, Any]
    fv_solution: Dict[str, Any]


@dataclass
class IntegrationResult:
    """Result of CAD + Simulation integration"""
    success: bool
    geometry_type: str
    naca_designation: Optional[str]
    chord_length: float
    thickness_ratio: float
    camber_ratio: float
    symmetry_plane: Optional[str]
    boundary_conditions: List[BoundaryConditionRegion]
    turbulence_model: str
    solver: str
    mesh_strategy: str
    openfoam_config: OpenFOAMConfig
    confidence: float
    error_message: Optional[str] = None


class CADSimIntegrator:
    """
    Integrates CAD parsing with physics inference for automated CFD setup.

    This is the main entry point for the CAD + Simulation Deep Understanding system.
    """

    def __init__(self):
        self.parser = CADSemanticParser()

    def analyze(
        self,
        cad_file: str,
        case_description: str,
        velocity: float = 50.0,
        mach_number: float = 0.0,
        chord_length: Optional[float] = None,
    ) -> IntegrationResult:
        """
        Analyze CAD file and generate physics recommendations.

        Args:
            cad_file: Path to STEP/IGES file
            case_description: Description of the simulation case
            velocity: Freestream velocity in m/s
            mach_number: Freestream Mach number
            chord_length: Chord length in meters (auto-detected if not provided)

        Returns:
            IntegrationResult with complete analysis and recommendations
        """
        try:
            # Step 1: Parse CAD geometry
            logger.info(f"Parsing CAD file: {cad_file}")
            model = self.parser.load_file(cad_file)

            # Step 2: Extract geometry parameters
            chord = chord_length or (model.airfoil.chord_length if model.airfoil else 1.0)
            thickness_ratio = (
                model.airfoil.max_thickness_ratio if model.airfoil else 0.12
            )
            camber_ratio = (
                model.airfoil.max_camber_ratio if model.airfoil else 0.0
            )

            # Step 3: Infer boundary conditions
            logger.info("Inferring boundary conditions...")
            bc_action = BCInferenceAction(
                semantic_model={
                    "identified_features": model.identified_features,
                    "symmetry_plane": model.symmetry_plane,
                },
                topology=model.topology,
                chord_length=chord,
            )
            bc_mapping, _ = bc_action._infer_bc()

            # Convert BC mapping to BoundaryConditionRegion objects
            bc_regions = []
            for name, config in bc_mapping.items():
                if isinstance(config, dict):
                    bc_regions.append(
                        BoundaryConditionRegion(
                            name=name,
                            bc_type=config.get("type", "unknown"),
                            face_count=config.get("faces", 0),
                            properties={k: v for k, v in config.items() if k != "faces"},
                        )
                    )
                else:
                    bc_regions.append(
                        BoundaryConditionRegion(
                            name=name,
                            bc_type=config,
                            face_count=0,
                        )
                    )

            # Step 4: Generate physics recommendations
            logger.info("Generating physics recommendations...")
            physics_action = PhysicsRecommendationAction(
                case_description=case_description,
                geometry_info={
                    "chord_length": chord,
                    "thickness_ratio": thickness_ratio,
                    "camber_ratio": camber_ratio,
                },
            )
            turb_model = physics_action._recommend_turbulence_model()
            solver = physics_action._recommend_solver()
            mesh_strategy = physics_action._recommend_mesh_strategy()

            # Step 5: Generate OpenFOAM configuration
            logger.info("Generating OpenFOAM configuration...")
            foam_action = OpenFOAMConfigAction(
                case_description=case_description,
                geometry_info={"chord_length": chord},
                chord_length=chord,
                velocity=velocity,
                mach_number=mach_number,
            )
            foam_bc = foam_action._get_bc_dict()
            foam_schemes = foam_action._get_fv_schemes()
            foam_solution = foam_action._get_fv_solution()

            foam_config = OpenFOAMConfig(
                boundary_conditions=foam_bc,
                fv_schemes=foam_schemes,
                fv_solution=foam_solution,
            )

            # Step 6: Build result
            result = IntegrationResult(
                success=True,
                geometry_type=model.geometry_type,
                naca_designation=(
                    model.airfoil.naca_designation if model.airfoil else None
                ),
                chord_length=chord,
                thickness_ratio=thickness_ratio,
                camber_ratio=camber_ratio,
                symmetry_plane=model.symmetry_plane,
                boundary_conditions=bc_regions,
                turbulence_model=turb_model,
                solver=solver,
                mesh_strategy=mesh_strategy,
                openfoam_config=foam_config,
                confidence=model.confidence,
            )

            logger.info(f"Analysis complete. Geometry type: {model.geometry_type}")
            return result

        except Exception as e:
            logger.error(f"Integration failed: {e}")
            return IntegrationResult(
                success=False,
                geometry_type="unknown",
                naca_designation=None,
                chord_length=0.0,
                thickness_ratio=0.0,
                camber_ratio=0.0,
                symmetry_plane=None,
                boundary_conditions=[],
                turbulence_model="",
                solver="",
                mesh_strategy="",
                openfoam_config=OpenFOAMConfig(
                    boundary_conditions={},
                    fv_schemes={},
                    fv_solution={},
                ),
                confidence=0.0,
                error_message=str(e),
            )

    def analyze_from_cad_model(
        self,
        cad_model: Any,
        case_description: str,
        velocity: float = 50.0,
        mach_number: float = 0.0,
    ) -> IntegrationResult:
        """
        Analyze from an already-loaded CAD model.

        Args:
            cad_model: SemanticModel from CADSemanticParser
            case_description: Description of the simulation case
            velocity: Freestream velocity in m/s
            mach_number: Freestream Mach number

        Returns:
            IntegrationResult with complete analysis and recommendations
        """
        try:
            chord = cad_model.airfoil.chord_length if cad_model.airfoil else 1.0
            thickness_ratio = (
                cad_model.airfoil.max_thickness_ratio if cad_model.airfoil else 0.12
            )
            camber_ratio = (
                cad_model.airfoil.max_camber_ratio if cad_model.airfoil else 0.0
            )

            # Infer boundary conditions
            bc_action = BCInferenceAction(
                semantic_model={
                    "identified_features": cad_model.identified_features,
                    "symmetry_plane": cad_model.symmetry_plane,
                },
                topology=cad_model.topology,
                chord_length=chord,
            )
            bc_mapping, _ = bc_action._infer_bc()

            bc_regions = []
            for name, config in bc_mapping.items():
                if isinstance(config, dict):
                    bc_regions.append(
                        BoundaryConditionRegion(
                            name=name,
                            bc_type=config.get("type", "unknown"),
                            face_count=config.get("faces", 0),
                            properties={k: v for k, v in config.items() if k != "faces"},
                        )
                    )

            # Physics recommendations
            physics_action = PhysicsRecommendationAction(
                case_description=case_description,
                geometry_info={
                    "chord_length": chord,
                    "thickness_ratio": thickness_ratio,
                    "camber_ratio": camber_ratio,
                },
            )
            turb_model = physics_action._recommend_turbulence_model()
            solver = physics_action._recommend_solver()
            mesh_strategy = physics_action._recommend_mesh_strategy()

            # OpenFOAM config
            foam_action = OpenFOAMConfigAction(
                case_description=case_description,
                geometry_info={"chord_length": chord},
                chord_length=chord,
                velocity=velocity,
                mach_number=mach_number,
            )
            foam_config = OpenFOAMConfig(
                boundary_conditions=foam_action._get_bc_dict(),
                fv_schemes=foam_action._get_fv_schemes(),
                fv_solution=foam_action._get_fv_solution(),
            )

            return IntegrationResult(
                success=True,
                geometry_type=cad_model.geometry_type,
                naca_designation=(
                    cad_model.airfoil.naca_designation if cad_model.airfoil else None
                ),
                chord_length=chord,
                thickness_ratio=thickness_ratio,
                camber_ratio=camber_ratio,
                symmetry_plane=cad_model.symmetry_plane,
                boundary_conditions=bc_regions,
                turbulence_model=turb_model,
                solver=solver,
                mesh_strategy=mesh_strategy,
                openfoam_config=foam_config,
                confidence=cad_model.confidence,
            )

        except Exception as e:
            logger.error(f"Analysis failed: {e}")
            return IntegrationResult(
                success=False,
                geometry_type="unknown",
                naca_designation=None,
                chord_length=0.0,
                thickness_ratio=0.0,
                camber_ratio=0.0,
                symmetry_plane=None,
                boundary_conditions=[],
                turbulence_model="",
                solver="",
                mesh_strategy="",
                openfoam_config=OpenFOAMConfig(
                    boundary_conditions={},
                    fv_schemes={},
                    fv_solution={},
                ),
                confidence=0.0,
                error_message=str(e),
            )
