VERDICT: REVISE (specification, initial). Reviewed `.omp/artifacts/manual-climate-override-blueprint-r15-spec-r15.md` (294 lines) + ticket 02; evidence `.omp/plans/execution-state.json`, `review-runs.json`. Limits: digest not recomputed (no shell/hash tool); no local venv; HA key/selector facts from HA docs (web), not repo.

## Code Review Summary
Files 2 · Issues 11 + 3 LOW · CRITICAL 0 · HIGH 5 · MEDIUM 6

### Issues
1. [HIGH][contract] spec:113 AD-40 defines `L` twice (attribute-last values vs last-edit epoch) and nests `|` in R/C; golden render and ≤241 budget unprovable, mis-map corrupts baseline/diff. Fix: distinct keys, subfield delimiter, field/arity table.
2. [HIGH][deviation] spec:113,121 (AC20) vs design:82: hold-active becomes guard-written `input_boolean` although r14 says "derived" and "No input_boolean hold flag"; AD-40's "single helper added… hold-active" is ambiguous and only AD-41/46/47 are declared deviations. Consequence: stale/off boolean lets registered policy write during a hold. Fix: provision template sensor, or name the bound with write-failure/reconciliation + amend design:82/AC9.
3. [HIGH][error-path] spec:113: "mirror authoritative next run re-renders from helper reads" is impossible (no run memory; B/L/trajectory/S/R have no other source); stale mirror governs the next run despite "fail-safe, never silent drop". Fix: define episode-reset semantics and the named loss.
4. [HIGH][lifecycle] spec:130,141,142: T9 needs T10's pytest exit 0 "before T9 complete"; T10 is blockedBy T9 and RED needs the pre-T9 placeholder; T9 also expects oracles it may not author. Fix: AC18/19 evidence = T10 GREEN; T9 = files + loader inspection; record RED pre-step.
5. [HIGH][feasibility] spec:116,121,193 (also design:53,89): `max_runs` is not a Core key — `mode: queued` + `max:`. T9 writing it yields invalid YAML; writing `max:` fails AC20's literal inspection. Fix: `max: 50` / `max: 8`.
6. [MEDIUM][traceability] spec:130 vs 141 vs 280: projection/state give T9 [AC18,19,20,22]; prose adds "preserved" AC1/3/4/6/7/8/9/14; handoff 280 drops AC20 yet repeats that preserved list; no AC1-14 ownerTaskIds name T9. Fix: align 141/280 to projection or add T9 owners + evidence routing.
7. [MEDIUM][gap] spec:113 vs 114: AD-41's "restart baseline epoch"/"mirror episode epoch" exists in no mirror field/helper and the guard has no memory ⇒ r≤baseline exclusion unimplementable. Fix: add `RB=epoch`, or r14 wording "startup-scan slots never apply to the restarted episode".
8. [MEDIUM][feasibility] spec:119 AD-46: `object` selector accepts arbitrary YAML incl. list-of-mappings (code-editor), so per-entry literals are expressible — narrowing is a UI-form choice, not R17's "cannot express", needing owner acceptance (acceptance-change); "static-as-JSON-text" vs AC22/AC13 dynamic `request_parameter==on-minutes|0` has no variable/rendering contract ⇒ oracle undefined. Fix: object-selector entries or owner acceptance; specify action variables.
9. [MEDIUM][oracle] spec:191 vs 121: AC18 "exactly one climate entity input and one recalc script input" fails once register script + ~15 helper entity inputs exist ⇒ literal assertion fails/weakens. Fix: one climate entity, no live defaults, AD-48 inputs present.
10. [MEDIUM][oracle] AC19 S5 vs AC21/R8: "recalc calls <=1" passes a never-discharging guard against "exact recalc call counts". Fix: exactly one + correlation, or split deferred fixtures.
11. [MEDIUM][evidence] execution-state.json envelope vs spec:153: recorded writePaths end at T8/design docs; T9-T11 effects absent ⇒ dispatch preflight rejects. Fix: coordinator envelope amendment before dispatch.
LOW: AD-48 "every helper exactly one writer" false (release-request user+guard; recalc-result policy+guard; spec:121); AC19 S1 "no commit at t0+4s" specifies no run then ⇒ vacuous; guard-state/attribution/recalc-result/recirc-last-request lack min0/max255 (default max=100 truncation, CR3-N1 class); preserved AC9/design:61 ingestion-ack text contradicts AD-41.

### Open Questions
- LOW: object-selector/`max` semantics on Core 2026.12.0.dev0 not verified in-repo (docs-based).

### Positive Observations
- AD-42 decouples verdict latency from hold epochs; AD-41/46/47 name deviations rather than silently narrowing; AD-45 pins Core and bars plain-YAML proof; AC18-22 carry forbidden-call/call-count oracles; AD-46 enumerates OUT items.

### Recommendation
REQUEST CHANGES
