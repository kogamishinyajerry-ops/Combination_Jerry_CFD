# Phase 3: OpenFOAM Execution Hook Integration
- [ ] Implement local OpenFOAM sub-process invocation in AutopilotRunner: Ensure `blockMesh`, `snappyHexMesh`, and `simpleFoam` binaries can be piped from python stdout without locking the thread.
- [ ] Pipe unstructured OpenFOAM stdout to LLMParser for real-time crash detection: Extract key divergence signals (e.g. bounding box fail, mesh fail, Continuity error).
- [ ] Connect output data structure to Workbench Reporting Module: Capture final converged results into the `ExecutionResult` struct.

# Phase 4: Analogical Reasoning Core (GSD-3 Prep)
- [ ] Define the Analogical Similarity matching heuristic: Draft `SimilarityEngine` to compare an unknown `Task` prompt against the Golden Set embeddings.
- [ ] Setup ChronaDB retrieval endpoint for Phase 4: Prepare the RAG context pipeline so that the matched Golden Procedure is fetched during the planning stage.
