import logging
from .similarity_engine import SimilarityEngine
from .schemas import ActionStepType

logger = logging.getLogger(__name__)

GOLDEN_PROCEDURES = [
    {
        "doc_id": "gp_aero_drag",
        "description": "CFD External Aerodynamic analysis focusing on vehicle or aircraft lift and drag. "
                       "Evaluating turbulent kinetic energy, pressure on geometry, streamline generation, and wind tunnel drag comparison.",
        "metadata": {
            "intent": "golden_run",
            "procedure_name": "Aerodynamic Analysis",
            "suggested_fields": ["p", "U", "k"],
            "suggested_patches": ["carBody", "inlet", "outlet", "wing", "aerofoil"],
            "requires_mesh_tuning": False,
            "steps": [
                {"step_type": ActionStepType.CONTOUR_PLOT, "field": "p", "desc": "Pressure distribution on body"},
                {"step_type": ActionStepType.STREAMLINES, "field": "U", "desc": "Velocity streamlines over geometry"},
                {"step_type": ActionStepType.FIELD_STATS, "field": "p", "desc": "Extract global lift and drag coefficients"}
            ]
        }
    },
    {
        "doc_id": "gp_thermal_cooling",
        "description": "Internal thermal cooling and heat transfer CFD analysis. "
                       "Looking at heat flux, room cooling efficiency, temperature distribution, heat sinks, and HVAC flow.",
        "metadata": {
            "intent": "golden_run",
            "procedure_name": "Thermal Cooling Analysis",
            "suggested_fields": ["T", "U"],
            "suggested_patches": ["inlet", "heatSource", "walls"],
            "requires_mesh_tuning": False,
            "steps": [
                {"step_type": ActionStepType.CONTOUR_PLOT, "field": "T", "desc": "Temperature slice through domain"},
                {"step_type": ActionStepType.VECTOR_PLOT, "field": "U", "desc": "Velocity vectors to observe natural/forced convection"},
                {"step_type": ActionStepType.EXPLANATION, "field": "T", "desc": "Assess overheating at heat sources"}
            ]
        }
    },
    {
        "doc_id": "gp_hex_meshing",
        "description": "High quality hex-dominant automatic meshing preparation. "
                       "Generating refinement regions, setting castellated mesh properties with snappyHexMesh, snapping to surfaces, and checking mesh non-orthogonality.",
        "metadata": {
            "intent": "golden_run",
            "procedure_name": "High-Quality Hex Meshing",
            "suggested_fields": [],
            "suggested_patches": [],
            "requires_mesh_tuning": True,
            "steps": [
                {"step_type": ActionStepType.EXPLANATION, "field": "", "desc": "Run blockMesh to create base background mesh"},
                {"step_type": ActionStepType.EXPLANATION, "field": "", "desc": "Run snappyHexMesh for refinement, snapping, and layer addition"},
                {"step_type": ActionStepType.RESIDUAL_PLOT, "field": "", "desc": "Check Mesh Quality Metrics"} # Placeholder mapping
            ]
        }
    }
]

def load_golden_database(engine: SimilarityEngine = None) -> SimilarityEngine:
    """Populates the ChromaDB Similarity Engine with the standard Golden Procedures if not present."""
    if engine is None:
        engine = SimilarityEngine()
        
    for gp in GOLDEN_PROCEDURES:
        # Check if already exists? upsert handles this internally
        # we serialize steps to string inside metadata if Chroma complains, but dicts in metadata 
        # usually need to be flattened for ChromaDB. Let's flatten the steps into a string.
        import json
        flat_metadata = {
            "intent": gp["metadata"]["intent"],
            "procedure_name": gp["metadata"]["procedure_name"],
            "suggested_fields": ",".join(gp["metadata"]["suggested_fields"]),
            "suggested_patches": ",".join(gp["metadata"]["suggested_patches"]),
            "requires_mesh_tuning": str(gp["metadata"]["requires_mesh_tuning"]),
            "steps_json": json.dumps([s["step_type"] for s in gp["metadata"]["steps"]])
        }
        
        engine.inject_golden_procedure(
            doc_id=gp["doc_id"],
            document_text=gp["description"],
            metadata=flat_metadata
        )
        
    logger.info("Golden procedures securely loaded into Retrieval engine.")
    return engine
