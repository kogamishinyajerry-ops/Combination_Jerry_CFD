# Phase 8: Postprocess Report Pipeline Integration
- [ ] Wire execution results from `/execute` into `TeachLoopService.run_teach_cycle()` to auto-assemble report drafts with gate evaluation (G2-P1, G3-P1).
- [ ] Create `POST /api/v1/copilot/auto-report` endpoint that accepts an `ExecutionResult` and returns a fully assembled `TeachCycleResult` with gate verdicts and draft sections.
- [ ] Connect the frontend "Assemble Draft" button to the real `/auto-report` endpoint, replacing the current dead `/teach-cycle` call.
- [ ] Render gate results (G2-G4) as colored cards in the Gates tab with pass/fail indicators sourced from the real GateEngine.
