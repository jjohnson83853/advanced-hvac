### Verdict
REVISE

Spec ID: manual-climate-override-blueprint-r19
Revision: r19
Findings by ID: C1

**C1 — MAJOR: T10's mandatory RED precedes its permitted execution.**
Source: candidate lines 198, 201, 214, 341. T10 is blocked by completed T9, but must author and execute permanent tests against the placeholder before T9's deliverable lands. T9 cannot author those tests, and the release sequence explicitly runs T9 first. Following the dependency graph therefore makes the required RED evidence unobtainable without bypassing dependencies or retrospectively altering delivered production files.

**Amendment:** Authorize T10's test-authoring/RED phase before T9 implementation and its GREEN phase after T9; reconcile the task projection, evidence routing and release ordering. Preserve the same regression tests and acceptance contracts. Confidence: high.

This is an adjacent task-ordering defect related to CR-H4, not reopening its repaired T9 completion gate.

**Verified closures:** CR-G2-R1 closed (demand fan default vs safety no-default treated-active consistent AD-46/AC6/AC22). CR-G1-R1 closed (selector registry wording matches Core inspection; no script selector). Ticket correspondence and AC/task ownership symmetric.
