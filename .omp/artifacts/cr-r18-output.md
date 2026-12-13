## Code Review Summary

Verdict at top per dispatch: **REQUEST CHANGES**.

**Mode:** specification, repair-round-3. **Candidate:** r18. Read: r18 artifact, ticket 02, r14 design docs/manual-climate-override-guard-design.md, r18 delta, pinned Core source.

### Issues

**[HIGH][contract] AD-46 still grants `fan` a safety default — CR-G2 only partially closed**
File: spec-r18:182 (claims also :236, :348)
ID: CR-G2-R1 (reopens CR-G2)
Confidence: HIGH
Issue: r14 design defaults safety only binary_sensor/switch, and any other domain without active_state is a probe config error treated active. AD-46 instead states binary_sensor/switch/fan -> on (demand on_state=on, safety active_state=on), so a fan safety entry is default-mapped and a fan reporting off becomes known-inactive — permitting safety-clear where r14 mandates treated-active. AC6 still says "binary/switch defaults", AC22 contains no fan-safety oracle.
Fix: split the sets — demand: binary_sensor/switch/fan → on_state=on; safety: binary_sensor/switch → active_state=on, any other safety domain (incl. fan) without explicit literal = probe config error + treated active. Update status/critic wording and delta disposition to match.

**[LOW][evidence-accuracy] AD-48 registry claim is factually wrong (operative conclusion still true)**
File: spec:186 (also :348, :365)
ID: CR-G1-R1
Confidence: HIGH
Issue: "pinned Core registers entity/object/action selector types only" is false: helpers/selector.py registers 46 types. The load-bearing claim — no script type exists, validate_selector raises — is true.
Fix: replace with "registers no `script` selector type" (drop "only").

### Disposition verification
- CR-G1: closed. No script selector registered; entity selector + {domain: script} filter verified on pin.
- CR-G2: partially closed. input_boolean removal correct; r14 default-set restoration incomplete per CR-G2-R1.

### Recommendation
REQUEST CHANGES
