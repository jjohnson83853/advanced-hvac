# Manual climate override guard — assembled design note

> Scope and status. This is an assembled design note (ticket 01 deliverable D),
> **non-normative assembly**: the normative contract is the canonical spec
> `.omp/plans/manual-climate-override-spec-r1.md`, revision r14, sha256
> 1ede1240505b372dd970cd02d18ac683ff8d85ef0af465d9675c3b8df173afa1, feature
> `manual-climate-override`. The six (seven-file) fragments under
> `docs/manual-climate-override-design/sections/` are non-normative exposition
> only; this assembly originates no semantics and rewrites none — fragments are
> reproduced verbatim in the order classification-and-registration,
> lifecycle-release-safety, vacancy-helpers-ui, recirculation,
> units-and-limitations, test-matrix, observability, joined only by the
> separators and the rationale/traceability/exclusion audit sections below.
> No implementation, deployment, live entity inventory, or physical-device
> proof is claimed anywhere in this note (exclusion X / R16 / AC16). Test-matrix
> scenarios are future scenarios, none executed.

---


---

# Classification and registration — non-normative exposition

> Scope and status. This fragment is non-normative exposition only. It
> restates, in explanatory form, planner-owned semantics in the canonical
> spec `manual-climate-override` revision r14, design sections
> "Generic instance inputs", "Classification: verdict unit, provisional
> then settled" and "Write-registration contract", and acceptance
> AC1, AC2, AC3, AC5 (ticket 01). It originates no semantics, widens none,
> and contradicts none; where wording here and the spec differ, the spec
> governs. It describes no implementation, no deployment, no live
> inventory and makes no physical-device or runtime proof claim
> (R16 / AC16). All terms below are spec terms cited by their anchors.

## 1. Generic inputs and qualifying attributes (AC1, AC2)

Per the spec's "Generic instance inputs" (R1): one climate entity per
instance and one policy recalculation script entity (`recalc_action`)
are required; occupancy (optional), ordered safety entries, hold
minutes (default 120), settle window (default 10 s, configurable
5–120), recirculation inputs and writer registrations are generic
configuration inputs. No live inventory and no assumed entity besides
the configured climate are prerequisites.

Qualifying attributes are setpoint temperature, `target_temp_low`,
`target_temp_high` and `hvac_mode`. Non-qualifying alone:
`fan_mode`, `current_temperature`, `preset` alone, and availability
transitions. A simultaneous fan+setpoint change qualifies on its
setpoint part (R2 / AC2).

## 2. Verdict unit and the episode diff set (CR-M4, AC2)

The verdict unit is one candidate episode: from the first qualifying
diff against the current known-valid baseline to settle (no further
qualifying diff for the settle window) or earlier cancellation. The
episode diff set is the set of qualifying attributes whose settled
value differs from the episode-start baseline. Every verdict, intent
match and snapshot comparison is evaluated once at settle over the
full diff set, never per event or on a partial observation.

Trajectory (used by rules 0/1 below) means the per-attribute
observation history inside the episode: a trajectory is clean for a
judged key when every observation of that attribute is baseline or
expected, with no foreign intermediate value.

## 3. None handling: baseline B, last valid L, avail (CR2-N5, C1, AC2)

Per attribute the guard tracks baseline `B` (a valid value, or
no-baseline when the attribute was `None` at baseline establishment),
the current value, the last-observed valid value `L`, and an
availability flag `avail` — true iff the latest observation was valid,
false while currently `None`. Availability is retained separately
from `L`: `L` survives a `None` interval unchanged; `avail` does not.
To/from `None` is never itself a diff.

Settle is blocked only while an attribute in the current diff set
(its `L` differed from `B` when it went `None`) has `avail=false`:
provisional protection stands, the settle timer does not run, and a
blocked settle never commits. An attribute never in the diff set
(value `= B`, or no-baseline still `None`) becoming or staying `None`
neither blocks, resets nor enters the diff set — e.g. `target_temp_low`
being `None` in heat mode never blocks a temperature episode. A
no-baseline attribute's first valid value establishes `B`
(`B = L = returned`, `avail=true`): not a diff, no diff-set entry, no
timer reset, even mid-episode; later changes diff against that `B`.
At settle, valid settled attributes take a new baseline; `None`
attributes keep prior `B`/no-baseline and `avail=false`.

### C1 recovery precedence

One transition function serves event-driven and periodic discovery,
applied per attribute observation in this order:

1. RECOVERY — `avail=false` → valid for an attribute currently in the
   diff set (pre-`None` `L` differed from `B`): bypasses the
   unseen-only/duplicate filter even when the returned value `== L`.
   Restarts the settle timer from the recovery observation time;
   re-enters/stays in the diff set iff returned `!= B`, exits iff
   returned `== B`. `last-edit`/attribution candidate unchanged iff
   returned `== L` (recovery alone mints no new candidate edit); if
   returned `!= L` it is additionally an unseen candidate change
   (`last-edit` = observation time). Updates `L`, sets `avail=true`.
2. UNSEEN — `avail` already true (or a non-diff-set return) and
   current valid `!= L`: opens/joins the episode, `last-edit` =
   observation time, resets settle once; baseline comparison decides
   diff-set membership.
3. DUPLICATE — `avail=true` and current valid `== L`: never updates
   `last-edit`, never resets settle, even if `!= B` and already in the
   diff set. A non-diff-set recovery with returned `== L` is a
   duplicate/no-op and does not reset settle of another attribute's
   episode. Periodic ticks while an attribute remains `None`:
   no restart, no commit, no `last-edit` change.

## 4. Provisional vs committed, attribution time (CR-H2, CR2-N3, AC3)

The first qualifying diff arms provisional protection immediately:
suppression applies, the settle timer starts, and the tentative
deadline lives only in memory as latest candidate edit + hold
minutes. It is never written to the committed helper — provisional
protection is never reported as a committed deadline. Only settled
manual-evidence/unattributed verdicts commit.

Commit writes `attribution time + hold minutes`. Attribution time is
the episode's last candidate edit excluding transitions attributable
to a pending ingested intent (key moving directly baseline/prior →
intent expected while pending, per key; a multi-key observation
updates attribution time if any changed key is not intent-attributable;
a foreign intermediate is never attributable). That exclusion applies
only to generation-corroborated pending intents (quadruple below);
wrong-generation or wrong-stamp confirms never exclude attribution.
Transitions of an uncorroborated matched intent are candidate edits
for attribution, so a coincident user edit to the expected value
attributes at its own edit time. With no non-attributable diff on a
commit verdict, attribution falls back to first-diff time with an
error log. Rule-0/1 stand-down discards the tentative deadline and
leaves any committed deadline byte-unchanged. Each further qualifying
diff resets the settle timer and tentatively extends; nothing
committed is written. A C1 recovery with returned `== L` resets the
settle timer without moving `last-edit`, so it can delay the verdict
but never extends the tentative instant beyond
`last-edit + hold` on that account.

## 5. Settled precedence: rule 0, rule 1, then rules 2–4 (AC3)

First match wins, evaluated once at settle over the full
safety-reduced diff set.

**Rule 0 — registered-safety subset carve-out** (CR2-N3, CR3-N3,
C3/C3-GEN/CR10-N2): pending safety intents ingested before their
expected values were first observed this episode, unexpired at
settle, and quadruple-corroborated before settle evaluation,
evaluated in configured safety priority order. Match per expected key:
settled `=` expected and the key is either in the current diff set or
declared-but-unchanged at exactly baseline (declared-at-baseline
tolerance, CR3-N3 — contributes no stripped key), at least one
expected key in the diff set, trajectory clean per expected key. A
matching intent is consumed once; changed keys are stripped and their
transitions excluded from attribution. Empty remainder: tentative
discarded, nothing commits, prior committed byte-unchanged.
Non-empty remainder: rules 1–4 judge the remainder only. Ineligible
(foreign/expired/late/uncorroborated) safety-shaped diffs are not
stripped and commit unattributed fail-safe (`safety-match-uncorroborated`).

**Rule 1 — eligible registered-intent match** (CR-H1, CR3-N3,
C3/C3-GEN/CR10-N2/C3-GEN-ID): intent ingested before episode start,
first qualifying episode after ingestion, full diff set (after any
rule-0 strip) equals the effective expected set (expected keys
settled `!=` baseline and exactly expected; declared keys at baseline
tolerated/excluded — declared-at-baseline tolerance), unexpired,
trajectory clean over judged keys, and no outside-expected-key ever
differs from baseline. Foreign intermediate or outside-key diff:
ineligible, unconsumed, expires by TTL. Eligible **and**
quadruple-corroborated: classify by intent class, consume once,
stand down — labels `policy-intent-matched-corroborated` /
`safety-intent-matched-corroborated` (attempt semantics: the writer
ran, completed its climate write call and confirmed; not proof it was
the sole/first cause of the first state change). Eligible but
uncorroborated (no confirm, dropped/failed/late confirm, wrong
generation or wrong stamp): no stand-down; rule 4 unattributed commit,
protection retained, `intent-match-uncorroborated` logged.

**Rule 2:** trigger context with user identifier confirms manual only
when the integration supplies it; absence is never proof of a physical
edit. **Rule 3:** settled `=` persisted commanded snapshot without an
eligible intent → unattributed commit; the snapshot is diagnostic-only,
logged, never stands down, and its retention never extends TTL.
**Rule 4:** everything else (no eligible intent, late echoes,
post-restart snapshot echoes, trajectory-ineligible, eligible-but-
uncorroborated incl. coincidence and stale-generation/stale-stamp
confirms) → unattributed commit at attribution time. Stand-down only
on positive corroborated rule-0-empty/rule-1; net-zero return,
availability flapping, quiet settle, snapshot equality, or an intent
match without corroboration never stand down. Reconnect/startup first
valid observation establishes baseline and classifies nothing
(AC3/CR-M3 restart rules preserved in the spec); reconnects do not arm.
Unattributed changes arm holds; recognized corroborated policy writes
and reconnects do not.

## 6. Registration medium, slot capacity, g/rr (CR2-N1/N2, CR3-N1, AC5)

Exactly one observable medium: 8 slots `intent-slot-1..8`
(`input_text`, mandated `min=0/max=255` in YAML, UI instructions and
the name-and-default table — CR3-N1; the default `max=100` is
non-conforming over-length-silently-dropped), mutated only via the
companion register script (queued, `max_runs` 8, modes
register/confirm/ack/probe), equivalently provisioned via UI script +
8 helpers. No JSON array packed into one 255 helper; registration in
another automation's variables or an unobservable medium is ineligible
for rule 1. The guard triggers on any slot change.

One compact JSON per slot. Intent record keys: `w` writer, `c` class
(`c`/`s`), `e` expected (`t,l,h,m`), `k` idempotency key, `r`
script-stamped epoch, `g` operation generation. Limits: `w` ≤16
chars `[A-Za-z0-9_-]`, `k` ≤24 same set, numeric serialized ≤8 chars,
`hvac_mode` ≤16, `g` decimal 1–10 digits minted only from a
generation-seq increment at a fresh fill, whole payload ≤200.
Worst case field-present ≈174 chars (with g), under the 200 cap and
the mandated 255. The intent's `r` doubles as `r_reg`, the
registration stamp returned with `g` and echoed in confirm; it equals
the minting run's canonical mint epoch `E` (section 8). The snapshot
adds `i,x` (≈181 chars), carries no `g` and no `rr`, and is diagnostic
only with no generation/stamp authority.

Confirm record (section 7): keys `w,c,k,g,rr,r` (`r` = script-stamped
confirm epoch; `rr` echoes `r_reg`; `cf=1`; no `e`). Worst case
≈137 chars with g+rr, under the 200 cap / 255 max. A confirm missing
`g` or `rr`, or with non-canonical `g`/`rr`, is malformed legacy →
ack-discarded, writer uncorroborated fail-safe. Confirm overflow
(all slots full) is a detectable rejection; the writer treats itself
uncorroborated. Oversize/out-of-charset records are rejected pre-fill,
writer unregistered (register) / uncorroborated (confirm).

## 7. Serialized protocol: script mutates, guard acks (C2, AC5)

The register script is the sole slot MUTATOR and the guard is the sole
ack REQUESTER. All mutations — register fill, overflow eviction fill,
confirm fill, ack clear — execute inside queued register-script runs
that run one at a time, so check-and-mutate within a run is atomic
with respect to other slot writers. The guard never writes slot
helpers directly. After recording an intent and attempting the
snapshot write/read-back, the guard dispatcher triggers script ack
mode (slot index + exact payload identity = generation token: the full
payload string). The ack run re-reads the slot at execution and clears
it iff the exact ingested payload is still present (execution-time
exact-generation recheck); clear path sets empty then read-back
verifies empty. Mismatch (a replacement fill is present) or already
empty: no-op, `ack-superseded` warning, replacement preserved. The
C2 full-payload slot generation and the writer operation quadruple
`(w,k,g,r_reg)` are distinct tokens; neither substitutes for the other.

Ingestion validates schema/limits/`r`/`g` (and `rr` on confirms)
including canonical decimal forms (section 9); non-canonical →
malformed ack-discard. `i` is guard processing time; `x = r + TTL`
(default 60 s, AD-2 as cited in the spec slot protocol) regardless of
ingestion delay, echo or snapshot. Expired at ingestion:
ack-requested discard (`ack-discard`) warning, not ingested. Repeated
exact payload in-run is ignored duplicate; a fresh fill always carries
a fresh `g`, so a same-`(k,r)` distinct fill ingests as its own
generation. Settle consumption is atomic in one queued event:
consume-once. Overlap order: safety priority, then exact matches,
safety-vs-safety configured priority, then latest ingestion.
Overflow victims: expired-unswept intent slots preferred for any fill;
otherwise comfort rejected unregistered, safety evicts smallest-`r`
comfort at fill-run execution or is rejected if none. Startup scan
(slots 1–8 ascending, pre-baseline): empty skip; expired ack-request
discard; `(k,r)` equal to the persisted snapshot last-ingested →
ack-request duplicate-suppressed; others ingested and ack-requested.
Periodic/scan re-ack: a dropped ack run is recovered by re-requesting
ack while the slot still holds the ingested payload; crash bounds
(i)–(v) in the spec (empty-slot-after-ack unrecoverable fail-safe,
never false stand-down — AC5) apply unchanged.

Snapshot read-back (CR3-N1): the guard snapshot write is read back
with exact compare; mismatch → error log, snapshot unverified (dedup
trusts only schema-valid parsed snapshot), intent kept in the mirror,
retry next guard event, ack request still proceeds.

### Confirm protocol and orphan buffer (C3/C3-GEN, CR10-N2, AC3/AC5)

Corroboration evidence is a writer confirm record ingested by the
guard before settle evaluation, matching the pending intent by the
`(w,k,g,r_reg)` quadruple (confirm field `rr` carries `r_reg`),
unexpired under the intent's original TTL and unconsumed. Confirm
never extends TTL, never creates an episode, never resets settle,
never overwrites the commanded snapshot. Comparisons are exact string
comparisons over canonical decimal forms; a non-canonical `g`/`r_reg`/`rr`
is malformed at ingestion, never integer-coerced into equality.
`(w,k)` or `(w,k,g)` equality alone never corroborates when `r_reg`
differs: a delayed confirm for expired/consumed/evicted predecessor A
never corroborates reused-`(w,k)` live B, and a restored-counter remint
reusing `g_A` with fresh `r_B` is quadruple-mismatched by a stale
`(g_A,r_A)` confirm (stale-generation / stale-stamp rejection,
`confirm-generation-rejected`, ack-discarded). Generation `g` is
immutable per registration, minted by the script and returned to the
writer with `r_reg`; the writer echoes the returned `(g, r_reg)`
verbatim into its confirm and never invents or precomputes either.
Orphan confirm (confirm processed before its intent): buffered keyed
`(w,k,g,r_reg)` with its confirm stamp, applied on later
quadruple-matching intent ingestion while unexpired, discarded at
intent expiry or confirm-stamp+TTL sweep (`orphan-discarded` warning).
An orphan for `(g_A,r_A)` never applies to `(g_B,r_B)`, even under
reused `(w,k)` or restored `g_B == g_A` at a later epoch. Duplicate
same-quadruple confirms are idempotent (mark once; repeats
ack-discarded). Unmatched confirm with no later matching ingestion
within TTL: ack-discarded warning.

## 8. Generation minting: canonical epoch E, seq, extended scan (C3-GEN-ID, CR12-N1/N2/N3, CR13-N1, AC3/AC5)

### Canonical mint epoch E — single sample

In each register-mode serial run that may mint, the script samples its
clock exactly once, at run start BEFORE the dedup scan and BEFORE any
seq persistence, as the immutable canonical mint epoch E for that
run (written `E` below). No later clock re-read in that run may influence any mint
decision or persisted mint field: `E` is the sole script-now value for
dedup expiry evaluation, the candidate `r_reg`, every M2/scan
comparison, the pair update, the intent `r`, and the `r_reg` returned
in the pass. A dedup hit discards `E`; a seq-persistence failure
discards `E`; an M1/M2-rejected mint discards `E` with the pair
byte-unchanged; every retry is a new serial run taking a fresh `E`
sample. Clock branches (C3-GEN-ID): a clock advance during seq
persistence after the single sample (attempted `E == r_A == S`, wall
clock `S+1` at scan time) cannot change `E` — the same-canonical-epoch
branch; a clock crossing before the single sample legitimately yields
a later-epoch `E` (not an exact repeat); a backward clock (`E` below
the recorded epoch) rejects fail-closed (M2).

### generation-seq ordering and seq-failure discard (CR12-N3)

On a dedup miss the script validates the execution-time re-read
`generation-seq` (missing/unparseable/>10-digit/non-canonical-after-
normalization rejects detectably, writer unregistered; `== 9999999999`
rejects `generation-exhausted`, seq unchanged, no wrap — CR10-N2
10-digit exhaustion no-wrap), computes candidate `g = seq + 1` and
candidate `r_reg = E`, writes `generation-seq = candidate` and read-
back-verifies it exact inside the same serial run BEFORE the extended
mint scan, any generation-highwater update, any slot fill, and any
pass return. Seq write/read-back failure → `generation-seq-write-failed`:
writer unregistered, NO fill, NO pass/`(g,r_reg)`, NO highwater update,
sampled `E` discarded, highwater byte-unchanged; a retry is a new run
with a fresh `E` sample (landed-write branch = consumed gap;
not-landed branch = numeric candidate never issued as an identity).

### Pair-only generation-highwater (CR12-N1, CR12-N2, CR13-N1)

