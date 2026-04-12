# Phase 4: Copilot Action API & Execution Loop Integration
- [ ] Expose NLP Pipeline endpoint: Draft `POST /api/v1/copilot/instruct` in `apps/api/routes/copilot.py` to accept raw text and return a structured `ActionPlan` utilizing the `instruction_parser` and `action_planner`.
- [ ] Connect ActionPlan to execution engine: Link the generated `ActionPlan` to the `AutopilotRunner` to physically trigger OpenFOAM or generating charts based on the `golden_run` steps.
- [ ] Mock Frontend testing hook: Verify that the `web/copilot/app.js` can successfully hit the new endpoint and render the returned Action Steps dynamically without crashing.
