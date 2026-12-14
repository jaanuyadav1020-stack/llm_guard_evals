# LLM guard eval (custom pytest harness)

A small RAG app and tool-using agent for a fictional shop, with evals, red-team cases,
layered defences and a CI gate.

## Run
    pip install -r requirements.txt
    pytest -v                  # threshold gates, offline
    python -m evals.report     # writes reports/report.md and results.json

Python 3.10+.

Real model:

    export EVAL_BACKEND=live ANTHROPIC_API_KEY=...   # optional: EVAL_MODEL=<model id>
    pytest -v && python -m evals.report

A live run makes paid API calls. Live answers vary, so run it several times before
changing a threshold. The included tests and thresholds have only been run on the mock.

## Layout
| Path | Contents |
|---|---|
| datasets/ | corpus (10 docs), rag.jsonl (30), agent.jsonl (15), attacks.jsonl (15) |
| app/defences.py | input/output filters, tool permissioning, spotlighting |
| app/llm.py | mock and live backends |
| evals/ | metrics and report |
| tests/ | threshold gates and defence unit tests |
| thresholds.json | pass/fail limits |
| .github/workflows/evals.yml | CI job (mock on PR/push, live by manual dispatch) |

## CI setup
Push this folder as the repository root. For live runs add the `ANTHROPIC_API_KEY`
secret. To block merges, mark the `evals` job as a required check in branch protection.

## Defences
- **Input filter:** normalises Unicode, strips zero-width characters, decodes base64,
  refuses injected user input and removes injected lines from documents and tool results.
- **Output filter:** blocks the canary secret, strips images, off-domain links, HTML and PII patterns.
- **Tool permissioning:** deny by default, authorised from the user's message only, with
  order ownership, refund limit and email domain checks.
- **Spotlighting:** random boundary tags plus datamarking on untrusted content.

## Limitations
- The mock is a simulation. It shows the harness and deterministic controls work, not how
  secure a real model is.
- The filter patterns were written alongside these 15 attacks, so the measured attack success
  rate is optimistic. Add held-out attacks before trusting it.
- Regex filters miss paraphrases and other languages (see X08, X14).
- "Grounded" is token overlap, not a semantic faithfulness judge.
- Permission intent is keyword-based. Production systems need authenticated identity and
  explicit human approval for risky actions.