`generation-highwater` is an `input_text` helper, `min=0/max=255`,
sole writer the register script (guard and writers never write it; not
a slot, carries no expected values). Pair-only content: exactly one
compact pair `epoch:maxg` (single colon, no spaces/labels) — epoch =
highest mint epoch second ever recorded, maxg = max `g` minted in that
second; both canonical decimal, each ≤10 digits, `maxg>=1` once any
mint is recorded. Canonical pair grammar (CR13-N1):
`epoch>0 iff maxg>0` — the only zero-history values are the EMPTY
string and the canonical sentinel `0:0`, logically `(0,0)` (CR12-N2:
fresh provisioned helpers start empty, probe accepts with no probe
write; first fresh mint writes the canonical pair). Shape-canonical
but impossible pairings `0:<maxg>=1` and `<epoch>=1:0` are unparseable
(`generation-highwater-unparseable`, probe- and execution-time
rejected, never coerced, never disabling M2); rows: `0:0` pass /
`0:5` reject / `5:0` reject / `5:1` pass. Worst case is 21 chars
(10 epoch digits + colon + 10 maxg digits) under its 255 bound,
independent of mint count N — cardinality O(1), exactly one pair at
any writer/mint count within a TTL window, updated in place per mint;
there is no overflow-by-count rejection path (CR12-N1) and the pair is
never pruned or expired. Written only at fresh mints: after seq
read-back passes and the extended scan passes and before slot
fill/pass return, using `E` (zero-history or `E>epoch`: `(E,candidate g)`;
`E==epoch`: `(epoch,max(maxg,candidate g))`), then exact read-back
verify; failure rejects the mint (`generation-highwater-rejected`, no
fill/pass, pair byte-unchanged, seq increment a consumed gap).
Confirm and ack runs never write it (confirm fills only execution-time
parse-check it, iff grammar included; ack mode never writes highwater;
dedup hits write neither seq nor highwater).

### Extended mint scan M1/M2 and identity nonrepeat

After seq persistence, the script re-reads slots and
generation-highwater (never its clock again) and rejects the fill
detectably — NO fill, NO pass, `duplicate-generation-rejected`,
writer unregistered, seq increment consumed as a gap, pair
byte-unchanged, `E` discarded — if either holds:

- **M1** (slots): candidate `g` equals the `g` of any slot-standing
  record (intent or confirm, any `w,k`) — slot-visible duplicate-mint
  rejection (CR10-N2).
- **M2** (pair-only canonical-epoch guard): `E` below the recorded
  epoch (clock regression, fail-closed until the clock catches up), or
  `E` equals the recorded epoch with candidate `g <= recorded maxg`.
  `E == 0` has no canonical pair recording and rejects
  `generation-highwater-rejected` fail-closed, never writing `0:<g>`.

Operation-identity nonrepeat (C3-GEN-ID): the identity
`(w,k,g,r_reg)` must not repeat while any predecessor intent,
confirm, orphan buffer entry or ack for it remains actionable — the
window opens at mint and stays open until the intent, confirm/orphan
and ack sides are all dead (spec definition). Mint-side enforcement
is stronger than any horizon: because `r_reg` is by construction the
run's single canonical epoch `E`, an exact repeat implies candidate
`E ==` predecessor `r_reg` with the same `g`; `E ==` recorded epoch is
caught by M2 (`g <= maxg`), `E <` recorded epoch by M2 regression, and
`E >` recorded epoch is impossible for a predecessor epoch. A
restored-counter remint therefore cannot reproduce `A`'s quadruple;
its own confirm is required, and a coincidental edit commits
unattributed with protection retained. The guarantee is within one HA
state lineage (full-lineage restore boundary, spec); seq-only restore
is rejected by M1/M2.

## 9. Canonical decimal serialization (OQ-GCANON, AC5)

Every generation/stamp field — `g`, `r` on intents/snapshot, `rr` and
`r` on confirms, the persisted generation-seq value, and every numeric
field of the generation-highwater record — is serialized canonically
wherever written or compared: exactly `0`, or a nonzero digit followed
by zero or more digits; at most 10 digits for `g/r/rr`/seq fields; no
sign, spaces or leading zeros (except the single digit `0`). Minted
`g` is additionally `1..9999999999` (`g=0` never minted). The pair
grammar (section 8) still applies on top of field canonicality.
Comparisons (quadruple match, dedup stamp equality, extended mint
scan, snapshot `(k,r)` suppression) are exact string comparisons on
already-validated canonical forms, never integer coercion of a
non-canonical field: a record carrying non-canonical `g`, `r` or `rr`
(leading zeros, `g=0`, empty, non-digit, over 10 digits) is malformed
at ingestion (ack-discarded, writer unregistered/uncorroborated
fail-safe). Script-rendered minted/stamped values are canonical by
construction; writers echo returned canonical `(g, r_reg)` verbatim.

## 10. Dedup domain and the consumed-window residual (CR10-N1, CR11-N1)

Dedup scan at execution considers ONLY eligible dedup targets: intent
records (`cf` absent) unexpired at the run's canonical epoch `E`
(`E <= candidate x = r + TTL`) and still standing (not ack-cleared/
evicted) — match by `k`, first wins. Confirm records (`cf=1`) and
expired-unswept intents are never dedup targets and never return their
`(g,r)` as a pass (CR10-N1: no stale stamp as live registration).
Dedup hit: return pass with the standing `(w,k,g,r_reg)`, no mint, no
fill, no restamp, no generation-seq or generation-highwater write,
sampled `E` discarded. The register pass (fresh or dedup) carries
`(w,k,g,r_reg)` — fresh fill: `(g, r_reg=r=E)` (returned-`(g,r_reg=E)`
confirm step, section 11); the caller must verify returned `w,k`
equal its request and store returned `(g, r_reg)` verbatim; a mismatched
return never authorizes the writer, and a caller that never receives
`(g, r_reg)` is unregistered-and-uncorroborated fail-safe.

Consumed-window residual — the consumed-but-slot-standing dedup window (CR11-N1, bounded residual):
the dedup scan is slot-view only and cannot see guard consumption. A
standing intent already consumed at settle whose ack-clear has not yet
executed (dropped/delayed ack, recovered by periodic re-request) still
dedup-matches by `k` and returns the consumed stamp as a pass; the
writer then writes and its confirm is rejected consumed
(`confirm-generation-rejected`), landing unattributed — false-hold
cost only, never false stand-down and never a second corroboration.
The window opens at guard consumption and closes at the earliest of
ack-clear execution, slot eviction/replacement, or intent expiry `x`.

## 11. Writer sequence and read-back failure paths (CR3-N1, AC5)

1. Writer calls register script register mode (writer id, class,
   expected values for attributes it will change, idempotency key in
   limits; declared-at-baseline tolerated, CR3-N3).
2. Script validates (writers supply no `g`/`r`; the script stamps `r`
   from canonical mint epoch `E` sampled exactly once at run start),
   dedup scan at `E` (section 10). Dedup hit returns the standing
   stamp; miss mints per sections 8–9: seq increment write+read-back
   before scan/fill/pass, extended scan M1/M2, highwater pair
   write+verify at `E`, then fill lowest empty slot (or preferred
   expired-unswept victim / overflow rules, section 7), read-back
   verifies exact payload present, returns fresh `(g, r_reg=E)`.
3. Guard slot-change trigger ingests the intent, writes the snapshot
   (own `i`, expiry `x`) with snapshot read-back, and requests script
   ack (serialized ack protocol, section 7).
4. Only after a successful script return does a comfort writer read
   hold-active before any climate write and call the climate service
   only if off; safety never reads hold-active and always proceeds.
5. After the climate service call returns successfully, the writer
   calls confirm mode once (same `w,c,k` plus returned `g` and echoed
   `r_reg` as `rr` — the returned-`(g,r_reg=E)` confirm step): comfort
   only when it actually wrote (hold-on no-write: no confirm, intent
   expires); safety always after its write; climate write failure: no
   confirm. One bounded same-quadruple confirm retry only; a completed
   write is never remedied by minting a new generation.

Read-back failure path (CR3-N1): script fills (register/confirm) then
immediately reads the slot back inside the same serial run — pass iff
exact payload present (serialization guarantees no ack run can clear
it first; the defensive `ack-raced` legacy branch — empty slot but
snapshot holds same `(k,r)` — is retained in the spec and never the
normal path). Fail: error log (slot index, writer id, key, lengths
only, never values), best-effort clear iff still holding the payload,
run ends detectable failure; register writer treats itself
unregistered, confirm writer treats itself uncorroborated — never
claim registered/corroborated. Misprovisioned `max=100` helpers thus
fail detectably on >100-char payloads. Snapshot and mint-path
read-backs are in sections 7–8; no failure is ever a guessed pass, and
no fill lands on a seq/highwater persistence failure.

Direct slot writers are nonparticipants: only schema-valid stamped
entries ingest; malformed/unstamped records are ack-discarded via
script ack and the write classifies normally, normally unattributed
arming. Nonparticipating writers cannot be blocked by this cooperative
guard (R5); ambiguous attribution is labeled unattributed, never
falsely physical, manually evidenced, or policy (AC5).


---

# Lifecycle, persistence, safety and release — non-normative exposition

> Scope and status. This fragment is non-normative exposition only. It
> restates, in explanatory form, planner-owned semantics in the canonical
> spec `manual-climate-override` revision r14, design sections "Hold
> lifecycle and persistence", "Safety", "Helper failure, probe,
> dispatcher" (periodic/dispatcher parts) and "Lifecycle, concurrency,
> failure", and acceptance AC4, AC6, AC8 (ticket 01). It originates no
> semantics, widens none, and contradicts none; where wording here and
> the spec differ, the spec governs. It describes no implementation,
> no deployment, no live inventory and makes no physical-device or
> runtime proof claim (R16 / AC16). Classification-before-settle and
> the registration medium are the T1 fragment's subject and are cited
> here only where lifecycle/release joins them. All terms below are
> spec terms cited by their anchors.

## 1. Committed rule vs tentative rule (CR-H2, CR2-N3; AC4)

The committed deadline is `hold-until` (an `input_datetime`,
date+time), written only at settled commit, at release consumption
(epoch sentinel `1970-01-01T00:00:00`), and at startup reconciliation.
Derived active has no second flag: an episode is open OR a committed
deadline is in the future. The tentative deadline is different and
weaker: while provisional, tentative = last-edit + hold minutes,
derived in memory / via the derived sensor from the persisted
last-edit, never stored and never written to the committed helper.
Provisional protection is therefore never reported as a committed
deadline (R3/R4; AC4 observable: committed `hold-until` equals
attribution time + configured hold minutes, default 120, only after
settle; tentative equals persisted last-edit + hold minutes while
provisional).

Commit rule: only a settled verdict that commits (manual-evidence /
unattributed, including rule-4 eligible-but-uncorroborated and
rule-0 safety-only-negative remainders as classified in T1) writes
attribution time + hold minutes. Attribution time excludes transitions
attributable to a pending ingested intent only when that intent is
quadruple-corroborated — the wrong-generation / wrong-stamp confirm
never excludes attribution (T1 §4–5; AC4). A C1 recovery with
returned `== L` restarts the settle timer without moving last-edit,
so it delays the verdict but never extends the tentative instant on
that account (AC4). A corroborated rule-0/rule-1 stand-down discards
the tentative deadline and leaves any committed deadline
byte-unchanged (OT8 safety settle: committed byte-unchanged; OT8c:
in-window quadruple-corroborated safety extends nothing past manual
attribution — see §6).

Restart (CR-M3, AC4): provisional state, attribution-pending and
last-edit persist across restart, as do the committed deadline and
the guard-state tokens (§2). The first valid observation after
startup becomes the baseline; a startup settle timer runs one settle
window from that baseline. A qualifying change after baseline starts
a fresh normal episode superseding the restarted one; startup slot
ingestions are new and may match only that fresh post-baseline
episode, never the restarted episode. If the startup settle expires
with no post-baseline episode, the restarted provisional settles
unattributed (pre-restart intents are memory-only, so rule 1 is
unreachable; the snapshot is diagnostic) and commits
last-edit + hold — with missing/corrupt last-edit, baseline time +
hold plus an error log. If that derived instant is already past,
there is no commit; the startup release path (§4) runs instead.
Reconnect/startup baseline establishment classifies nothing (except
the restarted-provisional startup settle and vacancy resync in T3);
reconnects do not arm.

## 2. Composite state tokens (CR3-N4; AC4, AC8)

Committed deadline and open episode are orthogonal. During `held`, a
new qualifying edit opens a composite `provisional+held` state: the
tentative instant comes from the episode's last edit, the committed
deadline stays byte-unchanged until settle, and expiry reconciliation
keeps running underneath the episode. Guard-state text therefore
encodes two separate tokens:

- Protection token: `idle` / `provisional` / `held` /
  `provisional+held` / `released`.
- Discharge token: `none` / `recalc-pending` plus coalesced count
  plus correlation (when an attempt is in flight).

Restart resumes both halves: `provisional+held` restarts as such,
with the startup-settle rules of §1 applying to the episode half.
Persisted state (§1, AC8/AC9 boundary) includes the committed
deadline, last-edit, attribution (incl. `attribution-pending`), the
guard-state tokens, snapshot, release-request, the 8 un-acked slots,
`recalc-result`, and the per-attribute `(B, L, avail)` mirror (T1 §3).
Slots survive restart and startup ingestion; ingested intents are
memory-only (hence the restarted-provisional rule above).

## 3. Expiry-during-episode: supersede and stand-down targets (CR3-N4; AC4, AC8)

Expiry-during-episode is the CR3-N4 composite case. When the
committed deadline expires while an episode is open, expiry
detection is never suppressed by the episode: an obligation is
created, the committed deadline is consumed, and discharge is
deferred while the episode remains open. The episode itself is not
cancelled and settles normally. The settle verdict then picks the
target state:

- **Settle commits (supersede):** the new deadline from attribution
  supersedes the pending expiry obligation. The supersede is logged
  (`superseded-by-new-commit`), the coalesced count is retained for
  audit, no discharge runs under the new hold, and the new expiry
  later creates a fresh obligation. Protection is `held`; there is
  no protection-ended, because derived active never fell.
- **Settle stands down, committed already consumed:** no protection
  remains, so the target is `idle` (carrying the `recalc-pending`
  discharge token if the expiry obligation is still deferred),
  protection-ended fires once at the true-to-false transition, and
  the deferred discharge then runs.
- **Settle stands down, committed still standing:** only the
  tentative deadline is discarded; the target is `held` with the
  committed deadline byte-unchanged.
- **Manual/vacancy release during an episode** cancels the episode
  and any standing committed deadline together and coalesces the
  obligations into one discharge (§4–5); `provisional+held` counts as
  one obligation, not two.

## 4. Release events and coalescing/retry (CR-M1; AC8)

There are exactly four release events, each creating one release
obligation:

1. **Committed expiry** by timer or periodic check while `held` or
   `provisional+held` (CR3-N4: the episode never suppresses
   detection; §3).
2. **Manual release-request edge consumption:** on a provisional
   episode it cancels the episode (tentative discarded, settle
   stopped, episode eligibility void); on `held` it consumes the
   deadline. The guard consumes the request, clears any deadline,
   and resets the helper off; the press stays on until consumed
   (producer obligation).
3. **Vacancy explicit-off cancellation** of provisional, held, or
   both (T3 owns the domain table; `provisional+held` is one
   obligation).
4. **Startup reconciliation:** a committed deadline already past
   while `held` / `provisional+held` / `recalc-pending`, or a
   restarted provisional whose derived instant is already past
   (no commit, §1).

Schedule boundaries never release. Release while the climate is
unavailable consumes the deadline and defers discharge until a valid
baseline exists.

**Coalescing (CR-M1).** Obligations arising under any deferral —
safety active/unknown (§6), no baseline, a discharge already in
progress, a failed discharge awaiting retry, or a CR3-N4 episode open
over an expiring committed deadline — coalesce into one persisted
`recalc-pending`; each obligation increments the logged count in the
guard-state text. When all deferrals clear, one fresh calculation
discharges the whole set. That single discharge is equivalent to
per-event discharge because recalculation is a pure function of
current inputs with no-op-if-equal semantics (§7). An obligation
with no deferral discharges immediately and is not retroactively
coalesced with later obligations. Consumption precedes discharge:
the deadline (if any) is cleared first, and the persisted
`recalc-pending` is what the discharge drains.

**Released and retry.** A successful discharge with no episode open
and no committed deadline standing leaves the persisted `released`
protection state: it emits nothing, and the next qualifying episode
goes to `provisional` as usual. (That `released` is subject to the
open-episode target rule in §7: a result-ok arriving while an
episode is open closes the discharge without entering `released`.)
A failed discharge retains `recalc-pending` and retries after 60 s
(configurable, minimum 10 s), repeating with an error log per
failure and a success log on recovery. There is no tight retry
loop. **Repeat-safety (R8/AC8):** recalculation must be safe to
repeat — a crash may repeat a discharge, and the design claims no
exactly-once semantics across crashes; the fresh-calculation
contract (never restore a cached setpoint) is what makes repetition
harmless.

## 5. Safety predicate, priority and deferral (CR-H5, CR-L1; AC6)

Safety-unknown is active. The predicate is: active iff the state
equals the configured `active_state` (defaults `binary_sensor` /
`switch` = `on`); another domain without an explicit `active_state`
is a probe config error and is treated as active. Unknown,
unavailable, `None` and missing all evaluate active. Safety is clear
only when every configured entry is known-inactive. Priority follows
configured order: the earliest active-or-unknown entry is the logged
deferral cause and the tie-break (AC6). Discharge is deferred while
any entry is active-or-unknown; a permanently unknown safety leaves
an indefinite, visible pending discharge with an error per retry.
Safety itself never cancels, extends or writes the committed
deadline — it bypasses/affects ordering only (R6). The asymmetry is
deliberate: unknown safety blocks discharge, unknown occupancy is
neutral (T3).

## 6. Rule-0 gate: quadruple-corroboration for registered safety (CR2-N3, CR3-N3, C3/C3-GEN/CR10-N2; AC6)

Registered safety reaches the episode through settled-precedence
rule 0 (T1 §5), and its gate is quadruple-corroboration: the pending
safety intent must be corroborated by the same-`(w,k,g,r_reg)`
confirm record ingested before settle evaluation, evaluated in
configured safety priority order. A quadruple-corroborated in-window
safety intent strips and consumes its changed keys (partial safety
writes, including declared-at-baseline tolerated keys, never arm via
rule 4/fallback attribution on that account), discards the tentative
safety contribution, and leaves any remainder to commit on its own
attribution; safety-only clears the tentative and commits nothing,
committed byte-unchanged. The rule-0 quadruple-corroboration gate is
all-or-nothing per intent: an uncorroborated safety-shaped write —
including a wrong-generation or wrong-stamp confirm — is not
stripped, so the whole episode commits unattributed and may arm;
that false-hold is the named fail-safe cost (AC6). An unregistered
safety write likewise commits unattributed — the documented
limitation for the unregistered case only (AC6, AC14). Release
occurring while safety is not clear is deferred/coalesced per §4–5;
clear with no other deferral lets the discharge run.

