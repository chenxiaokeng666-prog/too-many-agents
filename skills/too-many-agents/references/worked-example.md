# Worked Input/Output Example — `clinical-launch`

## Input Objective

> "Verify AUROC claims in `bench_v2`, patch the parser bug inside an isolated workspace with real `pytest` proof, and draft a launch post grounded strictly in verified receipts."

## Step-by-Step Engine Behavior

1. **Pre-Execution Counterfactual Simulation (`Pearl do()`):**
   - Baseline (`patch-code -> codex`): `success_probability = 0.89`, `p95_cost = $0.24`, `p95_seconds = 55s`.
   - Intervention (`do(patch-code = ollama)`): `success_probability = 0.52`, `p95_cost = $0.13`, zero cloud egress for code edits.
2. **Security Gates Enforced Deterministically:**
   - **CaMeL IFC (`R02`):** Blocks an `INTERNAL` benchmark cohort artifact from flowing into a `PUBLIC` social draft (`PermissionError`).
   - **Attenuated Capability Token:** Rejects a child agent attempting to widen `scopes in read_web` to `code.edit`.
   - **Runtime Wait-For Graph:** Rejects circular `lit-search -> patch-code -> lit-search` peer wait (`CycleDetectedError`).
   - **MCP Tool Pinning:** Quarantines an external `web_search` MCP tool whose description mutates mid-session (`QUARANTINED_RUG_PULL`).
3. **Neurosymbolic Conflict & Belief Revision:**
   - `perplexity` reports `+0.04 AUROC`; deterministic `py-repro` measures `+0.018 AUROC` (`12/12` tests passed).
   - Subjective Logic conflict $\kappa = 0.5714 > 0.25$ transitions the narrative claim to `CONTESTED`.
   - de Kleer ATMS invalidates `draft_social_v1` and `publish_v1` (`STALE`), while `draft_social_v2` grounded in `py-repro` stays supported.
4. **Human Approval & Scoped Export:**
   - Engine emits an MCP URL Mode Elicitation (`SEP-1036`) bound to the exact SHA-256 `ActionIntent` digest.
   - Exporting `project.jsonld` with `PUBLIC` clearance replaces `INTERNAL` and `RESTRICTED` artifacts with opaque `RedactedStub` entries while keeping the graph digest verifiable.
