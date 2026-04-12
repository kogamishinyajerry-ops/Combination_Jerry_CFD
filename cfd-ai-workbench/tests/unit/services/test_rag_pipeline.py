import pytest
from services.nl_postprocess.instruction_parser import InstructionParser
from services.nl_postprocess.action_planner import ActionPlanner
from services.nl_postprocess.golden_procedures import load_golden_database
from services.postprocessor.case_structure_parser import CaseStructure

@pytest.fixture
def test_case_structure():
    return CaseStructure(
        case_path="/fake/case",
        case_name="fake_case",
        is_valid=True,
        latest_time="100",
        fields=[
            {"name": "p", "field_type": "scalar"},
            {"name": "U", "field_type": "vector"},
            {"name": "k", "field_type": "scalar"}
        ],
        patches=[
            {"name": "inlet", "patch_type": "patch"},
            {"name": "outlet", "patch_type": "patch"},
            {"name": "carBody", "patch_type": "wall"}
        ]
    )

def test_rag_pipeline_end_to_end(test_case_structure):
    """Test that a completely unstructured prompt maps to the Golden Procedure."""
    
    # 1. Warm up the ChromaDB with Golden Procedures
    load_golden_database()
    
    parser = InstructionParser()
    
    # Send a prompt that has very few rule-based matching keywords
    # This should yield a low confidence score in the rule-based parser and drop into RAG.
    instruction = parser.parse(
        "I need a complete setup for aerodynamic lift and drag for a vehicle",
        available_fields=test_case_structure.get_field_names(),
        available_patches=test_case_structure.get_patch_names()
    )
    
    # 2. Check if the RAG mapped it accurately
    assert instruction.intent == "golden_run"
    assert "p" in instruction.target_fields
    assert "U" in instruction.target_fields
    assert "carBody" in instruction.target_patches
    assert len(instruction.golden_steps) >= 3
    assert instruction.parse_confidence > 0.90
    
    # 3. Check if ActionPlanner creates the right ActionPlan
    planner = ActionPlanner()
    plan = planner.plan(instruction, test_case_structure)
    
    assert len(plan.steps) == len(instruction.golden_steps)
    assert plan.steps[0].step_type.value == instruction.golden_steps[0]
    assert plan.steps[0].fields == ["p", "U", "k"]
    assert plan.steps[0].patches == ["carBody", "inlet", "outlet"]
    # Confirm it prefixes the step_id
    assert plan.steps[0].step_id.startswith("gld_")
