---
name: differential-state-snapshot-audit
description: Audit explicit finite before/after state snapshots against declared allowed and required changed fields and invariants, with exact typed evidence and claims. Use for bounded transition/test evidence; not configuration merging, state mutation, checkpoint restoration, or semantic correctness proof.
---

# Differential state snapshot audit

Read [the input and report schema](references/schema.md). Obtain explicit before/after maps and explicit allowed, required, and invariant lists; never infer the expected transition from observed data. Keys are flat identifiers, not navigated paths. Missing fields and explicit null are distinct. Do not coerce Boolean, integer, string or null values.

Run `python3 scripts/audit.py /absolute/path/to/evidence.json` from the skill directory. Report actual added, removed, modified and unchanged fields, unauthorized/missing required changes, invariant violations, missing/contradicted claims and status. Keep before/after snapshots unchanged. Do not interpret an empty or partial claim as positive evidence.

PASS verifies only identities over these supplied finite snapshots. It does not establish that snapshots are genuine, show intermediate states, execute transitions, prove semantic correctness, or enforce a runtime policy.
