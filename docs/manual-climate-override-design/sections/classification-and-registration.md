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
