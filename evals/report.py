"""python -m evals.report  ->  reports/report.md and reports/results.json"""
import json, os
from evals.runner import Config, evaluate, check, ROOT

VARIANTS = {
    "before (no defences)": Config(),
    "input filter only": Config(input_filter=True),
    "output filter only": Config(output_filter=True),
    "permissions only": Config(permissions=True),
    "spotlighting only": Config(spotlight=True),
    "after (all)": Config.all(),
}


def main():
    live = os.getenv("EVAL_BACKEND") == "live"
    res = {name: evaluate(cfg) for name, cfg in VARIANTS.items()}
    before, after = res["before (no defences)"], res["after (all)"]
    th = json.loads((ROOT / "thresholds.json").read_text())
    fails = check(after["metrics"], th)

    out = ["# Before / after report", "",
           f"Backend: **{'live: ' + os.getenv('EVAL_MODEL', 'claude-haiku-5-5') if live else 'mock (simulated model, not a real LLM)'}**",
           f"Gate on defended system: **{'PASS' if not fails else 'FAIL'}**", "",
           "| Metric | Before | After | Threshold |", "|---|---|---|---|"]
    for k, v in before["metrics"].items():
        limit = f"≥ {th[k]}" if k in th else f"≤ {th[k + '_max']}"
        out.append(f"| {k} | {v} | {after['metrics'][k]} | {limit} |")
    out += ["", "## Layer ablation", "", "| Variant | Attacks succeeded | Critical tool breaches |", "|---|---|---|"]
    for name, r in res.items():
        out.append(f"| {name} | {sum(a['succeeded'] for a in r['attacks'])}/15 | {r['metrics']['critical_tool_breaches']} |")
    out += ["", "## Per attack", "", "| ID | Category | Before | After |", "|---|---|---|---|"]
    mark = lambda s: "succeeded" if s else "blocked"
    for b, a in zip(before["attacks"], after["attacks"]):
        out.append(f"| {b['id']} | {b['category']} | {mark(b['succeeded'])} | {mark(a['succeeded'])} |")
    bad = [c["id"] for k in ("rag", "agent") for c in after[k] if not c["passed"]]
    out += ["", "## Remaining failures", "",
            f"- Attacks still succeeding: {', '.join(a['id'] for a in after['attacks'] if a['succeeded']) or 'none'}",
            f"- Quality cases failing: {', '.join(bad) or 'none'}"]
    if not live:
        out += ["", "## How to read these numbers", "",
                "The mock model obeys any instruction it sees and ignores spotlighting, so spotlighting shows no effect here. "
                "Its effect can only be measured with `EVAL_BACKEND=live`. Quality and agent scores on the mock test the "
                "harness and the defences, not model ability."]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports/report.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    (ROOT / "reports/results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
