# Compliance Evidence Compiler

**A local-first agentic AI workbench for evidence-based security control assessments.**

Built with Python, FastAPI, React, TypeScript, SQLite, Microsoft Agent Framework, Ollama and Qwen3. The application supports real local model inference without paid API usage. All included evidence and framework content is synthetic.

> Demonstration project: coverage assessments are not certifications or production compliance decisions. Development-only authentication; do not expose this server publicly.

## Demonstration

![Dashboard showing synthetic assessment progress](docs/screenshots/overview.png)

![Synthetic control coverage and detailed verdicts](docs/screenshots/findings.png)

Screenshots show the synthetic offline demonstration from the initial build; the local Ollama edition uses the same interface and identifies its execution mode in the header.

## Architecture

```mermaid
flowchart TD
  UI["React / Fluent UI"] --> API["FastAPI + local role permissions"]
  API --> DB["SQLite records / durable queue"]
  DB --> W["Background worker"]
  W --> S["Document screening + parsing + redaction"]
  S --> EX["Agent 0: framework extraction"]
  S --> RET["Indexed chunks / BM25 + lexical retrieval"]
  RET --> A["Agent 1: evidence assessor"]
  A --> V["Agent 2: citation validation"]
  V --> D["Deterministic validity and conflict checks"]
  D --> H["Human Reviewer approval"]
  H --> R["JSON package + Markdown report"]
  EX --> L["Microsoft Agent Framework / Ollama / Qwen3"]
  A --> L
  V --> L
  API --> AUD["Hash-chained audit events"]
```

The orchestration is code-controlled and sequential. Agents are separate roles sharing one local model, not separate concurrently loaded models. Retrieval is BM25 and lexical similarity, not semantic vector embeddings. The model validator can only reject existing citations, not fabricate new ones.

## Quick start (macOS)

Prerequisites: Python 3.12 or 3.13; Homebrew for Ollama, around 16 GB RAM recommended for Qwen3 8B, and internet for initial dependency/model downloads. Compiled frontend assets are included, so Node is optional.

```bash
brew install ollama
brew services start ollama
ollama pull qwen3:8b
bash start.sh
```

Open http://127.0.0.1:8001. The startup check verifies a structured response through Agent Framework. The included .env.example contains no credentials and defaults to local Ollama. The script creates the ignored local .env file.

### Try an assessment
1. Switch Dev role from Viewer to Contributor.
2. Create an assessment using the NIST CSF 2.0-inspired synthetic framework.
3. Load synthetic demo evidence or upload `data/evidence/backup-jobs.pdf` for a small Recover-domain test.
4. Wait for indexing, then run the assessment. Review findings and source citations.
5. Preview the report, switch to Reviewer, add a review comment, and approve manually.
6. Download the JSON package and Markdown report. Check the audit log.

For framework extraction, upload a synthetic DOCX or PDF, review the extracted controls and source quotations, and publish the framework as Reviewer.

### Optional offline mode

Set `MODEL_MODE=offline` in the ignored .env file and restart. This deterministic demo makes no model calls. Optional `MODEL_MODE=live` uses a configured cloud OpenAI model; it is not required and may incur charges. Do not commit a key.

## Evaluation

| Test | Observed result |
| --- | --- |
| Backend regression + mock local adapter tests | 15 passed in the build environment |
| Offline synthetic golden dataset | 20/20 expected verdicts |
| Local Qwen3 8B on Apple M4 / 16 GB | 20/20 expected verdicts: 12 adequate, 5 partial, 3 missing (user-reported end-to-end output) |
| Local model framework extraction | 1 test control extracted to draft (user-reported) |
| Local audit-chain integrity | Verified (user-reported) |
| Frontend TypeScript/Vite build and browser workflow | Passed in the initial build; Ollama UI build passed |

These results apply to a small synthetic fixture, not a guarantee of real-world compliance or model quality.

## Developer commands

```bash
make test
make verify-audit
.venv/bin/python scripts/replay_demo.py
# Optional UI rebuild
cd ui && npm ci && npm run build
```

Tests force offline mode and use a disposable database; local model adapter tests mock HTTP. The optional-agent dependencies are installed by `bash start.sh` when MODEL_MODE=ollama or live.

## Privacy and deployment

Never commit the runtime database, raw uploads, quarantine, packages, API keys, local configuration or virtual environments. `var/` and backup folders are ignored. The included documentary evidence, fake redaction token and screenshots are intentionally **synthetic** fixtures, not personal or organizational material. If testing your own evidence, keep it outside Git.

The dev role selector is not production authentication. The audit hash chain is tamper-evident, not cryptographically signed or externally anchored. Screening/redaction is limited; do not use confidential documents in this prototype. The Azure template is guarded against deployment: **no Azure resources have been provisioned**. Cloud deployment, production authentication, generalized document extraction and broader evaluations remain future work.

See [architecture](docs/architecture.md), [evaluation](docs/evaluation.md) and [Ollama integration](docs/OLLAMA.md).
