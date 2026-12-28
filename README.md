# Codex differential state snapshot audit

Original offline skill for exact typed before/after transition evidence with explicitly declared changed-field permissions, required changes, and invariants.

## Run (POSIX, Python 3)

```sh
git clone https://github.com/3more102/codex-skill-differential-state-snapshot-audit.git
cd codex-skill-differential-state-snapshot-audit
python3 .agents/skills/differential-state-snapshot-audit/scripts/audit.py examples/pass.json
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

Read the [schema](.agents/skills/differential-state-snapshot-audit/references/schema.md). All examples synthetic. Exit 0 PASS, 1 FAIL, 2 REVIEW, 3 INVALID.

## Install for a local repository

From the clone directory, choose the target repository's skills path. Do not overwrite an existing skill.

```sh
DEST=/absolute/path/to/your/repository/.agents/skills
mkdir -p "$DEST"
test ! -e "$DEST/differential-state-snapshot-audit" && test ! -L "$DEST/differential-state-snapshot-audit" && cp -R .agents/skills/differential-state-snapshot-audit "$DEST/"
```

Ask Codex to use `$differential-state-snapshot-audit` with admitted local snapshots. No mutation, runtime agent invocation, semantic state-machine proof, or live system validation claimed.
