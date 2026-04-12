# CFD-SubPhase 1: OpenFOAM Async Piping [Isolated Boundary]
- [ ] Implement local OpenFOAM sub-process invocation in AutopilotRunner: Ensure `blockMesh`, `snappyHexMesh`, and `simpleFoam` binaries can be piped from python stdout without locking the thread.
- [ ] Pipe unstructured OpenFOAM stdout to LLMParser for real-time crash detection: Extract key divergence signals (e.g. bounding box fail, mesh fail, Continuity error).
- [ ] Connect output data structure to Workbench Reporting Module: Capture final converged results into the `ExecutionResult` struct.
