## Code Review Summary
Candidate manual-climate-override-repair-r5, revision r5. Specification mode, repair pass. Inputs: S (sha256 e5d1d58c… supplied, not recomputed) + ticket 01. Read-only; no lint/runtime. S = `.omp/artifacts/manual-climate-override-repair-r4-spec-r5.md`.

### Dispositions
- N1 NOT CLOSED → CR3-N1 (HIGH). Medium redesign and math sound; the helper length configuration they depend on is unstated.
- N2 CLOSED — S:63/67/69: script sole filler, guard sole acker, startup scan, TTL from script stamp, memory-only ingested store.
- N3 CLOSED for the stated path — S:45/49/98, OT8c S:162; full-key safety intent stripped, consumed, attribution-excluded. Narrow residual CR3-N3.
- N4 CLOSED — S:114-116: dedicated probe helper, no-slot script ping, protected helpers read-only.
- N5 CLOSED — S:43, OT11 S:168: diff-set-only None block, no-baseline establishment.
- N6 CLOSED — S:130-131, OT10 S:164: startup-release event, unique id, renewal exempt from dedup.
- N7 CLOSED — S:88-90: recalc_action/recalc-result, correlation, timeout, stale discard, guard-owned retry.
- N8 CLOSED — S:118: never-dropped claim withdrawn, periodic recovery stated; boundary gap CR3-N2.
- N9 CLOSED — S:71: derived hold-active sole interface, register-first, race outcome bounded.
- N10 CLOSED — S:102-103: suppressed-edit per-attribute baseline resync.
- N11 CLOSED — S:108-109: date+time mandate, state-gated epoch sentinel, probe error; time-only helpers are constructible (Core `input_datetime/__init__.py:39-56`).
- seq1 H1/H3/H5/H6/H4-medium/M1-M5/L1-L3: preserved; no regression found across S:45/49/69/71/75-90/96-131.

### New findings
**[CR3-N1][HIGH][contract] Helper length limits unstated; N1 budget unrealizable.** S:63/65/106/114. Core `const.py:61` caps state at 255, but `input_text/__init__.py:43` defaults `max=100`; `entity.py:104-113` logs a warning and returns **without storing** over-length values (no exception), and only `editable` is exposed (`entity.py:73-76`). The 157-char slot and ~181-char snapshot budgets exceed 100: a 101-200-char registration passes the script cap but silently fails to fill, and the writer cannot detect it; snapshot loss also defeats startup (k,r) dedup. Fix: mandate `min=0`/`max=255` on slots, snapshot and probe helper in YAML, UI and the name-and-default table; read back after script fill and snapshot write.

**[CR3-N2][MEDIUM][lifecycle] Periodic recovery omits the droppable classification sources.** S:118 vs S:122-126: dropped runs are admitted and "state-based signals are recovered", but the periodic check re-reads only safety, occupancy, release-request, deadlines and recalc. A dropped climate diff is never re-diffed against baseline (the coalesce sentence covers only already-queued runs); a dropped slot trigger leaves an un-acked registration un-ingested until restart. Fix: add baseline re-diff of qualifying attributes and an un-acked slot scan to the periodic check.

**[CR3-N3][MEDIUM][contract] A declared key that does not change makes a registered intent ineligible, so the write arms.** S:49-50/67: rules 0-1 require the settled diff set to equal the declared key set; a writer declaring an attribute it writes but whose value is unchanged (routine for a range write whose other bound already matches) fails eligibility. A safety-only partial write then falls to rule 4 with the fallback first-diff time (landing+120) and arms — the N3 invariant in narrower form — while S:49 calls it "the documented unregistered-safety limitation" although the intent was registered. Fix: make the exact-subset declaration an explicit writer obligation (including the recalc script's own registration), tolerate declared keys at baseline, correct the wording.

**[CR3-N4][MEDIUM][lifecycle] Held + new provisional episode and the released path are underspecified.** S:75-77/81/88, OT4 S:156, OT7 S:159: state is one scalar, yet OT4/OT7 require a standing committed deadline plus a new episode. Expiry detection is gated "while held", so a committed deadline expiring during the second episode creates no release obligation; the post-stand-down state, and the result-ok "becomes released" path while the discharge's own climate write has opened a provisional, are undefined. Fix: state coexistence (provisional plus future committed), keep expiry reconciliation active during an open episode, define the stand-down/result target state, add an oracle for a manual edit joining a discharge episode.

**[CR3-N5][MEDIUM][correctness] A user edit landing on a pending intent's expected value is falsely labeled policy.** S:50, limits S:144: ingestion-before-episode, first episode, exact equal values and a clean trajectory are all satisfied, so protection stands down, contrary to R3 "ambiguous must not be ignored" and the "never falsely-policy" register claim. Fix: name this coincidence in the limitations/attribution contract or require corroborating evidence.

**[CR3-N6][LOW][spec] Disabled demand entry has no role in the all-off predicate.** S:122/126: "every demand entry in its explicit off-state" is undefined for a probe-disabled entry, so 0 may never issue. Fix: treat a disabled demand entry as unknown (never confirms all-off), mirroring safety.

### Positive observations
N2's fill/ack/startup ownership protocol is coherent and consume-once; rule 0 plus attribution exclusion closes the stated N3 path; N4/N6/N7/N11 are concrete with oracles; observability and fail-safe labeling remain complete.

### Limits
No lint/test/runtime; supplied digest not recomputed; Core re-read only for `input_text`/`input_datetime`; blueprint render and script burst behavior unverified.

### Recommendation
REQUEST CHANGES