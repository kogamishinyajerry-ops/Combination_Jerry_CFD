import pytest
import os
import tempfile
from services.nl_postprocess.similarity_engine import SimilarityEngine

def test_similarity_engine_upsert_and_retrieve():
    """Test that the engine can inject and retrieve a relevant golden procedure."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # 1. Init engine in temporary directory
        engine = SimilarityEngine(db_dir=tmpdir, collection_name="test_golden")
        
        # 2. Inject some dummy golden procedures
        engine.inject_golden_procedure(
            doc_id="proc_1",
            document_text="Run simpleFoam to solve external aerodynamic flow over a vehicle.",
            metadata={"tool": "simpleFoam", "type": "external_aero"}
        )
        
        engine.inject_golden_procedure(
            doc_id="proc_2",
            document_text="Create a high-quality hex mesh using blockMesh and snappyHexMesh for internal pipe flow.",
            metadata={"tool": "snappyHexMesh", "type": "internal_mesh"}
        )
        
        engine.inject_golden_procedure(
            doc_id="proc_3",
            document_text="Post-process slice contours of temperature using ParaView for thermal cooling analysis.",
            metadata={"tool": "paraview", "type": "thermal_post"}
        )
        
        # 3. Query something related to aerodynamics
        matches = engine.retrieve_similar("I need to simulate air passing over a car body", top_k=2)
        
        # Assertions
        assert len(matches) == 2
        # The best match should be proc_1
        assert matches[0]["id"] == "proc_1"
        assert matches[0]["metadata"]["tool"] == "simpleFoam"
        
        # 4. Query something related to meshing
        matches_mesh = engine.retrieve_similar("Generate a mesh for a duct", top_k=1)
        assert len(matches_mesh) == 1
        assert matches_mesh[0]["id"] == "proc_2"

def test_similarity_engine_empty_db():
    """Test graceful handling of an empty collection."""
    with tempfile.TemporaryDirectory() as tmpdir:
        engine = SimilarityEngine(db_dir=tmpdir, collection_name="test_empty")
        matches = engine.retrieve_similar("Any match?", top_k=5)
        assert matches == []
