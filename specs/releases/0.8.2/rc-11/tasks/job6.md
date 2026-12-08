# Job 6 — docs, migration and error pages

Wave 4; waits on Job 4, Job 5. Every sentence about 0.8 is probed on `archive/feature/0.8.1`, every one about 1.0 on this tree; each commit body carries its probe command and output (ruling M32).

| task | who | AC | `W:` | outcome | waits on |
|---|---|---|---|---|---|
| J6.T1 | jr | AC75.14, AC75.5, AC76.5 | `docs/errors.md` | 18 codes and their triggers; outputs re-recorded after a probe | Job 4, Job 5 |
| J6.T2 | jr | AC75.13, AC76.4, AC76.5 | `docs/compatibility.md`, `CHANGELOG.md` | fk values and "a constant's value" restated (probe on `archive/feature/0.8.1`), the migration section, `CHANGELOG.md:16,25,36,57`, one `[Unreleased]` bullet per FR | J6.T1 |
| J6.T3 | jr | AC76.4 | `README.md`, `docs/getting-started.md`, `rand_engine/llms.txt`, `skills/rand-engine/SKILL.md` | the `generate` section and links | J6.T2 |
