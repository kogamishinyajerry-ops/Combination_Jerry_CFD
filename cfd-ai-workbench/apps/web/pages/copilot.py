import streamlit as st
import requests
import json
from datetime import datetime

# API Configuration
API_BASE = st.session_state.get("API_BASE", "http://localhost:8000")
COPILOT_API = f"{API_BASE}/api/v1/copilot"

st.set_page_config(page_title="CFD Copilot Draft Review", page_icon="🤖", layout="wide")

st.title("🤖 CFD Copilot - Report Draft Review")
st.markdown("Review machine-generated draft, apply corrections, and promote standard templates.")

# Simulate initialization (Fetching ExecutionResult and ReportSpec would normally come from the backend)
# For demo purposes, we will mock the "Assemble Draft" request with dummy payloads if none exist.
if "current_draft" not in st.session_state:
    st.session_state.current_draft = None

col_nav1, col_nav2 = st.columns(2)
with col_nav1:
    if st.button("Generate Draft from Latest Simulation", type="primary"):
        with st.spinner("Assembling draft via LLM & Rule engines..."):
            # Mock data for demonstration payload
            # Real execution result would be passed here
            st.info("Assemble API Endpoint would be hit here. Currently mocking local draft for MVP UI demonstration.")
            st.session_state.current_draft = {
                "report_spec_id": "draft_spec_1",
                "case_id": "demo_case",
                "title": "CFD Analysis Report — demo_case",
                "status": "ASSEMBLED",
                "sections": [
                    {
                        "section_id": "residuals",
                        "section_type": "convergence",
                        "title": "Convergence Analysis",
                        "explanation_text": "Residuals converged successfully after 500 iterations.",
                        "charts": [
                            {
                                "chart_id": "residual_plot",
                                "chart_type": "line",
                                "title": "Final Residuals",
                                "rendered": True,
                                "explanation_text": "[LLM Generated] Residuals indicate stable convergence."
                            }
                        ],
                        "tables": []
                    }
                ]
            }

with col_nav2:
    if st.button("Reset Draft"):
        st.session_state.current_draft = None

st.divider()

if st.session_state.current_draft:
    draft = st.session_state.current_draft
    st.header(draft["title"])
    st.caption(f"Status: {draft['status']} | Case: {draft['case_id']}")
    
    # We will mutable track corrections in session state
    if "edited_draft" not in st.session_state:
        import copy
        st.session_state.edited_draft = copy.deepcopy(draft)
        
    edited = st.session_state.edited_draft
    
    st.subheader("Report Sections")
    
    for i, sec in enumerate(edited["sections"]):
        with st.expander(f"Section {i+1}: {sec['title']}", expanded=True):
            # Section text 
            sec["explanation_text"] = st.text_area(
                "Section Explanation", 
                value=sec["explanation_text"],
                key=f"sec_{i}_text"
            )
            
            for j, chart in enumerate(sec.get("charts", [])):
                st.markdown(f"**Chart: {chart['title']}**")
                # Chart explanation
                chart["explanation_text"] = st.text_area(
                    "Chart Explanation", 
                    value=chart["explanation_text"],
                    key=f"chart_{i}_{j}_text"
                )

    st.divider()
    if st.button("Submit Corrections & Gate Evaluation", type="primary", use_container_width=True):
        st.info("Submitting differences to CorrectionCapture Engine & triggering Gate G4...")
        # Imagine hitting COPILOT_API/corrections
        # Simulate response
        st.success("✅ Correction Capture Complete.")
        
        st.subheader("Correction Results (Gate G4)")
        st.json({
            "total_corrections": 2,
            "gate_passed": True,
            "promotion_candidates": [
                {
                    "correction_type": "REPORT_EXPLANATION",
                    "human_rationale": "Improved convergence terminology.",
                    "scope": "FAMILY"
                }
            ]
        })
        
        st.button("Promote to Standard Template")
else:
    st.info("No draft assembled yet. Click 'Generate Draft' to start the Copilot Teach Loop.")
