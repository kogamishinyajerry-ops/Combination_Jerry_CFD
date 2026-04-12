# Phase 6: Physical Subroutines Dispatch Integration
- [ ] Connect `POST /execute` to `AutopilotRunner`: Adapt the REST logic to instantiate `AutopilotRunner` and pass the mapped execution list to the OpenFOAM execution manager.
- [ ] Implement Postprocess Bridge: During execution loop, if an `ActionStep` demands `contour_plot` or numerical metrics extraction, route it specifically to the real `plots.py`/`service.py` within `services/postprocessor/` rather than sleeping.
- [ ] Render Live Diagnostics: Ensure any Crash Diagnostics (e.g. `simpleFoam` blowing up) are successfully packed into the `ExecutionResult` and relayed cleanly back to the Vector RAG Copilot UI.
