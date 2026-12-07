# Document resolution - run ledger

Every chapter is pending. No chapter has run.

## Chapter status

| Chapter | Status | Commit | Local gate | Remote CI | Pull request |
| --- | --- | --- | --- | --- | --- |
| D0 | pending | none | not run | not run (policy) | none (integrated locally) |
| D1 | pending | none | not run | not run (policy) | none (integrated locally) |
| D2 | pending | none | not run | not run (policy) | none (integrated locally) |
| D3 | pending | none | not run | not run (policy) | none (integrated locally) |
| D8 | pending | none | not run | not run (policy) | none (integrated locally) |
| D4 | pending | none | not run | not run (policy) | none (integrated locally) |
| D9 | pending | none | not run | not run (policy) | none (integrated locally) |
| D5 | pending | none | not run | not run (policy) | none (integrated locally) |
| D10 | pending | none | not run | not run (policy) | none (integrated locally) |
| D6 | pending | none | not run | not run (policy) | none (integrated locally) |
| D11 | pending | none | not run | not run (policy) | none (integrated locally) |
| D7 | pending | none | not run | not run (policy) | none (integrated locally) |
| D12 | pending | none | not run | not run (policy) | none (integrated locally) |
| D13 | pending | none | not run | not run (policy) | none (integrated locally) |
| D15 | pending | none | not run | not run (policy) | none (integrated locally) |
| D14 | pending | none | not run | not run (policy) | none (integrated locally) |
| R1 | pending | none | not run | not run | none |
| Final gate | pending | none | not run | not verified | none |

**Run settings**

- Release branch: `main`. Host: GitHub.
- Loop branch: `feat/document-resolution`. Created from `main` before batch 1.
- Local gate: `./ci.sh`. It starts Docker Compose for the database.
- Probe environment: `~/.config/redtape/probe.env`. Source it only inside the one command that reads production. Never print its values.
- Neuron cap: read the live cap before each live run. Do not reuse a value from an earlier run.
- Package registries: none of `UV_INDEX_URL`, `UV_DEFAULT_INDEX`, `PIP_INDEX_URL` or `NPM_CONFIG_REGISTRY` was set at conversion. Name any public fallback in this ledger.
- Compute: the workstation is shared with development. At most two implementers run at once.
- OpenAPI baseline: record the `main` export hash here before batch 1. The check is I6.
