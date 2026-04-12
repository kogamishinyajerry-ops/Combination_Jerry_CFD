# Phase 3: Analogical Reasoning Integration (GSD-3) [Isolated Boundary]
- [ ] Connect SimilarityEngine to the Business Graph: Modify `llm_parser.py` or `action_planner.py` to route unrecognized intents through `SimilarityEngine.retrieve_similar()` before falling back to native LLM generation.
- [ ] Inject 3 core Golden Procedures into the persistent database upon initialization to serve as the baseline library.
- [ ] Verify the Business Logic E2E: Ensure a natural language instruction successfully hits the RAG layer and influences the generated `ActionPlan`.