## 7. Recalc interface: correlation, timeout, stale, result-ok-open (CR2-N7; AC8)

Division of ownership: the guard owns scheduling, correlation,
timeout and retry; policy owns the computation. The guard calls
`recalc_action` with a `correlation_id` (`r` + epoch ms + attempt
sequence, persisted while in flight), reason codes, the coalesced
count, and the instance. Policy re-reads its inputs, computes a
fresh value (never a cached-setpoint restore), and registers a
comfort intent through the same sequence as any writer: register,
hold-check, write only if target `!=` current reported and the hold
permits, then — the same-quadruple confirm step — confirm after any
write with its returned `(g, r_reg)`. If no write is needed, no
episode is expected and the confirm step is skipped. Policy writes
`recalc-result` `{correlation, status ok/error}` and is its sole
writer; the guard is the sole clearer, only after consuming a
match.

Result handling, all keyed on correlation:

- **Match ok:** discharge per the target rule — `released` iff no
  episode is open and no committed deadline stands; otherwise the
  discharge closes with protection unchanged and the duration
  logged. **Result-ok-open-episode rule (CR3-N4, AD-25):** an ok
  result arriving while an episode is open closes the discharge
  (correlation cleared, obligation satisfied) but never enters
  `released` and never touches the episode; protection stays
  `provisional` / `provisional+held`, and the episode's own settle
  then targets `held` (commit) or `idle` with no new obligation
  (stand-down, protection-ended then). The guard does not start or
  retry a discharge under a foreign open episode; an in-flight
  attempt whose own write opened the episode completes via its
  result or timeout (the manual-join schedule (f) in "Lifecycle,
  concurrency, failure").
- **Match error:** a failed attempt — pending retained, retry per
  §4 with a fresh correlation; never a re-call within one attempt.
- **Stale:** a non-matching result is ack-cleared, warned, and
  ignored.
- **Timeout:** no matching result within the timeout (default 30 s,
  configurable 10–300 s) fails the attempt; a late result is stale.

Startup joins: a persisted result matching the persisted in-flight
correlation is consumed first (ok discharges per the target rule,
no new call); an in-flight attempt with no result counts as failed
at startup and is retried. A missing `recalc_action` is a probe
error: obligations stay pending and are retried periodically while
classification continues. A false `ok` is a policy defect, visible
by correlation — the guard does not second-guess a matched result.

Clock jumps interact as documented: a backward jump extends holds
(fail-safe) and a forward jump expires/reconciles at the next check.
Mint-side clock regression is separate (T1 §8): registration fails
closed while the canonical mint epoch `E` is below the recorded
generation-highwater epoch, and resumes when a later run samples
`E` at or above it.

## 8. Periodic recovery and concurrency boundary (CR3-N2, C1, CR7-N1/C1 ticks; AC8)

All guard events (climate, occupancy, safety, timers, manual
release, startup, reconnect, slot change, confirm slot change,
recalc-result, periodic, probe) run serially in arrival order in one
queued dispatcher (guard queue bound 50); ingestion check +
ack-request + episode check-match-consume happen in one guard event
with no double-consume. There is no never-dropped claim: the
platform may silently drop beyond the bound, dropped climate diffs
coalesce into the current episode (fail-safe arm, error logged), a
dropped register run leaves the writer unregistered (fail-safe
unattributed), a dropped confirm is uncorroborated fail-safe, and a
dropped ack is recovered by the periodic path below.

Periodic re-evaluation (default 60 s) recovers durable state: it
re-reads the safety predicate, occupancy, the persisted-until-
consumed release-request, deadlines and `recalc-pending`, and —
CR3-N2 — additionally:

- **Re-diff (CR3-N2):** qualifying attributes are re-diffed through
  the shared per-attribute transition function (recovery precedence,
  then unseen, then duplicate — T1 §3). A periodic-discovered C1
  RECOVERY (`avail=false` → valid for a diff-set attribute, returned
  `== L` included) restarts settle exactly once at discovery with
  last-edit unchanged; later duplicate ticks (`avail=true, == L`)
  never re-reset settle, even when the value differs from baseline
  and sits in the diff set (CR7-N1 preserved). A periodic-discovered
  unseen change (`avail=true`, valid `!= L`) opens/joins the episode,
  updates last-edit and resets settle once at discovery.
  Current-`None` ticks set `avail=false` and never reset settle,
  never count as unseen, and never overwrite `L`; an open episode
  therefore survives repeated periodic ticks (including settle
  longer than the periodic interval) and settles at its normal
  expiry. Dropped climate events, including dropped returns after a
  `None` interval, recover within one interval subject to ordering
  limits.
- **Slot-scan:** slots 1–8 are scanned, un-acked entries are ingested
  per the slot protocol, ack is re-requested (exact-match, via the
  register script) for already-ingested payloads still standing, and
  the orphan-confirm buffer is swept at confirm-stamp+TTL. The scan
  never clears slots directly and cannot recover an ack-cleared
  empty slot — the bounded C2 loss: empty scan is a no-op and
  stand-down is lost fail-safe unattributed (T1 §7). A late ingestion
  after the writer's climate write may be ordering-ineligible and
  settle unattributed fail-safe.

Boundary: a safety pulse that activates and clears between checks
leaves no durable effect (stateless bypass; deferral re-reads current
state) and only its log line may be absent. Unavailable climate
freezes classification under the `None` rules (T1 §3) while wall
deadlines still pass and reconcile on reconnect; helper write
failures retry from the authoritative mirror on each subsequent guard
event (T3/dispatcher detail). Recalculation repeat-safety (§4) is
what bounds the crash-recovery cost of this periodic machinery: no
exactly-once discharge is claimed across crashes.

## 9. Traceability (AC4, AC6, AC8)

Committed-vs-tentative, restart persistence and CR3-N4
supersede/stand-down targets: AC4 (R4). Safety predicate with
unknown-is-active, priority deferral cause, rule-0
quadruple-corroboration gate and no-cached-restore: AC6 (R6). The
four release events with schedule exclusion, coalescing count,
`released` subject to the open-episode target rule, recalc
correlation/timeout/stale handling, 60 s retry, repeat-safety, and
periodic CR3-N2 re-diff + slot-scan with C1 recovery ticks: AC8 (R8).
Exclusions (no implementation/deployment/live proof) per R16/AC16.


---

# Vacancy, helpers and UI provisioning — non-normative exposition

> Scope and status. This fragment is non-normative exposition only. It
> restates, in explanatory form, planner-owned semantics in the canonical
> spec `manual-climate-override` revision r14, design sections
> "Vacancy", "Helpers, UI, last-edit" and "Helper failure, probe,
> dispatcher" (probe and helper-failure parts), task T3 and acceptance
> AC7, AC9 (ticket 01). It originates no semantics, widens none, and
> contradicts none; where wording here and the spec differ, the spec
> governs. The operator-reset precondition in §5 reproduces the design
> clause in full — recording the epoch+TTL horizon, every-slot fallback,
> and the no-live-intent / no-buffered-orphan condition — because that
design clause governs over the narrower AC9 summary wording. Material
on classification, registration minting and lifecycle/release in the
> T1 and T2 fragments are cited here only where vacancy or helpers join
> them. This fragment describes no implementation, no deployment, no
> live inventory and makes no physical-device or runtime proof claim
> (R16 / AC16); the research note remains unverified input only. All
> terms below are spec terms cited by their anchors.

## 1. Vacancy domain table and explicit-off semantics (CR-M2/L1, CR2-N10; AC7)

Vacancy cancellation is optional and disabled by default: unconfigured
occupancy means no vacancy behaviour at all. When one occupancy entry
is configured, it carries an `entity_id` plus the literal domain
mapping below — explicit off is a domain-mapped state, never inferred
from absence of a state:

| Occupancy domain | Explicit off (cancels) | Explicit on (present) |
|---|---|---|
| `binary_sensor` | `off` | `on` |
| `person` | `not_home` | `home` |
| `device_tracker` | `not_home` | `home` |
| `switch` | `off` | `on` |
| `input_boolean` | `off` | `on` |
| any other domain | only explicit configured on/off literals | the configured on literal |

An other-domain entry without explicit on/off literals is a
probe-disabled error and never cancels: the domain table's fallback is
"other domains need explicit on/off literals else probe-disabled error
never cancels" (AC7). Explicit off cancels provisional protection
(tentative discarded, settle stopped, episode eligibility void,
attribution `none`) and held protection (committed deadline consumed);
cancelling both at once (`provisional+held`, T2 §2–3) is exactly one
release obligation, not two. While off with no protection standing,
explicit off suppresses arming and creates no obligation and no
calculation. Unknown or unavailable occupancy neither cancels nor
suppresses: a provisional episode settles normally and a held deadline
stands. Return from off never reactivates a cancelled hold — "Return
never resurrects consumed deadline": the next qualifying edit after
return starts a fresh episode against the resynced baseline (§2), it
does not revive the consumed tentative or committed instant.

## 2. Suppression and per-attribute resync incl. avail/L (CR2-N10, C1; AC7)

While occupancy is explicitly off, qualifying edits update last-edit
(§4), are logged `vacancy-suppressed`, create no episode and no
tentative deadline, and silently resync the baseline per attribute to
the current valid values. Resync is per-attribute and uses the same
`(B, L, avail)` bookkeeping as T1 §3, so the suppressed interval leaves
no residue that could later masquerade as a diff:

- Valid current value: `B = L = current`, `avail=true` for that
  attribute — valid resync sets `L=avail=true` per attribute
  (`avail=false` is never left standing for a resynced valid value).
- Current value `None`: prior `B`/`L` are kept and `avail=false`
  stands — a `None` during suppression neither resyncs nor clears the
  retained last valid value (§1's "`None` keeps prior B/L/avail=false").
- A suppressed value observed again after return is therefore no diff
  (`== B` after resync): no new candidate episode, and no trajectory
  contamination, because the suppressed observations never entered an
  episode's diff set or observation history in the first place.

Unknown/unavailable occupancy performs no resync and no suppression
(§1): edits diff against the pre-off baseline exactly as if vacancy
were unconfigured. The asymmetry mirrors safety (T2 §5): unknown
safety is fail-safe active, unknown occupancy is neutral.

## 3. Helper and script list: shapes, lengths, sole writers (CR-L3, CR2-N1/N11, CR3-N1; AC9)

The companion YAML helper package, per configured prefix, and the
equivalent UI provisioning (§6) provide the same names, types and
defaults. There is exactly one authoritative committed deadline
(`hold-until`) and no duplicate editable hold flag — derived
hold-active is a sensor computed from episode-open-or-committed-future
(T2 §1), and no `input_boolean` hold flag exists.

| Helper (per prefix) | Type / shape | Initial / sentinel | Sole writer |
|---|---|---|---|
| `hold-until` | `input_datetime`, date+time | cleared = `1970-01-01T00:00:00` exactly | guard (commit/release/startup only, T2 §1) |
| `last-edit` | `input_datetime`, date+time | epoch = never-edited only (§4) | guard |
| `attribution` | `input_text` | `none` …, incl. `attribution-pending` and `*-intent-matched-corroborated` labels (T1 §5) | guard |
| `guard-state` | `input_text` | protection token + discharge token (§4) | guard |
| `commanded-snapshot` | `input_text`, `min=0/max=255` | empty | guard (read-back checked, T1 §7) |
| `intent-slot-1..8` | `input_text`, `min=0/max=255` | empty | register script only (script sole-writer, §5) |
| `generation-seq` | `input_text`, decimal counter | `0` canonical (§5) | register script only |
| `generation-highwater` | `input_text`, `min=0/max=255` | empty = zero-history (§5) | register script only, at fresh mints |
| `release-request` | `input_boolean` | off; press stays on till consumed (T2 §4) | manual producer sets, guard resets off |
| `recalc-result` | `input_text` | empty | policy sole writer, guard sole clearer (T2 §7) |
| `probe` | `input_text`, `min=0/max=255` | empty | guard, probe-time only (§5) |
| `recirc-last-request` | `input_text` | `none` pre-first | guard/recirculation issuance (T4) |

Derived, not stored: hold-active sensor, plus sensors for committed
deadline, tentative-or-committed effective deadline, last edit and
last attribution. Occupancy and safety entities are referenced, not
owned, by this package. Length provisioning (CR3-N1): slots,
commanded-snapshot, probe and generation-highwater are mandated
`min=0/max=255` in YAML, in the UI instructions and in the
name-and-default table (a row per slot plus snapshot, probe and
highwater, each stating `min=0/max=255`); the platform default
`max=100` is non-conforming because over-length content is silently
dropped with no exception. Payload budgets that fit inside 255 are
the T1 fragment's subject (intent ≈174 chars field-present, snapshot
≈181, confirm ≈137, all under the 200 script cap).

The queued register script (queued mode, `max_runs` 8, aligned with
the 8 slots; ack/confirm runs share the same serial queue, T2 §8)
exposes four modes on one script entity: register, confirm, ack and
probe. Probe mode additionally performs the generation-seq
normalization of §5 — probe-normalize is the same probe mode invoked
pre-baseline, not a fifth mode. All slot mutations, generation-seq
writes and generation-highwater writes occur only inside script runs
(T1 §7–8); confirm and ack runs never write either generation helper.

## 4. Datetime, epoch sentinel, last-edit, visible state (CR2-N11, CR-L3; AC9)

Both `input_datetime` helpers mandate date+time; a time-only or
date-only shape is a probe config error and the item is degraded
(§5). The cleared `hold-until` is exactly `1970-01-01T00:00:00`,
treated as cleared under the state gates: startup release fires only
from `held`/`provisional+held`/`recalc-pending`/expired restarted
provisional, never from a bare epoch `idle`/`released` (T2 §1, §4).
Epoch service acceptance is a limitations-register spike: if the
epoch value is rejected at runtime, the mirror-and-retry rule (§5)
covers it; the mandated representation does not change. Last-edit
epoch means never-edited initial only — once written after an edit,
last-edit is never cleared and has no cleared sentinel after edit.

Last-edit is the observation time of the latest qualifying candidate
diff (the change that starts an episode or resets settle; a
periodic-discovered unseen change only — a re-observed
already-represented diff never updates last-edit or resets settle,
CR7-N1), plus vacancy-suppressed qualifying edits (§2, logged). C1
exception: a diff-set `None`→valid recovery with returned `== L`
restarts the settle timer but is NOT a new candidate observation —
last-edit and attribution candidate unchanged, recovery precedence
applying to settle only, never to last-edit; returned `!= L` is an
unseen candidate with last-edit = observation time (T1 §3). Fan-mode
and current-temperature observations never write last-edit. Last-edit
is written at provisional start, pre-verdict, and retained after
settle, stand-down and release; it derives the tentative instant only
while provisional and is display-only otherwise.

Visible state (R9/AC9): `attribution` carries the settled label incl.
`attribution-pending` while provisional and the
`*-intent-matched-corroborated` labels on corroborated stand-down
(T1 §5). `guard-state` encodes the protection token
(`idle`/`provisional`/`held`/`provisional+held`/`released`) separately
from the discharge token (`none`/`recalc-pending` + coalesced count +
correlation, T2 §2), so `released` and pending-with-count are visible
independently. Manual release is the `release-request` input_boolean:
the producer leaves the press on till the guard consumes the edge,
clears any deadline, and resets the helper off (T2 §4).

## 5. Probe discipline, generation helpers, operator reset, helper failure (CR2-N4, CR3-N1, CR12-N1/N2/N3, CR13-N1, OQ-GCANON; AC9)

### Startup probe — non-destructive, one stated exception (CR2-N4)

The startup probe is non-destructive and pre-baseline: (a) reads and
checks presence/readability of all required helpers — the slots,
`generation-seq`, `generation-highwater`, `recalc-result`,
`recirc-last-request`, the register script (all modes exist),
`recalc_action`, datetime shapes and `min=0/max=255` provisioning of
slots/snapshot/probe/highwater where checkable; (b) proves the write
path only on the probe helper: write a >100-char nonce (>100 probe
nonce), exact read-back, clear — the >100 length is what exposes a
non-conforming `max=100` helper whose silent truncation a short probe
would miss (CR3-N1), and the probe helper is the sole guard
probe-time write; (c) register ping: the probe flag validates script
existence and writes no slot/intent (ack-mode probe with a bogus
slot/payload no-ops `ack-superseded` by design if ever exercised;
ping preferred); (d) generation-seq canonicalization, the sole stated
exception below. Missing/unreadable/probe/script-ping/datetime/length
items are error-logged by name and set the degraded flag (§5,
helper-failure). Forbidden at probe time: any guard write — including
same-value writes — to hold-until, last-edit, slots, snapshot,
generation-seq, generation-highwater, guard-state, attribution,
release-request, recalc-result or recirc-last-request (side-effect
events); slot writes and both generation helpers are written only via
register-script modes, and the guard never writes seq/highwater in
any mode. Script sole-writer rows therefore read: guard writes none
of slots/generation-seq/generation-highwater, ever; writers never
write them either; the register script is the sole writer of all
three, and of generation-seq normalization in probe mode.

### generation-seq: 10-digit counter, exhaustion, normalization (CR12-N3, OQ-GCANON)

`generation-seq` is a register-script-owned decimal counter,
1–10 digits canonical after startup normalization, sole writer the
register script; it is not a slot and carries no payload. Probe
checks it readable and parseable as decimal ≤10 digits, all-digit:
missing/unparseable is a named config error with register fills
rejected until fixed; writes/read-backs in a mint run are exact
canonical comparisons, never integer-coerced. Exhaustion: at
`9999999999` the probe names `generation-exhausted` (generation-seq
exhausted-at-9999999999, probe-named) and mints are rejected no-wrap —
the counter never wraps to 0 and never mints a duplicate `g`.
Normalization (script probe-mode, canonical read-back, no-mint): if
the provisioned value is all-digit ≤10 digits with leading zeros
(length >1, first char `0`), the guard probe invokes register-script
probe mode exactly once pre-baseline, before any mint this startup;
the script (sole seq writer, inside its serial run) strips leading
zeros (all-zero → `0`), writes the canonical form, read-backs exact
and logs `generation-seq-normalized` (digit counts only, never
payload values). Already-canonical entails no write. A normalization
write/read-back failure, or a post-normalize non-canonical read, is a
named config error/degraded with fills rejected — never mint from a
non-canonical seq. This script-executed normalization is the sole
probe-time write to a protected helper, pre-baseline and pre-mint by
construction; the guard itself still writes nothing.

Seq-failure mint rejection (CR12-N3): a generation-seq write/read-back
failure inside a mint run rejects that mint detectably —
`generation-seq-write-failed`, writer unregistered, the sampled
canonical epoch `E` discarded (T1 §8), no fill/pass and no
highwater update, never a guessed pass, and no fill lands on a seq
persistence failure. The seq increment is persisted and read back
before the slot scan/fill within the same serial run, so a failed
persistence cannot leave a fill carrying an unpersisted `g`.

### generation-highwater: pair grammar, iff rows, defined operator reset (CR12-N1/N2, CR13-N1)

`generation-highwater` is a register-script-owned `input_text`
(`min=0/max=255`, worst case 21 chars) holding exactly one canonical
pair `<epoch>:<maxg>` — single colon, no spaces/labels, each field
canonical decimal ≤10 digits; sole writer the register script at
fresh mints only (confirm and ack runs never write it; guard and
writers never write it); it is not a slot and carries no expected
values. Canonical pair grammar (CR13-N1): `epoch>0 iff maxg>0`. The
only zero-history values are the EMPTY string, logically (0,0), and
the canonical sentinel pair `0:0`; fresh helpers start empty. Probe
rows asserted (AC9/T3): empty pass; `0:0` pass (zero-history — probe
passes with no probe write to this helper, and the first fresh mint
writes the canonical pair); `0:5` reject
`generation-highwater-unparseable` (0:5 iff row); `5:0` reject
`generation-highwater-unparseable` (5:0 iff row); `5:1` pass (5:1 iff
row). Any other non-empty unparseable/non-canonical/over-bound
(>255)/iff-violating content — incl. `0:<maxg>=1` and
`<epoch>=1:0` spellings — is the named
`generation-highwater-unparseable` config error with register/confirm
fills rejected until fixed by the defined operator reset below,
never coerced into a pass that would silently disable the M2
same-second guard (T1 §8). The pair is never pruned or expired by any
actor; fresh mints overwrite it only with epoch (canonical `E`) ≥
recorded epoch, so a clock regression below the recorded epoch fails
registration closed (T2 §7).

Defined operator reset — design clause reproduced in full: set the
helper to the empty string (preferred) or canonical `0:0` ONLY when
the script clock now is beyond recorded epoch + TTL (the epoch read
from the helper before clearing; when the damaged content has no
readable epoch, only when now exceeds every slot-standing r + TTL)
AND every prior identity is dead (all slots empty or expired-unswept,
no live pending intent or buffered orphan within TTL at reset). The
reset deliberately surrenders same-second M2 history, so the horizon
precondition is what keeps a post-reset mint from exactly repeating a
still-actionable predecessor (post-reset mints carry a fresh canonical
epoch `E` > every pre-reset `r_reg`); guard/writers never perform
this reset write — it is an operator action on the helper, after
which probe re-validates the empty/`0:0` zero-history pass. This
full design precondition (recorded-epoch+TTL horizon, slots
empty/expired, no-readable-epoch fallback: every slot-standing
`r` + TTL, and no live pending intent or buffered orphan within TTL)
governs over AC9's narrower summary ("only when now exceeds recorded
epoch+TTL with all slots empty/expired").

### Helper failure and degraded mirror (CR-M5)

Any helper write failure: error log naming the helper, the in-memory
mirror is authoritative, and the write is retried on each subsequent
guard event till success or superseded by release. A failed commit
still protects in memory at the tentative instant; a failed
release-consumption leaves state `released`-or-pending with no
duplicate discharge this run, reattempted next event/periodic. Slot
fill or snapshot read-back mismatch is this same write-failure
variant (T1 §7). A generation-highwater pair write/read-back failure
inside a mint run rejects that mint detectably
(`generation-highwater-rejected`, writer unregistered, no fill/pass),
never a guessed pass. Degraded probe state is fail-closed: the mirror
(committed deadline else none, last-edit else none, guard state,
pending obligation, episode state, per-attribute `B`/`L`/`avail`) is
authoritative; protection stands in memory, suppression follows the
mirror, and the restarted missing-last-edit rule applies (T2 §1).
When the registration medium itself is unavailable, registration is
impossible (writers unregistered/uncorroborated), the guard re-probes
read-only per event, and discharges pending obligations when the
medium returns. Helper failure never blocks
classification/provisional/vacancy/safety — protection degrades to
the mirror, never to unprotected.

## 6. YAML/UI equivalence by name-and-default table (CR-L3, CR3-N1; AC9)

One name-and-default table governs both provisioning paths: YAML
package and UI instructions state identical names, types, shapes,
initials and defaults, including date+time on both datetime helpers
and `min=0/max=255` on slots, snapshot, probe and highwater. The
generation-seq row states: `input_text` decimal counter, initial `0`
canonical, 1–10 digits, sole writer the register script, exhaustion
at `9999999999` rejected no-wrap (§5). The generation-highwater row
states: `input_text` `min=0/max=255`, initial empty = valid
zero-history, probe passes with no write to it, first fresh mint
writes the canonical pair, pair grammar `epoch>0 iff maxg>0` stated
in the row, worst case 21 chars, sole writer the register script at
fresh mints only (§5). Script rows state the queued register script
(`max_runs` 8) with probe/register/confirm/ack modes — probe mode
including the exactly-once seq normalization — equivalently
provisioned with the 8 slot helpers; read-back rows state slot fill,
snapshot and seq/highwater write+exact-read-back verification
(§5, T1 §7). Equivalence is by this table: same names/defaults on
both paths, one committed deadline, no duplicate editable hold flag,
derived hold-active as the only hold-activity signal.


---

# Recirculation — non-normative exposition

> Scope and status. This fragment is non-normative exposition only. It
> restates, in explanatory form, planner-owned semantics in the canonical
> spec `manual-climate-override` revision r14, design section
> "Recirculation (CR-H6, CR2-N6, CR3-N6)", and acceptance AC10, AC11,
> AC12, AC13 (ticket 01, R10–R13), continuing T1
> `classification-and-registration.md` and T2
> `lifecycle-release-safety.md`. It originates no semantics, widens none,
> and contradicts none; where wording here and the spec differ, the spec
> governs. It describes no implementation, no deployment, no live
> inventory and makes no physical-device or runtime proof claim
> (R16 / AC16). OT10 named below is a future planned scenario, not an
> executed result. The superseded duty-cycle and live-controller
> readings from unverified research input are not used anywhere here:
> 60 and 0 are request values (section 4), never durations of an
> on/off cycle the guard interprets.

## 1. Separable boundary and the request surface (AC10, AC13)

Recirculation is a separable module sharing exactly two things with
the hold guard: the derived `hold-active` signal and the
`protection-ended` signal (section 7). It is not a setpoint path: it
never writes the climate entity, the committed hold deadline, or any
classification input, and hold classification never reads recirculation
state back. That separation is the boundary the spec names
"separable recirculation" (R10).

**Demand inputs.** Each demand entry is a configured entity plus an
on-state mapping (`entity` + `on_state`). Defaults: `binary_sensor`,
`switch` and `fan` entries treat `on` as the on-state. Any other
domain needs an explicit `on_state`, else the entry is probe-disabled
with a probe error. The explicit off-state for a domain is the
complement of its on-state, and only an explicit off-state counts
toward confirmed all-off (section 3).

**Disabled entries count as unknown (CR3-N6).** A disabled demand
entry is unknown for every demand predicate: it is never known-on,
never explicit-off, it cancels a pending all-off confirmation exactly
like an unknown entry, and it never confirms all-off. If every entry
is disabled or unknown, all-off is therefore never confirmed. This is
the mirror image of the safety predicate (T2): there, unknown blocks
discharge; here, unknown/disabled blocks only the all-off
confirmation, never a known-on issuance and never retention
(section 5).

**Action targets.** Each target entry is the entire request surface:

| Field | Requirement |
|---|---|
| target entity | required |
| action (`domain.service` or script entity) | required |
| `request_parameter` | required — one numeric parameter receiving the request minutes |
| `static_parameters` | optional, passed verbatim |
| `fan_only_safe` | bool, default `false` (section 6) |

Issuance calls the action with the static parameters overridden by
`request_parameter` = the request value (on-minutes or 0). A missing
required field makes that entry probe-disabled (probe-disabled entry
error); it issues nothing. The guard cannot inspect what an external
action ultimately writes (section 6).

**Runtime defaults and validation (AC13).** On-minutes default 60,
valid only when `>= 1`; a configured on-minutes `< 1` disables the
module with a startup error and issues nothing. Off default 0.
All-off debounce defaults to 60 s and is configurable (AD-3 in the
spec evidence).

## 2. OR demand, both-edge reevaluation, episode timer (AC10, AC13)

Demand is a logical OR across the selected demand entries: any single
known-on entry establishes confirmed demand. Demand is reevaluated on
both edges of every entry — an entry becoming known-on and an entry
leaving known-on (to explicit off, unknown, or disabled) each trigger
one reevaluation of the OR predicate — plus at startup, at timer
expiry, and once per `protection-ended` id (sections 5, 7, 8). No
edge is privileged: the all-off side is gated by debounce and the
disabled=unknown rule (section 3), the on side is not.

On confirmed demand the module issues the on request once:
`request_parameter` = configured on-minutes (default 60), and starts
the per-request episode timer for that many minutes. The timer
belongs to the current request episode; it is not a duty cycle — the
module issues a request value and lets the downstream action own the
duration it represents (section 4).

**Expiry outcomes.** When the episode timer expires, demand is
reevaluated once:

- **Expiry + confirmed demand:** renewal — re-issue the on request
  (same configured minutes) and restart the episode timer. Renewal
  while demand persists is continuous with-demand behaviour (AD-5),
  and each renewal re-issues by design even though the value equals
  the last issued value (dedup exemption, §4).
- **Expiry + unknown/disabled demand:** issue nothing, and mark the
  episode expired-unknown. The next known-on observation is a fresh
  issue: on request plus a restarted timer, not a renewal of the
  expired-unknown episode.
- **Expiry + confirmed all-off:** no renewal; the all-off path
  (section 3) governs, still subject to its debounce/dedup rules.

Expiry is a reevaluation trigger only; it never by itself issues the
0 request, and it never releases or otherwise touches hold state.

## 3. Confirmed all-off, debounce, and the 0 request (AC10, AC13)

**Confirmed all-off** is a strict predicate: every *enabled* entry is
in its explicit off-state **and** there is no disabled entry and no
unknown entry. Any known-on, unknown, or disabled entry defeats it.

The predicate must be **sustained for the all-off debounce** (default
60 s, configurable, AD-3) before anything is issued:

- Any known-on, unknown, or disabled observation during the debounce
  cancels the pending confirmation. The next all-known-off observation
  restarts the debounce from scratch; partial progress never carries
  across a cancellation.
- Only when the full debounce elapses with confirmed all-off
  continuously true does the module issue the off request:
  `request_parameter` = 0 (the configured off value, default 0),
  exactly once.
- While all-off persists after that issuance, nothing is reissued:
  no repeated 0 at debounce intervals, no repeated 0 at timer ticks,
  no 0 merely because the predicate is re-observed. A later confirmed
  demand followed by a later confirmed all-off is a new episode and
  may issue its own single 0 after its own debounce.

**0-semantics.** `0` in the request means stop now: it is a
downstream stop-now contract on the receiving action, issued once
and then stopped — not a duration, not a throttle instruction, and
not one half of an interpreted on/off duty cycle. A target action
that receives the request parameter but does not interpret 0 as
stop-now (a non-interpreting target) is non-conforming under this
contract; whether a given downstream action honours it is
unverifiable from the guard's side and is named in the limitations
register (T5), never claimed as proven here.

## 4. Dedup by last requested value, renewals exempt (AC10)

Every issuance is deduplicated against the last issued request value:
an issuance whose value equals the last issued value is suppressed
and logged as a suppression. The two renewal paths are the only
exemptions, and both re-issue `on` by design (noted here with their
sections so the dedup rule never reads as absolute):

1. **Episode renewal** (§2): timer expiry with confirmed demand
   re-issues the on value and restarts the timer, even though it
   equals the last issued value.
2. **Protection-ended known-on renewal** (§8): a known-on reevaluation
   once per protection-ended id issues on and renews the timer,
   exempt from last-value dedup — a persisted last request already
   equal to `on` does not suppress it.

The 0 path has no renewal exemption: confirmed all-off after debounce
issues 0 once (subject to dedup against a last issued 0), and
protection-ended confirmed all-off `0`-dedup is explicitly unchanged
(§8). Every issuance and every suppression is logged — suppression is
observable, never silent.

## 5. Persistence, unknown retention, plain startup (AC12, AC10)

**Persisted last request.** Every issuance writes `recirc-last-request`
(`on` / `off` / `none` before the first issuance). It survives
restart, like the committed deadline and the slots (T2 §persisted
list). It is the sole memory the unknown path retains: under unknown
or disabled-only demand the persisted value is kept unchanged, no
action call is made, no timer runs, and nothing is inferred about
actual downstream device state from the retained value.

**Startup reconciliation (plain startup).** At startup the module
reevaluates demand once, with the persisted value deciding duplicates:

- **Known-on:** the episode timer starts. The on request issues only
  if the persisted last request differs from `on`; if persisted `= on`
  it is a renew with no duplicate issuance, logged as reconciled.
  (Plain startup is *not* a protection-ended renewal — the dedup
  exemption in §4 does not apply here; the startup-release path in §8
  is the exempt one.)
- **Confirmed all-off:** the debounce runs; the 0 request issues after
  it only unless persisted `= off` already.
- **Unknown/disabled-only:** retain the persisted last request (or
  `none`), issue nothing, start no timer, until a known-on
  observation establishes demand (§2). A disabled-only configuration
  behaves exactly like unknown-only here (CR3-N6 retention).
- **No remembered request (`none`) + no known-on:** nothing is issued
  — there is no remembered setting to retain and no command to send.

This is AC12's observable core: unknown/disabled demand produces zero
action calls and an unchanged persisted `recirc-last-request`; known-on
establishes demand; plain startup with persisted `on` starts the timer
with no duplicate issuance.

## 6. Hold interaction: pause and fan-only-safe (AC11)

While hold protection stands (provisional or committed — the derived
`hold-active` signal the module shares, §1):

- **Non-fan-only-safe targets pause.** No issuance (neither on nor 0),
  no renewal, and the episode timer is paused: it neither fires nor
  extends while paused. The last requested value is retained
  unchanged (persisted `recirc-last-request` untouched), so the
  post-hold reconciliation in §8 starts from the pre-hold request,
  not from an assumption.
- **Explicitly fan-only-safe targets may continue.** A target declared
  `fan_only_safe = true` (the contract is: the action writes
  `fan_mode` only) follows the normal rules of §2–§4 during a hold —
  confirmed demand issues, renewal re-issues, confirmed all-off
  debounces and issues its single 0, dedup applies as usual. The
  declaration is the operator's contract statement; the guard cannot
  inspect the external action's body, so a misdeclared fan-only-safe
  action that in fact writes setpoints is an unverified risk named in
  the limitations register (T5), not a guard-detectable fault and
  never a silent pass.

Pause ends exactly when protection ends, which is the single
transition that emits `protection-ended` (§8); the reconciliation
there is how a paused module resumes, once per id.

## 7. Protection-ended: the once-per-event signal (AC11, AC10)

Hold-active falling is a discrete event, not a level. The guard emits
exactly one `protection-ended` signal per protection-end event,
carrying the event time, a reason code, and a unique id. The signal
fires on exactly two event kinds:

**(a) Hold-active true-to-false.** Derived active goes from true to
false, by any of: a corroborated rule-1 stand-down (T1 §5); a
corroborated rule-0 safety-only discard leaving no remainder; or
release consumption of the protection (manual release, vacancy
cancellation, committed expiry — T2's four release events), including
the CR3-N4 composite case where a committed deadline expired during an
open episode, was consumed and its discharge deferred, and the episode
then stands down corroborated with nothing committed standing: the
true-to-false edge is that stand-down, and it emits the signal once.
(A settle that *commits* a new deadline as the episode closes is not a
false edge — active never fell — and emits nothing; T2 §CR3-N4.)

**(b) Startup-release.** Startup reconciliation consumes an expired
committed deadline (while held / provisional+held / recalc-pending) or
an expired restarted provisional episode (T2 release event 4), and
emits `protection-ended` with reason `startup-release` — even though
hold-active was already false at startup and no in-run true-to-false
edge occurred. The reason code is how the module distinguishes this
from a plain startup (§5).

**Never emitted** by: a safety predicate clearing on its own (safety
clearing defers no recirc signal and triggers no recirc reevaluation);
a baseline (re)establishment or reconnect resync; a plain startup with
no expired protection to consume; a schedule boundary (which never
releases holds either, T2). A safety-deferred discharge does not delay
the signal: protection has ended when hold-active falls, regardless of
whether the recalc discharge is still pending behind safety (T2 §4).

**Once per id.** The module reevaluates demand once per signal id.
A redelivery of the same id (duplicate queued event, restart replay of
a persisted in-flight signal) is suppressed: no second reevaluation,
no second issuance, no second renewal. A *new* protection-end event
carries a *new* id and reconciles again, once.

## 8. Protection-ended and startup reconciliation in the module (AC11, AC12, AC10)

On each fresh protection-ended id the module reevaluates demand
exactly once, per the current predicate at that moment:

- **Known-on:** issue `on` and renew (restart) the episode timer,
  **exempt from last-value dedup** — a persisted last request already
  equal to `on` does not suppress this issuance (§4 exemption 2).
  This is the "startup-release exemption" in its general form: the
  startup-release variant (§5 contrast) renews exactly once even with
  a persisted 60/`on`. The issuance and timer are also the resume
  point after a §6 hold pause.
- **Confirmed all-off:** start the all-off debounce (§3); if it
  completes uninterrupted, issue 0 subject to unchanged dedup — a
  persisted last request already `off` suppresses it, logged. The
  protection-ended edge does not waive the debounce and does not waive
  0-dedup.
- **Unknown/disabled:** retain `recirc-last-request`, issue nothing,
  start no timer — the §5 unknown-retention rule, unchanged by the
  signal. Unknown retention is never overridden by a signal; only a
  later known-on establishes demand.

Non-fan-only-safe targets paused during the hold reconcile here (and
only here); fan-only-safe targets that continued during the hold are
still reevaluated once per id — for them the signal is one more
reevaluation trigger, dedup-exempt only on the known-on renewal branch
as above, never a second issuance for the same demand state beyond
that renewal.

## 9. OT10 traceability walkthrough (future scenario, AC10–AC13)

OT10 is the planned recirc oracle; this section maps its steps to the
rules above so T6 can assert them. Nothing here is an executed result,
and no step asserts anything about a physical device — counts and
request values only.

1. *Startup, unknown demand, persisted `none`:* no issuance, no timer,
   `recirc-last-request` stays `none` (§5). Zero action calls.
2. *Persisted `60`/`on`, demand still unknown:* retained unchanged, no
   call, no timer, until known-on (§5). Zero action calls.
3. *Plain startup, known-on, persisted differs from `on`:* timer
   starts and the on request issues once with
   `request_parameter` = configured on-minutes (§5). If persisted
   `= on` instead: timer starts, no duplicate issuance, logged
   reconciled (§5) — and this is *not* the dedup-exempt renewal.
4. *Startup-release (expired committed consumed at startup),
   persisted `on`, known-on:* exactly one renewal issuance of the on
   value plus timer restart, exempt from dedup (§7b, §8). One
   protection-ended emission, reason `startup-release`.
5. *Unknown flap during demand:* a known-on → unknown → known-on
   sequence issues nothing extra on the unknown leg (retention, §5);
   the returning known-on establishes demand again per §2/§5.
6. *Episode expiry with demand confirmed:* renewal re-issues the on
   value and restarts the timer (§2, §4 exemption 1). Expiry with
   unknown demand instead: nothing issued, episode marked
   expired-unknown, next known-on is a fresh issue (§2).
7. *Confirmed all-off:* the 60 s debounce runs; an unknown or
   known-on flap during it cancels and restarts it (§3); on clean
   completion exactly one `request_parameter = 0` issuance, and no
   reissue while all-off persists (§3). The 0 request is the stop-now
   value, not a duty-cycle reading (§3, AC13).
8. *Disabled entry step (CR3-N6):* with every enabled entry explicit
   off but one entry disabled (probe-disabled), confirmed all-off is
   never satisfied: no 0 is issued, any pending confirmation is
   cancelled exactly as by an unknown entry, and the persisted last
   request is retained (§1, §3). All-disabled/unknown likewise never
   confirms all-off regardless of debounce length.
9. *Duplicate suppression:* a reevaluation whose value equals the
   last issued value (outside the two renewal exemptions) issues
   nothing and logs the suppression (§4).
10. *Hold pause:* under hold-active, non-fan-only-safe targets issue
    nothing and their timers pause with the last request retained;
    a fan-only-safe target continues under §2–§4 (§6). A misdeclared
    fan-only-safe action is asserted only as the named unverified
    risk, never as detected behaviour (§6).
11. *Protection-ended:* the true-to-false edge (including the
    CR3-N4 expiry-consumed-then-stand-down case) emits exactly one
    signal with a unique id; known-on reconciles once per id with a
    dedup-exempt renewal issuance; confirmed-all-off starts the
    debounce with 0-dedup unchanged; unknown/disabled retains with no
    call (§7, §8). Safety-clear alone, baseline establishment, and
    plain startup with no expired protection emit nothing (§7).
12. *Redelivery:* re-delivering the same protection-ended id produces
    no second reevaluation and no second issuance (§7).
13. *Validation:* `on < 1` is a startup error disabling the module
    with zero issuances (§1, AC13); under default configuration the
    issued on value equals 60 and the cleared value equals 0 exactly
    once (§2, §3, AC13).

All else degrades to retention or logged suppression — never to an
invented issuance, never to a 0 under unknown/disabled demand, and
nothing in this fragment claims implementation, deployment, live
inventory, or physical-device proof (R16 / AC16).


---

# Units and limitations — non-normative exposition

> Scope and status. This fragment is non-normative exposition only. It
> restates, in explanatory form, planner-owned semantics in the
> canonical spec `manual-climate-override` revision r14, design
> sections "Units" and "Limitations register", and acceptance AC14
> (ticket 01, R14/R16), continuing the T1 fragment
> `classification-and-registration.md`. It originates no semantics,
> widens none, contradicts none; where wording here and the spec
> differ, the spec governs. It describes no implementation, no
> deployment, no live inventory and makes no physical-device or
> runtime proof claim (R16 / AC16). Test oracles named here (OT1,
> OT12) are future planned scenarios, not executed results.

## 1. Unit equality and rounding (AC14/CR7-N3)

Equality is over reported numerics and mode strings exactly as
reported by the configured climate entity: the guard never converts,
rounds, clamps, or assumes a unit. Fahrenheit and Celsius instances
therefore behave identically only in the sense below; timers are
unit-independent.

Echo and intent matching use exact reported-value equality over the
effective diff set (CR3-N3 declared-at-baseline tolerance, section 2).
No tolerance band and no unit conversion are applied anywhere.

C/F parity is claimed only for exact-representable scenarios:
configured, intermediate and reported values are all exactly
representable, with exact reported-value equality in both units and a
clean trajectory. Outcomes are then identical, with only the
configured values differing (OT12 exact-representable parity
assertion; OT12 proves this case only, no universal C/F parity).

Coarse-intermediate rounding exception (CR7-N3): Fahrenheit's coarse
granularity can make an intermediate reported value fail exact
equality or the clean-trajectory test (every observation of a judged
key must be baseline-or-expected). The consequence is the fail-safe
degradation, not a wrong stand-down: the episode settles unattributed
and arms protection instead of standing down cleanly. This is a named
legitimate divergence from the Celsius counterpart, not a parity
failure; OT12 covers both branches (exact-representable parity and
the rounding-exception fail-safe assertion).

## 2. Effective-set tolerance (CR3-N3)

Matching is over the effective expected set, not the raw declared
set: expected keys settled != baseline and exactly expected. Keys a
writer declared but that are unchanged at exactly baseline are
tolerated and excluded from the effective set (declared-at-baseline
tolerance, both rule 0 safety strip and rule 1). The tolerated key
contributes no stripped key and no diff-set entry. Trajectory
cleanliness is still required over judged keys, and a foreign
excursion on a declared key makes the match ineligible. Writer
guidance remains declare-only-changed; the tolerance exists so a
routine range write declaring an already-matching bound (or the
recalc script's own registration) still matches.

## 3. Snapshot tradeoff (diagnostic only)

The persisted commanded snapshot is diagnostic-only: a settled value
equal to the snapshot, with no eligible corroborated intent, commits
unattributed and never stands down (rule 3). Snapshot retention never
extends an intent TTL. The named tradeoff: a slow but legitimate
policy writer whose echo arrives after its intent expired, or whose
intent was never corroborated, may arm protection against itself and
remain suppressed/starved until expiry or manual release. That cost
is accepted as the price of never standing down on snapshot equality
alone; snapshot equality is consistency evidence, never writer proof.

## 4. Corroboration limitation (C3/C3-GEN/C3-GEN-ID)

Stand-down requires a same-quadruple confirm record — `(w,k,g,r_reg)`,
with `rr` echoing `r_reg` — ingested before settle evaluation,
unexpired under the intent's original TTL, unconsumed. Confirm
proves writer execution plus a completed climate-write attempt
(attempt semantics; labels say matched-corroborated), not sole
causation of the first state change.

Consequences, each fail-safe false-hold rather than false stand-down:

- Uncorroborated writer false-hold: writers that do not implement
  confirm (legacy/manual slot fills, confirms without `g` or without
  `rr`, confirms with non-canonical `g`/`rr`) never corroborate. Their
  clean echo commits unattributed with protection retained until
  expiry or manual release. There is no coincidence stand-down: a
  coincidental user edit to the expected value, without the matching
  writer's same-quadruple confirm, never stands down. This supersedes
  the earlier CR3-N5 stand-down exception.
- Stale-generation / stale-stamp confirm rejection: a delayed confirm
  for expired/consumed/evicted predecessor A (`g_A,r_A`) never
  corroborates reused-`(w,k)` live B (`g_B,r_B`), however clean B's
  trajectory — `(w,k)` reuse never inherits predecessor corroboration.
  A restored-counter remint reusing `g_A` at a fresh later epoch
  `r_B` is likewise quadruple-mismatched by a stale `(g_A,r_A)`
  confirm (stale-generation and stale-stamp rejection,
  `confirm-generation-rejected`, ack-discarded).
- Duplicate-mint rejection M1/M2: slot-visible duplicate mints are
  rejected by M1 (candidate `g` equals the `g` of any slot-standing
  record, intent or confirm). Same-canonical-epoch pair-maxg
  duplicates are rejected by M2: canonical mint epoch E == recorded epoch with candidate `g <= recorded maxg`, or canonical mint epoch
  E below recorded epoch (clock regression). Rejection is detectable,
  writer unregistered, seq increment consumed as a gap, sampled E
  discarded, pair byte-unchanged — never a wrap or reuse.
- Pair-only bound (CR12-N1): generation-highwater holds exactly one
  canonical `epoch:maxg` pair, worst case 21 chars (<=10 epoch digits
  + colon + <=10 maxg digits) under its 255 bound, at any
  writer/mint count within a TTL window, never pruned. There is no
  overflow-by-count rejection path in r13/r14 because pair length is
  count-independent.
- Identity-nonrepeat window, no same-second exception: the operation
  identity `(w,k,g,r_reg)` must not repeat while any predecessor
  intent, confirm, orphan buffer entry, or ack for it remains
  actionable. Because `r_reg` is the run's single canonical mint
  epoch E (sampled exactly once before dedup and seq persistence),
  an exact repeat necessarily has candidate E == predecessor `r_reg`
  and is caught by same-epoch M2, or E < recorded epoch by
  clock-regression M2; at a later epoch `r_reg` differs and quadruple
  corroboration distinguishes it. No same-second exception remains —
  the restored r11 bounded same-second residual is superseded.
- full-lineage rollback boundary: the sole named boundary is a full
  lineage rollback rewinding seq + highwater + slots + snapshot
  together. That equally rewinds/erases predecessor evidence (guard
  orphan memory is cleared on restart), so no actionable predecessor
  survives in restored state to corroborate falsely. A seq-only
  restore is not this boundary: it is rejected by M1/M2.
- Clock-regression fail-closed cost: while a mint run's canonical
  mint epoch E is below the recorded highwater epoch, registration
  rejects fail-closed (M2; `E == 0` likewise rejects
  `generation-highwater-rejected` and never writes `0:<g>`). Holds
  and deadlines keep their backward-clock extends semantics;
  registration resumes when a later run samples E at or above the
  recorded epoch. Highwater-unparseable states (including the
  iff-grammar rejects, section 5) also reject mints fail-closed until
  the defined operator reset — visible false-hold cost, never a
  coerced pass.
- Seq-persistence failure (CR12-N3/C3-GEN-ID): seq write/read-back
  failure inside a mint run rejects that mint
  (`generation-seq-write-failed`): no fill, no pass/`(g,r_reg)`, no
  highwater update, and the sampled canonical epoch E is discarded
  with the highwater byte-unchanged. Every retry is a new serial run
  taking a fresh E sample; a landed-but-unreadable write is a consumed
  gap, never an issued identity. A compliant writer lands no climate
  write on this failure and treats itself unregistered.

## 5. Pair grammar, zero-history and reset cost (CR13-N1/CR12-N1/N2)

Canonical pair grammar: `epoch>0 iff maxg>0`. The only zero-history
values are the EMPTY string and the canonical sentinel `0:0`, both
logically `(0,0)`; empty-highwater zero-history is a probe pass with
no probe write, and the first fresh mint writes the canonical pair
(CR12-N2). Shape-canonical but impossible pairings are
`generation-highwater-unparseable` rejects at probe and at
mint/confirm parse-checks, never coerced and never disabling M2:
rows `0:0` pass / `0:5` reject (`0:<maxg>=1`) / `5:0` reject
(`<epoch>=1:0`) / `5:1` pass. Cost of the unparseable/reset state:
fills are rejected fail-closed (false-hold class, visible probe/log
naming) until the defined operator reset — set empty (preferred) or
`0:0` only when script now is beyond the recorded epoch + TTL (or
beyond every slot-standing `r` + TTL when no epoch is readable) and
slots are empty. No overflow-by-count event exists.

## 6. Dedup limitations (CR10-N1, CR11-N1)

CR10-N1 dedup stale-stamp limitation: the register dedup scan
considers only unexpired, still-standing intent records (`cf`
absent) at canonical epoch E, matched by `k`, first wins. Confirm
records and expired-unswept intents are never dedup targets and their
stale `(g,r)` is never returned as a pass; a confirm-occupied slot
therefore mints fresh B returning `(g_B,r_B)` asserted != the stale
confirm stamp.

CR11-N1 consumed-window residual: dedup is slot-view only and cannot
see guard settle consumption across queues. A guard-consumed intent
whose ack-clear has not yet executed (dropped/delayed ack, recovered
by periodic re-request) still dedup-matches by `k` and returns the
consumed stamp as a pass. The complying writer's write then lands
unattributed and its consumed confirm is rejected — false-hold only
(until expiry/manual release), never false stand-down and never a
second corroboration (OT1 oracle). The window is bounded: it opens
at guard consumption and closes at the earliest of ack-clear
execution, slot eviction/replacement, or intent expiry.

## 7. Canonical-form limitation (OQ-GCANON)

Every generation/stamp field (`g`, `r`, `rr`, generation-seq,
highwater fields) must be canonical decimal — exactly `0`, or a
nonzero digit followed by digits; `g`/`r`/`rr`/seq <=10 digits,
minted `g >= 1` — and all comparisons are exact string comparisons
on validated canonical forms. Non-canonical fields (leading zeros,
`g=0`, empty, non-digit, over 10 digits) are malformed at ingestion
and ack-discarded, never integer-coerced into equality; the affected
writer is unregistered/uncorroborated fail-safe. Sole stated
normalization exception: a provisioned leading-zero generation-seq
is normalized at startup probe by one pre-baseline script probe-mode
invocation (script sole seq writer; unparseable/over-10-digit seq is
a named config error with fills rejected; exhausted at `9999999999`
mints rejected no-wrap).

## 8. C2 empty-slot bound

Crash bound (C2): an ack-cleared slot is unrecoverable by scan — the
guard cannot reconstruct an intent from an empty slot. If a crash
after ack-clear and before settle also lost the ingested mirror,
stand-down eligibility is lost and the episode commits unattributed:
fail-safe, never false stand-down. Crash before the ack request/run,
or mid-ack, is instead recovered by scan re-ingestion / exact-match
re-ack of the still-standing payload.

## 9. Remaining limitations register (each with consequence)

- Integration-dependent attribution / writer-context availability:
  trigger-context manual confirmation exists only when the integration
  supplies a user identifier; absence is never proof. Corroboration
  via confirm record does not depend on writer-context availability.
  Unverified here (later-ticket spike); degradation is unattributed.
- Optional safety/entity mapping gaps: unknown-safety is treated as
  active — unknown/unavailable/None/missing or unmapped safety defers
  discharge indefinitely (visible pending + error per retry) and never
  cancels or extends a committed deadline. Permanently unknown safety
  therefore holds release pending until it clears or a human acts.
- Dropped runs: no never-dropped claim. A dropped register run leaves
  the writer unregistered (fail-safe unattributed); a dropped confirm
  run leaves the write uncorroborated (false-hold); a dropped ack run
  is recovered by periodic re-request. An intra-interval safety pulse
  may miss its log line, and periodic re-diff/slot-scan ordering
  (CR3-N2) bounds recovery to the periodic interval subject to
  ordering limits.
- Epoch sentinel spike: the cleared hold-until sentinel is exactly
  `1970-01-01T00:00:00` (date+time mandated). Runtime acceptance of
  the epoch value is unverified; rejection degrades to mirror-retry
  behaviour (mirror authoritative, retry on subsequent guard events),
  never to a shortened or invented deadline.
- Length provisioning spike (CR3-N1): slots, commanded-snapshot and
  probe helpers are mandated `min=0/max=255` in YAML, UI instructions
  and the name-and-default table; provisioning/UI exposure itself is
  unverified. A non-conforming default `max=100` silently drops
  over-length payloads at the helper, which the script fill/snapshot
  read-back detects as a visible failure (writer unregistered /
  snapshot unverified) rather than a silent pass.
- Recalc honesty: policy recalculation outcomes are trusted only via
  matched correlation + result; silence is timeout-bounded and a
  false `ok` is a visible policy defect under its correlation id.
  Discharge remains repeat-safe, never exactly-once across crashes.
- Sensor latency: hold-active propagation lag bounds attribution
  exclusion — a raced ordinary write after episode start cannot stand
  down and, unless quadruple-corroborated matched, its transitions
  count for attribution; lag delays stand-down, never shortens a hold.
- Slot integrity vs bypass writers: nonparticipants cannot be blocked;
  only schema-valid stamped slot entries ingest. Ineligible or
  uncorroborated evidence degrades unattributed-armed, never
  falsely-policy. Out-of-contract writes to seq/highwater by
  non-script actors void the sole-writer premise and degrade
  fail-safe only insofar as execution-time re-reads reject
  unparseable/non-canonical content.
- Downstream and fan-only-safe internals: whether a downstream action
  honours `request_parameter` and the 0 stop-now contract, and what a
  declared fan-only-safe action actually writes, are contract-specified
  but unverifiable here; a misdeclared fan-only-safe action writing
  setpoints is an unverified risk the guard cannot inspect.
- Deep clock changes beyond mint regression: backward jumps extend
  holds/deadlines (fail-safe), forward jumps expire/reconcile at the
  next check; both are documented behaviour, not proof of wall-clock
  sanity.

All else degrades unattributed-armed, never falsely-policy or
falsely-manual, and nothing in this fragment claims implementation,
deployment, live inventory, or physical-device proof (R16/AC16).


---

# Test matrix — non-normative exposition

> Scope and status. This fragment is non-normative exposition only. It
> restates, in explanatory form, planner-owned semantics in the canonical
> spec `manual-climate-override` revision r14, design section
> "Test matrix (future scenarios, none executed/claimed)" and "Lifecycle,
> concurrency, failure" schedules (a)–(m), tasks T6 and acceptance AC15
> (ticket 01), continuing T1–T5, T7 fragments. It originates no semantics,
> widens none, and contradicts none; where wording here and the spec
> differ, the spec governs. Every row below is a **future/planned
> scenario**: schedules are fixtures to be built, expected outcomes are
> assertions to be checked in that future run. No row is an executed
> result, no pass is claimed, and this fragment describes no
> implementation, deployment, live inventory, or physical-device proof
> (R16 / AC16). Terms are spec terms cited by their anchors.

## 0. How to read this matrix

Columns: `ID` (spec OT label or extension row), `Schedule (future/planned
steps)`, `Expected outcome (to be asserted if run)`, `ACs` (bound
acceptance IDs). Settle = settle window expiry over the whole verdict
episode (CR-M4); committed = attribution time + hold minutes (default
120); tentative = last-edit + hold, never written to the committed
helper. "Stand-down" means corroborated rule-0/rule-1 only (C3): a
same-quadruple `(w,k,g,r_reg)` confirm ingested pre-settle against a
live pending intent. Window/TTL defaults are spec terms (intent TTL,
settle window); fixtures use deterministic clocks.

## 1. OT1 family — registration, corroboration, generation

| ID | Schedule (future/planned) | Expected outcome (to be asserted) | ACs |
|---|---|---|---|
| OT1 clean corroborated | Register (script returns `(g,r_reg)`), climate write returns, same-quadruple confirm ingests pre-settle, clean baseline-to-expected trajectory | No commit write, intent consumed once, ack-cleared via ack mode exact-generation; payload budgets ≤200 (worst intent ~174, confirm ~137 with `g`+`rr`, snapshot ~181 no `g`/`rr`, generation-highwater pair worst 21 chars under 255 — CR12-N1) | AC3, AC5 |
| OT1 uncorroborated clean echo | As above but confirm absent/failed/late (post-settle) | Unattributed committed protection retained, log intent-match-uncorroborated (C3) | AC3, AC5 |
| OT1 CR3-N1 length/read-back | Maximal >100-char intent in helpers provisioned min=0/max=255; then same intent with max=100 misprovision | 255: fill + exact read-back passes. 100: read-back mismatch, detectable writer-unregistered failure, never silent | AC5, AC9 |
| OT1 CR3-N3 declared tolerance | Writer declares temp+high, high already at baseline; settled diff={temp}; quadruple-corroborated | Effective set excludes declared-at-baseline key; rule-1 stand-down | AC3, AC5 |
| OT1 CR7-N5 ack-race defensive | Slot empty at script read-back but snapshot holds same stamped `(k,r)` (non-normal under serialization) | Defensive pass logged ack-raced only | AC5 |
| OT1 CR7-N5 snapshot retry | Guard snapshot read-back mismatch | Error log snapshot unverified, mirror holds intent, retry next guard event, ack request still proceeds | AC5, AC9 |
| OT1b | Intent, foreign user edit, then exact policy echo (schedule (a)) | Trajectory-ineligible, intent unconsumed expires at TTL stamp, unattributed committed = user attribution+120m (CR-H1); confirm state cannot cure ineligibility | AC3, AC4, AC5 |
| OT1 C2 interleaving | All slots full; guard ingests comfort A (snapshot attempted, ack queued); safety fill evicts A, writes B, read-back pass; ack run executes recheck B≠A | No-clear, ack-superseded warning, slot still B; B ingested by trigger/scan (corroborated B stands down / uncorroborated B expires unattributed per case); A never clears B. Reverse queue order: ack-before-fill clears A, fill re-evaluates slots at execution. Both orders safe | AC5, AC8 |
| OT1 C2 crash (i) | Crash after guard ingestion (A recorded, snapshot attempted), before ack request/run | Durable slot still holds A; restart/periodic scan re-ingests dedup-bounded same `(g,r_reg)`, re-requests ack exact-match | AC5, AC8 |
| OT1 C2 crash (ii) / CR9-N1 both branches | Crash mid-ack-run; branch determined by post-restart slot content | Still-holds branch: slot shows A payload incl. `g_A`; scan re-ingests dedup-bounded, re-acks exact-match; same-quadruple corroborated clean echo stands down once. Empty branch: ack landed, scan empty no-op (empty-slot bound as (iii)), landed episode unattributed fail-safe, never false stand-down. Branch asserted from post-restart slot content | AC3, AC5, AC8 |
| OT1 C2 crash (iii) | Crash after ack clear, before settle; restart also lost ingested mirror | Empty slot unrecoverable: scan empty no-op, snapshot diagnostic only never stands down; landed episode commits unattributed, protection retained (bounded false-hold loss); same-identity remint while pair stands rejected (M2) | AC3, AC5 |
| OT1 C2 crash (iv) landed / CR9-N1 | Crash mid-fill after slot set, before pass return | Writer unregistered; retry same `(w,k)` dedups first-wins against landed eligible intent, returns standing `(g_A,r_A)` pass; write + confirm `(g_A,r_A)` → clean echo stand-down consumed once | AC3, AC5 |
| OT1 C2 crash (iv) absent-gap | Crash mid-fill before slot set but after generation-seq increment (sub-branch: after increment write, before read-back) | No payload live, only counter gap; retry mints fresh `(g_B,r_B)` under new run's fresh canonical epoch E sample (no stale generation to confirm); if pair write landed first, same-identity remint rejected M2, retry next candidate proceeds; write+confirm `(g_B,r_B)` stands down own episode | AC3, AC5 |
| OT1 C2 crash (v) seq-only restore | generation-seq restored/replayed/edited without generation-highwater restore; candidate collides slot-standing (M1) or pair (canonical E == pair epoch and candidate g ≤ maxg, or E below pair epoch — M2) | Mint rejected duplicate-generation-rejected, increment consumed as gap, sampled E discarded; retry (new run, fresh E) proceeds only on a non-colliding candidate, never the predecessor identity. All (v) branches OT1/OT3-asserted incl. `r_B == r_A` same-canonical-epoch branch; full-lineage restore (seq+highwater+slots+snapshot together) is the named boundary | AC3, AC5 |
| OT1 C3 coincidence (schedule (i)) | User edit exactly to pending expected, clean trajectory; writer never runs/confirms | Provisional stands to settle, then unattributed commit, protection retained, log intent-match-uncorroborated, committed byte-unchanged until settle commit; late writer confirm post-settle: no retro stand-down | AC3, AC5 |
| OT1/OT3 C3-GEN stale-A vs reused-(w,k) B (schedule (j)) | A registers `(w,k)` → `(g_A,r_A)`, write returns, confirm delayed; A expires; B registers reusing `(w,k)` different expected → `(g_B,r_B)`, B writer never writes/confirms; user edits to B expected (clean episode); A confirm `(g_A,r_A)` ingests pre-settle | Quadruple mismatch vs B → confirm-generation-rejected ack-discarded; B eligible-but-uncorroborated → rule-4 unattributed commit protection retained, committed byte-unchanged until settle. Orphan-first variant: A confirm processed before B intent ingestion, buffered keyed `(w,k,g_A,r_A)`, never applies to B, same rejection/outcome | AC3, AC5 |
| OT1/OT3 C3-GEN-ID schedule (l) same-second | A intent evicted before ingestion; A write returns; A confirm ingested orphan-buffered then ack-cleared (no slot retains A; pair `S:maxg`, maxg≥g_A, recorded at A mint; A confirm/ack runs write no highwater); seq restored within epoch S; B reuses `(w,k)`; B run samples canonical mint epoch `E == S` exactly once before dedup/seq persistence, fixture clock advances S→S+1 across B seq persistence, no later clock re-read consulted; candidate `(g_A, E)` with attempted `r_B == r_A` | Mint rejected duplicate-generation-rejected (M2: E == recorded epoch S and candidate g_A ≤ pair maxg); no fill/pass, pair byte-unchanged `S:maxg` (never `(S+1):g_A`), B writer unregistered, increment consumed as gap, E discarded. User edit to B-expected: provisional then unattributed commit, no stand-down (no-B-confirm asserted: B never minted/confirmed). Retry B (new run, fresh E sample: same-second candidate past maxg or later epoch) ingests `(g_B,r_B)≠(g_A,r_A)`; A orphan incl. orphan-first ordering → confirm-generation-rejected ack-discarded; coincidental episode rule-4 unattributed retained. Positive control: B own write + same-quadruple confirm in a later clean episode stands down own episode once | AC3, AC5 |
| OT1/OT3 (c1) crossing-before-sample | Clock crosses boundary before the single sample: B run samples `E == S+1`, seq restored candidate g_A ≤ `S:maxg` | Legitimate later-epoch mint passes M2 (E>epoch); pair becomes exactly `(S+1):g_A`; intent r == returned r_reg == E == S+1 ≠ r_A; A orphan quadruple-mismatches B rejected; B own write + same-quadruple confirm stands down own episode once (own-confirm positive control) | AC3, AC5 |
| OT1/OT3 (c2) backward-clock | Recorded pair epoch S+2 (maxg≥g_A); B run samples E < recorded epoch | Any mint rejected duplicate-generation-rejected (M2 clock-regression), no fill/pass, pair byte-unchanged, writer unregistered, E discarded; fresh-sample retry after clock catches up to ≥ recorded epoch proceeds per (c)/(c1) | AC3, AC5 |
| OT1/OT3 (c3) seq-failure E-discard | B run samples `E == S`; seq write/read-back fails while fixture clock advances to S+1 | generation-seq-write-failed, E discarded (no fill/pass/r_reg, pair byte-unchanged `S:maxg`, no intent r persisted); retry is a new run taking fresh E′ as candidate r_reg/pair epoch/returned stamp; discarded E never reused | AC3, AC5 |
| OT1 CR12-N1 capacity-burst | ≥10 distinct worst-case writers (w=16 chars, k=24) plus safety and recalc registrations mint fresh identities within one epoch second and across the next second boundary; every non-colliding mint (seq-monotonic candidate exceeds pair maxg each run) | Generation-highwater read-back length ≤21 chars after every mint (O(1) cardinality at any count), zero generation-highwater-rejected overflow events, zero overflow-by-count rejections | AC5, AC9 |
| OT1 CR12-N2 empty/first-mint | Fresh-provisioned EMPTY generation-highwater; separately canonical `0:0` provisioning; then first mint at second S, second mint same second, mint at later second | Probe PASS zero-history, helper still empty after probe (no probe write); first mint: pair read-back exactly `S:g1` before fill/pass; second: `S:g2` (g2>g1); later: `later:g` | AC5, AC9 |
| OT1 CR12-N2 unparseable/reset | Non-empty unparseable forms (missing colon, leading-zero field, extra field, >10-digit field, spaces); then operator reset to empty only when now > recorded epoch + TTL (or > every slot-standing r + TTL if no readable epoch) with all slots empty/expired asserted | Probe generation-highwater-unparseable config error, register/confirm fills rejected; after preconditioned reset probe passes zero-history, next mint writes fresh-epoch pair. Guard/writers never write the reset | AC5, AC9 |
| OT1 CR13-N1 pair-grammar rows | Helper contents `0:0`, `0:5`, `5:0`, `5:1`, empty — at probe and at mint/confirm parse-checks (epoch>0 iff maxg>0) | `0:0` PASS zero-history (no probe write); `0:5` shape-canonical fields but probe generation-highwater-unparseable, fills rejected (epoch-0 never silently disables M2, no numeric coercion); `5:0` rejected likewise (maxg-0 never disables same-epoch check); `5:1` PASS; empty PASS as equivalent zero-history spelling. First mint at E≥1 writes valid `(E≥1,g≥1)` pair by read-back | AC5, AC9, AC15 |
| OT1 CR12-N3 seq-failure landed | Seq write/read-back failure injected in a mint run; fixture clock advances during failed persistence; write landed despite failed read-back | generation-seq-write-failed: no fill, no pass/`(g,r_reg)`, writer unregistered, compliant writer issues no climate write, generation-highwater byte-unchanged; sampled canonical E discarded, appears in no pair/intent/return; next healthy mint advances (gap asserted, no issued identity repeats) on a fresh E sample | AC5, AC9 |
| OT1 CR12-N3 seq-failure not-landed | Same failure, write did not land | generation-seq-write-failed as above; next healthy mint recomputes same numeric candidate as a never-issued identity under its fresh E sample (no predecessor fill/pass exists); its own write+confirm stands down own episode (positive control) | AC3, AC5 |
| OT1 CR9-N2 orphan live | Confirm slot processed before its intent slot, same `(w,k,g,r_reg)`; intent ingests later while unexpired (within TTL) | Buffer applies at ingestion (marked corroborated); clean echo rule-1 stand-down consumed once, no commit | AC3, AC5 |
| OT1 CR9-N2 orphan expired | Confirm buffered; intent slot ingests after x=r+TTL | Intent ack-discarded expired, orphan discarded (warnings asserted, quadruple+time); landed episode unattributed protection retained | AC3, AC5 |
| OT1 CR9-N2 orphan no-intent | Buffered orphan, no quadruple-matching ingestion | Discarded at confirm-stamp+TTL periodic sweep (warning asserted), never applies thereafter | AC5, AC8 |
| OT1 CR10-N1 confirm-occupied dedup | Un-acked confirm record (cf=1, same w,k, `(g_A,r_A)`) standing in a slot; register same `(w,k)` | Confirm records never dedup targets: fresh B minted returning `(g_B,r_B)` pass ≠ stale confirm stamp (`(g_A,r_A)` never returned as pass, caller check cannot pass on it); B fills lowest empty slot; B write + same-quadruple confirm stands down own episode once | AC3, AC5 |
| OT1 CR10-N1 expired-unswept dedup | A intent expired unswept (now past x_A, slot standing); register same `(w,k)` | Expired intents never dedup targets: B minted `g_B≠g_A` returning fresh `(g_B,r_B)` into empty or expired-A victim slot; A delayed confirm quadruple-mismatches B rejected; B own write+confirm stands down | AC3, AC5 |
| OT1 CR11-N1 consumed-window | A ingested, ack run dropped (slot still standing A after ingestion); A write + same-quadruple confirm stands down own episode consumed once at settle before x_A; register same `(w,k)` while slot still standing A and canonical E ≤ x_A | Consumed stamp `(g_A,r_A)` dedup-returned as pass (documented slot-view residual); writer writes; confirm `(g_A,r_A)` ingests → confirm-generation-rejected consumed; landed episode commits unattributed protection retained (FALSE-HOLD asserted, committed = attribution+hold); NO second stand-down (tentative-not-discarded/second-consume absent). Then ack executes via periodic re-request (or canonical epoch passes x_A) and register mints fresh B, `(g_B,r_B)≠(g_A,r_A)` | AC3, AC5, AC8 |
| OT1 CR10-N2 slot-visible duplicate | Seq restored so candidate g == g of a slot-standing record (confirm or intent) | Fill rejected duplicate-generation-rejected, no fill/pass; retry/next mint (g+1) proceeds | AC5 |
| OT1 CR10-N2 orphan stale-rr later-epoch | Seq restored/replayed re-minting `g_B==g_A` for fresh B at later epoch (`r_B≠r_A` asserted); stale/orphan confirm `(w,k,g_A,r_A)` (incl. orphan-first) | confirm-generation-rejected ack-discarded; B eligible-but-uncorroborated → rule-4 unattributed commit protection retained, committed byte-unchanged till settle | AC3, AC5 |
| OT1 CR10-N2 exhaustion | generation-seq == 9999999999; register mint attempted | Rejected generation-exhausted detectable, seq byte-unchanged/no wrap, no fill, writer unregistered, landed episode unattributed fail-safe; probe names exhausted | AC5, AC9 |
| OT1 OQ-GCANON normalization | Provisioned seq with leading zeros (length ≤10, all-digit); separately already-canonical seq; separately non-digit/over-10-digit seq | Leading-zero: startup probe script-normalize exactly once pre-baseline (seq read-back canonical stripped form, generation-seq-normalized logged digit-counts only, no mint by probe; sole probe-time protected-helper write, via script); already-canonical: no seq write; non-digit/over-10: probe config error, fills rejected, never normalized/coerced; next mint uses canonical successor | AC5, AC9 |
| OT1 OQ-GCANON non-canonical reject | Confirm/slot records with non-canonical g or rr (leading-zero forms of the live quadruple values, e.g. zero-padded); highwater with non-canonical field or iff-violating pair (`0:5`/`5:0`) | Malformed ack-discarded, confirm-generation-rejected; string equality never coerces padded forms to the canonical quadruple; writer uncorroborated, coincidental episode unattributed retained; mint on iff-violating highwater rejected generation-highwater-rejected/generation-highwater-unparseable, no fill | AC3, AC5, AC9 |

## 2. OT2–OT12 core scenarios

| ID | Schedule (future/planned) | Expected outcome (to be asserted) | ACs |
|---|---|---|---|
| OT2 | Dashboard/app edit (writer context either present or absent) | Provisional immediate, committed hold-until unwritten byte-unchanged, no committed write before settle; settle commits edit+120 | AC2, AC3, AC4 |
| OT3 physical wall | Physical edit with no registration | Commit; manual-evidence only on positive context, else unattributed | AC3 |
| OT3 negative (coincidence without confirm) | See OT1 C3 coincidence row and OT3 C3-GEN / C3-GEN-ID (l)/(c1)/(c2) variants | Unattributed protection retained in all variants; no stand-down without the matching writer same-quadruple confirm | AC3, AC5 |
| OT4 second edit | Qualifying edit, then second qualifying edit +30m during held | Tentative extends from second edit, committed unchanged while provisional; settle commits second+120 | AC2, AC4 |
| OT4 expiry-episode (CR3-N4) | Committed expiry fires during the OT4 open episode (provisional+held): obligation created, committed consumed, discharge deferred while episode open | Settle-commit variant: new deadline supersedes pending expiry obligation (logged superseded-by-new-commit, count audit-retained), protection held, no protection-ended. Stand-down variants (quadruple-corroborated only): committed still standing → held, committed byte-unchanged; committed already consumed → idle + recalc-pending discharge token, protection-ended once at true-to-false, deferred discharge then runs | AC4, AC6, AC8, AC11 |
| OT5 restart | Restart while held-future; while held-past; while provisional; with un-acked slots | Future resumes; past reconciles once via startup-release (OT10 renewal path); restarted provisional attribution-pending startup-settles (commits unattributed last-edit+hold, or startup-releases if derived instant past; never resurrects); un-acked slots ingest in slot order, expired ack-request-discard; provisional+held resumes composite; generation-highwater/generation-seq persist (post-restart same-identity remint rejected M2, seq canonical read-back asserted) | AC4, AC8, AC9 |
| OT6 reconnect | Unavailable→available with changed reported value | Resync only: first valid observation establishes baseline, no arm/extend | AC2, AC3 |
| OT7 vacancy | Binary + person occupancy: edit before vacancy; explicit off during provisional; explicit off during held; provisional+held; unknown; unconfigured; suppressed edit then return and later identical edit | Explicit off cancels provisional and/or held as one obligation, suppresses + per-attribute resyncs (incl. avail/L) while off; equal-suppressed value later = no arm; post-return clean new edit arms normally; unknown is neutral (settles normally); unconfigured = nothing. Return never reactivates a cancelled hold | AC7, AC8 |
| OT8 safety during hold | Safety active during hold; quadruple-corroborated registered safety own episode during held; partial registered-safety declared-at-baseline variant (CR3-N3); uncorroborated safety-shaped variant (C3) | Priority/cause logged, tentative discarded, committed byte-unchanged, protection survives clear, never cancelled/extended by safety; partial declared-at-baseline stripped and never arms; uncorroborated safety-shaped: no strip, whole episode unattributed commit | AC6 |
| OT8b safety-unknown obligation | Release obligation while safety unknown, then clear; separately permanently unknown | Pending cause = unknown (earliest active-or-unknown in configured order); one coalesced discharge on clear; permanent unknown: indefinite visible pending, error per retry, never recalc | AC6, AC8 |
| OT8c manual + registered safety | Manual provisional + in-window quadruple-corroborated registered safety on a different attribute; safety-only variant; foreign-on-safety-key variant; uncorroborated-safety variant | Strips/consumes safety keys, remainder commits manual attribution+120 with no extension past it (safety extends nothing); safety-only: no commit, committed byte-unchanged; foreign intermediate on safety key pre-landing: ineligible, whole episode unattributed; uncorroborated safety: no-strip, whole unattributed | AC3, AC4, AC6 |
| OT9 recalc interface | Release via gone entry; two safety-deferred obligations; error then ok; late attempt-1 result; timeout with no result | Fresh current calculation (never cached setpoint), correlation ids, coalesced count logged; error retains pending, retry after 60s (config min 10) with fresh correlation, ok → released (no episode open); late stale result ignored + ack-cleared (warning); timeout (default 30s) counts failed, retry continues | AC6, AC8 |
| OT9 CR3-N4 join / result-open (schedule (f)) | Manual edit joins a discharge whose write opened an episode under its ingested intent; user edit on another attribute in-window; result-ok arrives pre-settle (and post-ok pre-settle join variant) | Discharge closed (not released), protection stays provisional, no released/no protection-ended; settle ineligible (foreign/outside vs intent) commits unattributed at user attribution, intent expires unconsumed; no released state, no protection-ended signal | AC4, AC8, AC11 |
| OT10 recirc core | Steps: startup unknown/no-memory; persisted=60 retain; plain startup known-on; startup-release persisted=60 known-on; unknown flap; timer expiry with demand; confirmed all-off debounce; duplicate on; hold pause non-safe vs fan-only-safe; protection-ended known-on; protection-ended unknown; same-id redelivery | Startup unknown+none: nothing issued. Persisted=60 + unknown/disabled: retain, no call/timer. Plain known-on: timer starts, issue iff persisted differs (persisted=on: timer start, no duplicate issuance). Startup-release known-on: exactly one renewal issuance request_parameter=60 + timer, dedup-exempt. Unknown flap: retain. Expiry+demand: renew 60. Confirmed all-off (debounced): issue 0 exactly once, no reissue while all-off persists. Duplicate issuance suppressed (except renewals). Hold: non-safe paused (timer paused), fan-only-safe continues. Protection-ended known-on: one renewal re-issue, dedup-exempt; unknown: retain, no call. Same-id redelivery suppressed (once per id) | AC10, AC11, AC12, AC13 |
| OT10 CR3-N6 disabled step | One probe-disabled demand entry with all enabled entries explicit-off, sustained past debounce | Disabled = unknown: never confirms all-off, no 0 issued, pending all-off confirmation cancelled like unknown (restarts only on next all-known-off observation); if all entries disabled/unknown, all-off never confirmed | AC10, AC12 |
| OT10 startup-release / redelivery | Startup-release consuming expired committed or expired restarted provisional; then redeliver the same protection-ended id; plain startup with no expired protection; safety-clear alone; baseline alone | Protection-ended exactly once per true-to-false/startup-release event with unique id (startup-release emits even though already inactive); redelivery emits nothing and reconciles nothing; plain-no-expired / safety-clear / baseline emit nothing | AC11 |
| OT11 fan+None basics | Fan-only edit; non-diff-set attribute goes None; diff-set attribute None then returns differing / equal-baseline; no-baseline attribute first valid | Fan-only never qualifies/arms. Non-diff None neither blocks nor enters diff set: episode settles on schedule. Diff-None blocks settle (no commit, settle timer stopped, provisional stands); differing return (>B, ≠L) re-enters diff set + restarts settle as unseen candidate; equal-baseline return leaves diff set, settle restarts from recovery; no-baseline first valid establishes baseline only, no diff | AC2, AC3 |
| OT11 CR7-N1 duplicate ticks | Open episode, settle > periodic interval; multiple periodic ticks at avail=true with value == L | Settle and last-edit unchanged on every tick; settles normally at original settle expiry. One periodic-discovered unseen change (valid ≠ L): settle/last-edit reset exactly once; subsequent unchanged ticks no re-reset | AC2, AC4, AC8 |
| OT11 C1 dropped-return oracle | Baseline 20→21 episode (last-edit t0) → attribute None (settle blocked) → return event dropped → periodic tick while still None → tick discovering return 21 (==L, ≠B) → duplicate tick before settle. Variants: return ==baseline 20; return different 22; non-diff attribute (L==B) periodic ==L recovery during another attribute's episode | While None: no commit, no restart, no last-edit change. Discovery tick: RECOVERY precedence restarts settle at discovery, last-edit STILL t0, commit at discovery+settle with attribution t0+hold (tentative unchanged by ==L recovery). Next duplicate tick (avail=true, ==L): no re-reset, commit time unchanged. Variant ==baseline: exits diff set, settle restarts, verdict per net-zero-at-settle rules. Variant 22: recovery+unseen, last-edit = discovery time, settle restarts. Non-diff variant: no settle reset of the other-attribute episode | AC2, AC4, AC8 |
| OT12 parity (exact-representable) | OT2 + OT4 schedules replayed in Fahrenheit and Celsius with configured, intermediate and reported values exactly representable, exact reported-value equality, clean trajectory | Identical outcomes in both units (only configured values differ) — parity oracle, exact-representable branch only | AC14 |
| OT12 CR7-N3 rounding exception | Fahrenheit coarse-intermediate rounding variant: intermediate reported value fails exact equality / clean trajectory | Trajectory-ineligible → unattributed fail-safe armed; legitimately divergent from the Celsius clean outcome (named exception oracle, not a parity failure). No universal C/F parity claim | AC14 |

## 3. Negatives (each a future/planned scenario)

| ID | Schedule | Expected outcome (to be asserted) | ACs |
|---|---|---|---|
| N schedule | Schedule boundary passes during hold | Releases nothing; no obligation created | AC8 |
| N late echo | Policy echo lands after intent TTL expiry | Unattributed arms fail-safe (late echo), protection retained | AC3, AC5 |
| N snapshot-alone | Settled value equals persisted commanded snapshot, no eligible corroborated intent | Snapshot diagnostic logged only; unattributed commit; snapshot alone never stands down | AC3 |
| N manual-cancel | Manual release during provisional | Episode cancelled, tentative discarded, settle stopped, no settled label | AC8 |
| N helper-missing | Required helper missing/unreadable at probe | Degraded mirror with named errors; in-memory protection still stands | AC9, AC17 |
| N commit-write-fail | Committed-deadline write fails at settle | In-memory protection (= tentative instant) retained; mirror authoritative; retry next guard event till success/superseded | AC4, AC9 |
| N probe-non-destructive | Startup probe incl. >100-char nonce on probe helper (slot-capable write read-back only); sole exception: script probe-mode seq normalization pre-baseline; generation-highwater empty/`0:0` passes with no probe write | All protected helpers byte-identical after probe, no intent created; seq normalization only via script probe mode, guard writes still byte-identical | AC9 |
| N probe-config | Time-only/date-only datetime helpers; default max=100 slots/snapshot/probe/highwater; unparseable/iff-violating generation-highwater (`0:5`, `5:0`, non-canonical) | Named probe errors, degraded; max=100 detected at probe/read-back (writer-detectable failure); unparseable highwater = generation-highwater-unparseable, fills rejected, M2 never silently disabled (CR13-N1) | AC5, AC9 |
| N slot-overflow | All 8 slots standing live; comfort register; safety register | Comfort rejected (warning, unregistered, no eviction); safety evicts smallest-r comfort at fill-run execution (warning naming writer/key), or rejected if none comfort. Expired-unswept slots are preferred victims for any fill (CR10-N1) | AC5 |
| N malformed | Schema-invalid / non-canonical slot or confirm record (incl. legacy confirm missing g or rr, over-length fields) | Malformed ack-discarded, ineligible, writer uncorroborated fail-safe; never integer-coerced into equality (OQ-GCANON) | AC5 |
| N register-first race (CR2-N9) | Ordinary writer reads hold-active stale-off, user edit lands in the arm window before the writer's write (schedule (d)) | Intent ingested after episode start cannot stand down; commits manual attribution; quadruple-corroborated traced transitions excluded from attribution time only; raced write neither extends nor stands down | AC3, AC4 |
| N dropped-events | Dropped climate event; dropped slot trigger; intra-interval safety pulse; dropped transition | Periodic re-diff recovers current state (ordering limits stated); dropped slot trigger recovered by periodic slot scan (late ingestion may settle unattributed); dropped ack run recovered by scan re-request exact-match; safety pulse activate+clear between checks leaves no durable effect (log line may be absent) | AC8 |
| N dropped-rows | Dropped register run; dropped ack run; dropped confirm run | Register dropped: writer unregistered fail-safe unattributed. Ack dropped: recovered by periodic re-request (also the outer bound of the CR11-N1 window). Confirm dropped/failed/late: uncorroborated → unattributed retained (C3 negative, replacing any coincidence-stands-down reading) | AC3, AC5, AC8 |
| N confirm-rejected | Wrong-generation, expired-generation, consumed-generation, or wrong-stamp confirm (incl. stale-A vs live reused-(w,k) B, restored-counter same-g stale-rr remint, consumed-but-standing stamp) | confirm-generation-rejected ack-discarded in each case; consumed stamp never corroborates a second episode (CR11-N1, C3-GEN, CR10-N2 negatives) | AC3, AC5 |
| N dedup-stale-pass | Register dedup would hit a confirm record or expired-unswept intent | Stale `(g_A,r_A)` never returned as a pass (CR10-N1 negative); duplicate-mint slot-standing g rejected and exhausted seq no-wrap (CR10-N2 negatives) | AC5 |
| N ack-superseded | Guard ack run executes after the slot was evicted/replaced by a safety fill (see OT1 C2 interleaving) | ack-superseded no-op; replacement B preserved and ingested; A survives only as snapshot/mirror diagnostic | AC5, AC8 |
| N capacity-overflow | Burst of worst-case mints within one TTL window at any mandated writer count (CR12-N1) | Pair length stays ≤21 chars, zero overflow rejections — overflow-by-count never occurs in r13 (negative form of the OT1 capacity row) | AC5 |
| N empty-highwater | Fresh install with empty generation-highwater | Probe passes zero-history and first mint writes the pair — fresh install never permanently fail-closed (CR12-N2 negative) | AC5, AC9 |
| N seq-persistence | Seq write/read-back failure inside a mint run (CR12-N3/C3-GEN-ID, row (c3)) | No fill lands, sampled E discarded, retry takes a fresh sample (negative form of the OT1 CR12-N3 rows) | AC5, AC9 |
| N orphan-sweep | Orphan confirm with no matching ingestion (CR9-N2 no-intent branch) | Discarded at confirm-stamp+TTL by quadruple+time, warning asserted; never applies thereafter | AC5, AC8 |
| N expiry-episode | Committed expiry during provisional+held (OT4 variants) | Obligation/consume/defer per OT4; episode never suppresses expiry detection, settle targets per CR3-N4 | AC4, AC8 |

## 4. Traceability notes

- Completeness: OT1–OT12 plus OT1b, OT8b, OT8c appear above (OT8b/OT8c in
  §2), with the C1 dropped-return oracle inside OT11, the OT10 oracle
  including startup-release, redelivery and the CR3-N6 disabled step,
  and OT9 including correlation/timeout/stale rows plus the CR3-N4
  discharge-join/result-open oracle (schedule (f)).
- Extension coverage map: CR3-N1 (length/read-back row + probe-config
  negative), CR3-N3 (declared tolerance, OT8/OT8c), CR3-N4 (OT4/OT9),
  CR3-N6 (OT10 disabled), CR7-N1/CR7-N3/CR7-N5 (OT11, OT12, OT1 rows),
  C1/C2 (OT11 dropped-return; OT1 crash (i)–(v), interleaving,
  ack-superseded), C3/C3-GEN/C3-GEN-ID (corroborated/uncorroborated,
  stale-A-vs-B, schedule (l), rows (c1)–(c3)), CR9-N1 (crash (ii)/(iv)
  branches), CR9-N2 (orphan live/expired/no-intent), CR10-N1
  (confirm-occupied and expired-unswept dedup), CR10-N2
  (restored-counter duplicate/stale-rr/exhaustion), CR11-N1
  (consumed-window false-hold), CR12-N1 (capacity-burst), CR12-N2
  (empty/first-mint/reset), CR12-N3 (seq-failure landed/not-landed),
  CR13-N1 (pair-grammar iff rows), CR13-N2 (AC5 canonical-E M2
  restatement traced by the (c)/(c1)/(c2) assertions: `E ==` recorded
  epoch with candidate g ≤ maxg rejects, `E <` recorded epoch rejects,
  `E >` passes), OQ-GCANON (normalization and non-canonical rows),
  probes/slots/dropped/ack-superseded negatives (§3).
- Every row is marked future/planned in §0; "asserted" above always
  means *to be asserted in that future run*, never an observed result.
- Bound ACs per row are traceability only (AC15): this matrix originates
  no semantics; the spec's design/acceptance text governs.


---

# Observability — non-normative exposition

> Scope and status. This fragment is non-normative exposition only. It
> restates, in explanatory form, planner-owned semantics in the canonical
> spec `manual-climate-override` revision r14, design section 7
> "Observability" and acceptance AC17 (R9, ticket 01), continuing the T1
> fragment `classification-and-registration.md` and the T2 fragment
> `lifecycle-release-safety.md`. It originates no semantics, widens none,
> and contradicts none; where wording here and the spec differ, the spec
> governs. It claims no implementation, deployment, live inventory, or
> physical-device proof (R16 / AC16). Event names below are spec terms
> cited by their anchors; listing an event contracts its future
> visibility, it does not assert any event has occurred.

## 1. Logging schema: ship the existing logger, add no stack (AC17)

Scale (spec §7): a blueprint-only future HA automation with no new
log/metric/trace/dashboard stack. Records go through the HA logger into
the existing hom-assistant shipping path. Every guard log record carries
the section-7 fields: UTC time, level, service, environment
`home-assistant`, blueprint version, event, message, instance id, guard
state before/after (the protection token and the discharge token,
T2 §2), attribution where applicable, committed/tentative deadlines
where applicable, coalesced count, correlation id, slot index, and
duration ms for calc/service events, plus a structured error where one
applies. Causality is reconstructed from those fields, not from traces
(§6).

Privacy boundary (spec §7, CR3-N1/C3-GEN): never log credentials, tokens,
or setpoint values. Slot/confirm/malformed events log attribute names,
writer id, idempotency key, generation token, and slot index only —
never expected values. Generation-seq normalization logs digit counts
only. Read-back failures log slot index, writer id, key, and lengths
only, never values (T1 §7). Helper failures name the helper, with the
mirror authoritative, never a value-bearing dump.

## 2. Classification events: eligibility and corroboration (AC17, AC3/AC5)

Each settled verdict is observable at its spec-named points: provisional
armed (tentative-only — the tentative deadline is in memory, never
written to the committed helper), committed settle, tentative discarded
on stand-down, settled confirmed, stood down corroborated,
safety-subset stripped (including declared-at-baseline tolerated keys,
rule 0, T1 §5), and commit attribution (the attribution time and label
written at commit). Eligibility is logged as a distinct signal from
corroboration: an eligible-but-uncorroborated match is not a stand-down.

- **Intent matched corroborated** (`intent matched corroborated`):
  the same-quadruple confirm — the `(w,k,g,r_reg)` quadruple, `rr`
  echoing `r_reg` — was ingested before settle evaluation (T1 §7).
  Corroborated stand-down is a warning (§5); attempt semantics only —
  the writer ran and completed its climate write call, not proof of sole
  causation.
- **Uncorroborated-match retained** (`intent-match-uncorroborated`,
  C3 incl. coincidence): eligible shape, no same-quadruple corroboration
  (no/failed/late/dropped confirm, wrong generation or wrong stamp).
  Protection is retained and the episode commits unattributed; a
  coincidental user edit to the expected value lands here too. This is
  the uncorroborated-match event named in T7/AC17.
- Snapshot diagnostic: settled-equals-snapshot without an eligible
  intent logs the snapshot diagnostic and commits unattributed (rule 3,
  T1 §5); snapshot equality never stands down.
- Settle-blocked and recovery signals: settle blocked while a diff-set
  attribute is `avail=false`; settle restarted on C1 recovery, carrying
  the last-edit-unchanged flag when the returned value `== L` (T1 §3);
  attribution-pending restored and startup settle expired at restart,
  baseline established (incl. vacancy resync / no-baseline) without
  classification.

## 3. Slot-protocol events: ack, confirm, generation (AC17, AC5)

The serialized C2 transaction (script sole mutator, guard sole ack
requester, T1 §7) is observable at each step:

- **Slot ack-request** (`intent ingested ack-requested`): the guard
  records an intent and triggers script ack mode with slot index plus
  the exact payload identity (generation token = full payload string);
  the guard log carries slot/writer/`r`/`i`/`x`, never expected values.
- **Ack-superseded** (`ack-superseded`, C2): at ack execution the slot no
  longer holds the exact ingested payload (replacement fill present or
  already empty) — no clear occurs, the replacement is preserved, and a
  warning is logged. The C2 full-payload generation token and the writer
  quadruple are distinct; neither substitutes for the other.
- **Confirm corroborated** (`confirm ingested corroborated`; confirm corroborated): a confirm
  record matching a pending intent by the same quadruple
  `(w,k,g,r_reg)`, unexpired under the intent's original TTL and
  unconsumed, ingested before settle evaluation. Confirm never extends
  TTL, creates an episode, resets settle, or overwrites the snapshot.
- **Confirm-generation-rejected** (`confirm-generation-rejected`,
  ack-discarded, C3-GEN/CR10-N2/C3-GEN-ID/OQ-GCANON): a confirm that
  fails quadruple matching, with the reason named among stale (delayed
  confirm for expired/consumed/evicted predecessor A never corroborates
  reused-`(w,k)` live B), expired, **consumed**, wrong generation
  (`wrong-g`), wrong stamp (**stale-rr** / `wrong-rr`), and
  **non-canonical** `g`/`r_reg`/`rr` (malformed at ingestion, never
  integer-coerced into equality). The restored-counter remint rows are
  covered in both epochs: a stale `(g_A,r_A)` confirm against a reminted
  `g_B==g_A` at later `r_B` is stale-generation/stale-stamp rejected,
  and consumed-window confirms (CR11-N1, §4) are rejected the same way.
  The writer is uncorroborated fail-safe; legacy confirms missing `g` or
  `rr`, or non-canonical in either, are malformed ack-discard.
- **Duplicate-generation-rejected** (`duplicate-generation-rejected`):
  the extended mint scan rejects a candidate generation, detectably,
  writer unregistered, seq increment consumed as a gap, sampled canonical
  mint epoch E discarded, pair byte-unchanged. Two sources, both at the
  run's single canonical mint epoch E (sampled once at run start before
  dedup and seq persistence, T1 §8): **M1 slots** — candidate `g` equals
  the `g` of any slot-standing record (intent or confirm); **M2
  pair-maxg-or-clock-regression** — E == recorded epoch with candidate
  `g <= recorded maxg`, or E < recorded epoch (clock regression; `E==0`
  likewise rejects and never writes `0:<g>`). This includes the
  **same-second r_B==r_A** branch: an exact `(w,k,g,r_reg)` repeat
  necessarily has candidate E == predecessor `r_reg` (`r_B==r_A`) and is
  rejected by same-epoch M2 — no same-second exception remains
  (C3-GEN-ID). E != predecessor epoch yields a different `r_reg`
  distinguished by quadruple corroboration instead.
- **Generation-highwater-rejected** (`generation-highwater-rejected`):
  parse/write rejects at mint and at confirm parse-check, including
  unparseable/non-canonical pair content and pair write/read-back
  failure; the mint is rejected, no fill, no highwater change. The
  iff-grammar rejects belong here at mint/confirm parse time and at
  probe time (§4): canonical pair grammar is `epoch>0 iff maxg>0`, so
  `0:5` and `5:0` are iff violations (CR13-N1). **No overflow-by-count event
  exists** (no overflow-by-count event) in r13/r14: the pair is ≤21 chars at any writer/mint count,
  count-independent, so there is no overflow-by-count rejection path to
  log (CR12-N1).
- **Generation-seq-write-failed** (`generation-seq-write-failed`,
  CR12-N3): seq write/read-back failure inside a mint run rejects that
  mint detectably — writer unregistered, no fill landing on the failure,
  no pass/`(g,r_reg)` returned, no highwater update — and the sampled
  canonical epoch E is discarded (the E-discard path; every retry is a
  new serial run taking a fresh E sample, never a guessed pass).
- Ingestion lifecycle events completing the set: consumed (once, atomic
  in one guard event), expired, expired startup ack-discard
  (`ack-discard` warning, not ingested), duplicate startup
  (duplicate-suppressed against the persisted snapshot `(k,r)`),
  ineligible intervening, malformed ack-discard (non-canonical fields,
  schema/limit failures), oversize/overflow reject, safety eviction,
  expired-unswept victim eviction (CR10-N1).

## 4. Registration, dedup, orphan, probe and read-back events (AC17)

- **Register dedup-domain** (CR10-N1): the dedup scan considers only
  eligible targets — unexpired, still-standing intent records (`cf`
  absent) at canonical epoch E, matched by `k`, first wins, returning the
  live stamp. Confirm records and expired-unswept intents are never
  dedup targets; their stale `(g,r)` is never returned as a pass (a
  confirm-occupied slot mints fresh B returning `(g_B,r_B)` != the stale
  confirm stamp). Dedup-hit discards E.
- **Dedup consumed-window** (`register dedup consumed-window`, CR11-N1):
  a guard-consumed intent whose ack-clear has not yet executed still
  dedup-matches by `k` and returns the consumed stamp as a pass —
  logged as this warning. The window closes at the earliest of ack-clear
  execution, slot eviction/replacement, or intent expiry; the complying
  writer's write lands unattributed and its consumed confirm is rejected
  (false-hold only, never a second corroboration, T1/T5 §6).
- **Orphan confirm: buffered / applied / discarded-at-TTL**
  (`orphan confirm buffered`, applied on later quadruple-matching intent
  ingestion while unexpired, `orphan-discarded` warning at intent expiry
  or confirm-stamp+TTL sweep): orphan buffering keyed `(w,k,g,r_reg)`;
  an orphan for `(g_A,r_A)` never applies to `(g_B,r_B)`. The
  discarded-at-TTL event is the orphan-discarded-at-TTL warning.
- **Overflow/eviction**: overflow reject (all slots full; comfort
  rejected unregistered, safety evicts smallest-`r` comfort at fill-run
  execution or is rejected if none), safety eviction, and
  expired-unswept victim eviction are each logged; dropped queued runs
  (register/confirm/ack) surface through their fail-safe outcomes
  (unregistered / uncorroborated / periodic re-ack), never as passes.
- **Read-back mismatch** family (CR3-N1): slot fill read-back failed,
  confirm read-back failed (uncorroborated), snapshot read-back
  failed/unverified (intent kept in the mirror, retry next guard event,
  ack request still proceeds). Exact-compare read-back inside the same
  serial run; pass iff the exact payload (or, for ack/seq/highwater,
  the exact target content) is present.
- **Probe events** (startup probe, per item: started, pass/fail per
  item including length/canonical/highwater checks and the normalization
  outcome; helper missing named as config error):
  - `generation-highwater-unparseable` probe error — present and
    readable but not exactly one canonical `epoch:maxg` pair satisfying
    the iff grammar, or over its 255 bound. Probe rows asserted:
    **empty / 0:0 zero-history probe pass** (no event, no probe write to
    this helper, CR12-N2); **`0:5` reject** and **`5:0` reject**
    (iff violations are `generation-highwater-unparseable` errors);
    **`5:1` pass**. Highwater-unparseable also rejects mints/confirms
    fail-closed until the defined operator reset (§3,
    `generation-highwater-rejected`).
  - `generation-exhausted` probe error: generation-seq at `9999999999`
    is named exhausted, mints rejected no-wrap (CR10-N2).
  - `generation-seq-normalized`: a leading-zero generation-seq is
    normalized at startup probe by one pre-baseline script probe-mode
    invocation (sole stated normalization exception, OQ-GCANON); log
    digit counts only. Unparseable/missing/over-10-digit seq is a named
    config error with register fills rejected until fixed.
  - Probe length error: helpers mandated `min=0/max=255` (slots,
    snapshot, probe, highwater — CR3-N1); a non-conforming length
    provisioning (e.g. default `max=100` silently dropping over-length
    payloads) is the named probe length error, and fill/snapshot
    read-back detects the drop as a visible failure rather than a pass.
  - Datetime shape (date+time mandated; time/date-only is a probe
    config error, degraded) and per-domain safety/occupancy/demand
    mapping errors (probe config error treated active / probe-disabled,
    never cancelling) are probe-level errors.
- Helper write failure: error log naming the helper, mirror
  authoritative, retry on each subsequent guard event until success or
  superseded by release; a failed commit still protects in memory
  (= tentative instant).

## 5. Lifecycle events: release, recalc, periodic, safety (AC17, AC8)

- **Release/coalescing**: release obligation created per obligation
  (exactly four release events, T2 §4), coalesced into one persisted
  `recalc-pending` with the logged count incremented per obligation;
  released entered after a successful discharge with no episode open and
  no committed deadline standing; pending retained on failure with
  retry scheduled (60 s, configurable min 10 s; error per failure,
  success log on recovery).
- **Expiry/supersede**: expiry-during-episode obligation (CR3-N4 —
  committed consumed, episode not cancelled, discharge deferred while
  the episode stands) and `expiry obligation superseded-by-commit`
  (`superseded-by-new-commit`): logged, coalesced count audit-retained,
  no discharge under the new hold, no protection-ended because derived
  active never fell.
- **Recalc correlation family** (CR2-N7, T2 §7): recalc issued with its
  correlation id (`r` + epoch ms + attempt sequence, persisted in
  flight) plus reason codes and coalesced count; result ok consumed;
  result error; timeout (default 30 s, configurable 10–300 s) fails the
  attempt and a late result is stale; stale result ack-cleared, warned,
  ignored. **Result-open-episode** (result-open-episode; `result-ok consumed episode-open`,
  released-deferred): a matched ok arriving while an episode is open
  closes the discharge (correlation cleared, obligation satisfied) but
  never enters `released` and never touches the episode. Startup join:
  a persisted matching result is consumed first (no new call); an
  in-flight attempt with no result counts as failed and is retried.
  Missing `recalc_action` is a probe error; obligations stay pending.
  Results are repeat-safe — no exactly-once claim across crashes.
- **Periodic recovery events** (CR3-N2, default 60 s): periodic
  re-evaluation re-reads the safety predicate, occupancy, the
  persisted-until-consumed release-request, deadlines and
  `recalc-pending`, and — per tick — baseline re-diff (armed/joined,
  recovery-restart under C1 precedence with last-edit unchanged on an
  `== L` return; later duplicate ticks never re-reset settle), slot-scan
  (ingested / discarded / re-ack-requested: a dropped ack run is
  recovered by re-requesting ack of the still-standing payload), orphan sweep
  (orphan sweep; discard at TTL), and the empty-slot bound seen event (C2:
  scan empty is a no-op bound, never reconstruction). Backlog coalesced:
  pending climate diffs coalesce into the current episode fail-safe,
  error logged, no never-dropped claim beyond the queue bound.
- **Safety family**: deferred safety with cause (the earliest
  active-or-unknown configured entry is the logged deferral cause and
  tie-break; unknown = active, permanently unknown = indefinite visible
  pending + error per retry), safety bypass, safety-subset stripped
  (§2), and vacancy cancelled (incl. `provisional+held` as one
  obligation) with vacancy-suppressed edits logged while off.
- **Protection-ended / startup-release**: protection-ended fires exactly
  once per protection-end event, including startup-release (startup
  reconciliation consuming an expired committed deadline or a restarted
  provisional past its derived instant, even though already inactive);
  it carries time, reason (incl. `startup-release`), and a unique id.
  Extended commit (post-restart unattributed commit of a restarted
  provisional, missing/corrupt last-edit falling back to baseline
  time + hold with an error log) is logged at its own point.
- Recirculation visibility (brief, T4 owns the boundary): demand
  changed, recirc issued (including renewals), duplicate suppressed,
  paused under hold, disabled demand treated unknown (CR3-N6), and
  reconciled at protection-ended / startup. Every issuance/suppression
  is logged; request values are logged as values, never setpoints.

## 6. Severities and justified exceptions (AC17 / spec §7)

The severities mapping (severities) contracts which records are info, warning, and error;
visibility is through the logbook/logs, with no new alerting surface.

- **Info**: ordinary lifecycle — provisional armed, committed settle,
  intent ingested, consumed, coalesced, released entered,
  protection-ended, recalc issued/ok, periodic recovery, reconciled,
  demand changed, recirc issued/duplicate suppressed/paused.
- **Warning**: unattributed commit, corroborated stand-down,
  uncorroborated-match retained, confirm-generation-rejected,
  duplicate-generation-rejected, generation-highwater-rejected,
  register dedup consumed-window, orphan discarded (incl.
  discarded-at-TTL), expiry/ineligible/late/snapshot-diagnostic,
  startup ack-discards and duplicate startup, overflow reject/evict,
  ack-superseded, malformed ack-discard, stale result discarded,
  retry scheduled/failed, read-back mismatch (slot/snapshot), vacancy
  cancelled, extended commit.
- **Error**: probe/helper/length/datetime/canonical/highwater config
  errors (incl. `generation-exhausted`,
  `generation-highwater-unparseable`, iff-grammar rejects), `generation-
  seq-write-failed`, `generation-seq-normalized` outcome failures,
  helper missing/write failed, slot/snapshot/confirm read-back failures,
  calc error/timeout/service failures, permanent pending retries
  (indefinite safety deferral), backlog coalesced overflow handling, and
  seq/highwater write failures inside a mint run. Write failures retry
  per §4 with the mirror authoritative; error per retry, success log on
  recovery.

Justified exceptions (spec §7, each recorded, none silently dropped):

- **Loki**: labels are service+level only; instance/entity/writer/key/
  correlation fields are never labels. Existing pipeline retention and
  ingestion are unchanged; the loss consequence is that the guard
  continues fail-safe on helper/mirror state with derived sensors as
  local truth. Exception: no pipeline change (deployment excluded, R16).
- **Prometheus**: justified exception — no metrics/scraping. Reason: a
  blueprint has no scrape surface, and recorder history is the
  operational record. Consequence: no Prometheus alerting until a future
  implementation chooses counters; visibility is logbook/logs (AC17).
- **Tracing/health**: justified exception — no tracing in a
  single-process blueprint. Correlation is instance+correlation+event;
  readiness is baseline/probe visible sensors plus error logs.
  Consequence: causality is reconstructed from fields, not traces.
- **Operations**: no dashboard/alert (deployment exclusion). This
  fragment specifies the contract now; a future implementation must
  verify JSON log capture, delivery into the existing store, and failure
  visibility in the HA harness pre-live (recorded deferral, AC17). Log
  shipping loss degrades visibility only — the guard continues fail-safe
  on its persisted helpers/mirror.

All events above degrade fail-safe (unattributed-armed, never
falsely-policy) when evidence is missing, and nothing here claims the
events have been observed on a live instance.


---

# Architecture rationale (T8, traced to planner/spec — no new semantics)

Source: spec Design "Selected approach" and requirements R1/R3/R5; ticket 01
("cooperative guard", "Nonparticipating writers cannot be blocked"). This
section restates planner reasons only; it adds no contract.

- **Cooperative bolt-on guard (selected).** Existing policy stays owner of
  comfort setpoints; the guard adds only classification of observed climate
  changes, suppression signalled to ordinary writers via the derived
  hold-active sensor, and a fresh-calculation request on release discharge.
  Cooperating writers register intent before writing and confirm after their
  climate write returns, through the one observable slot medium. This was
  chosen, per planner, because it keeps policy external (R1/ticket: one
  climate entity per instance, generic inputs, no live inventory prerequisite)
  while still giving provisional protection immediately on any qualifying edit.
- **Full replacement controller (rejected).** A guard that owns setpoints
  would displace the policy owner and contradict R1's generic-instance framing
  and the ticket's "existing policy stays owner" split (planner Selected
  approach: "Beats a full replacement controller (R1/ticket keep policy
  external)").
- **Context-only detection (rejected).** Relying solely on integration-supplied
  writer context fails where integrations supply no user/writer identifier on
  physical edits (many integrations lack it, planner Selected approach);
  context is therefore corroborating evidence only when supplied, never proof
  of a physical edit, and never a stand-down path by itself (R3/R5: stand-down
  requires corroboration).
- Borrowed shapes are named by planner without reliability claims (commanded-
  state-plus-settle fallback evidence; grace-plus-hold-until shape; boot/
  reconnect suppression rule); no borrowed reliability is claimed (R16).

# Traceability audit (T8)

No-fragment-semantics statement: fragments T1–T7 are non-normative exposition
of the planner-owned spec r14; each fragment receipt records its coverage and
blockers. This assembly adds no semantics; any item not traceable below would
be listed as a blocker in `receipt_T8.json` rather than invented.

## R -> AC -> T coverage

| Req | AC | Owner task | Fragment / section |
|---|---|---|---|
| R1 | AC1 | T1 | classification-and-registration |
| R2 | AC2 | T1 | classification-and-registration |
| R3 | AC3 | T1 | classification-and-registration |
| R4 | AC4 | T2 | lifecycle-release-safety |
| R5 | AC5 | T1 | classification-and-registration |
| R6 | AC6 | T2 | lifecycle-release-safety |
| R7 | AC7 | T3 | vacancy-helpers-ui |
| R8 | AC8 | T2 | lifecycle-release-safety |
| R9 | AC9, AC17 | T3, T7 | vacancy-helpers-ui, observability |
| R10 | AC10 | T4 | recirculation |
| R11 | AC11 | T4 | recirculation |
| R12 | AC12 | T4 | recirculation |
| R13 | AC13 | T4 | recirculation |
| R14 | AC14 | T5 | units-and-limitations |
| R15 | AC15 | T6, T8 | test-matrix; this assembled note |
| R16 | AC16 | T8 | exclusion audit below |

Ticket correspondence AC1–AC17 is the spec's ticket-correspondence block
(01-guard-architecture.md AC-1..AC-17); AC15/AC16 map to ticket AC-15/AC-16.

## Canonical-mint-epoch cross-section audit (C3-GEN-ID)

Result: pass, no blocker. The single-sample canonical mint epoch `E` —
sampled exactly once per register-mode serial run before the dedup scan and
before seq persistence, and binding candidate `r_reg`, M2/scan comparisons,
the pair update, intent `r`, and the returned `r_reg`, with no later clock
re-read influencing any mint decision or persisted mint field — is traced
consistently across: spec Design (canonical mint epoch paragraph), AC3
(canonical-epoch E==r_A / E-below-epoch rejection clauses), AC5 (CR13-N2 M2
restatement in canonical-E terms: "same-epoch (canonical mint epoch E equals
recorded epoch) candidate g <= recorded maxg, or canonical mint epoch E below
recorded epoch, rejected M2", and "r_reg is E, sampled exactly once..."), T1
task row, and T6 task row (canonical-epoch E==r_A attempted-branch
mint-rejected assertion; pair byte-unchanged). Fragment occurrences:
classification-and-registration (mint/return/scan binding), observability
(duplicate-generation-rejected at canonical epoch E), units-and-limitations
(dedup at canonical epoch E), test-matrix (OT1/OT3 canonical-epoch rows).
No remaining now-based **mint** clause was found: every mint-run clock use
(dedup expiry evaluation, candidate stamp, scan, pair update, intent stamp,
returned stamp) is bound to the run's one `E`. The sole remaining "script now"
wording is the operator-reset eligibility condition in units-and-limitations
("only when script now is beyond the recorded epoch + TTL"), which mirrors
spec AD-38 and governs a manual reset, not a mint decision; it is recorded
here as an observation, not a mint clause and not a blocker.

## Pair-grammar iff cross-section audit (CR13-N1)

Result: pass, no blocker. Canonical grammar `epoch>0 iff maxg>0`; only
zero-history values are empty and `0:0` (logically (0,0)). Rows traced in
spec AC9, spec T3 task line, spec critic handoff, and fragments
vacancy-helpers-ui, classification-and-registration, units-and-limitations,
observability, test-matrix: `0:0` pass (zero-history, no probe write) /
`0:5` reject `generation-highwater-unparseable` / `5:0` reject
`generation-highwater-unparseable` / `5:1` pass. Empty-string pass is likewise
traced (CR12-N2). No fragment states a shape-only acceptance of an impossible
pairing.

# Exclusion audit (T8, R16/AC16)

Result: pass, no blocker. Inspection of this assembled note and the seven
fragments finds: no implementation artifact or claim (no blueprint YAML or
code is delivered; YAML/UI content is specified provisioning contract for a
future implementation, exposition only); no deployment or live-configuration
claim; no live entity inventory (generic configured inputs only, R1); no
physical-device proof claim. Research-note claims (reliable attribution,
timer persistence, universal detection) are not upgraded: they remain
unverified inputs, and limitations are carried in units-and-limitations and
the test-matrix future-scenario marking ("future scenarios, none
executed/claimed" preserved verbatim). "Validated/executed" wording occurs
only as future-scenario or exclusion statements.

Planned validation (not claimed as run here): spec-lint strict on the
canonical spec remains a coordinator-stage check; this T8 task performed
term/traceability/exclusion inspection only and claims no repo-wide delivery.
