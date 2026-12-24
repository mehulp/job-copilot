"""Quality and cost numbers for the copilot, measured on sample data with no API key."""
from copilot.cost import pick_model
from copilot.demo import DemoReport, models_priced, offline_backend, run_demo
from copilot.evals import EvalReport, run_fit_eval
from copilot.storage import load_json


def collect(golden_path: str, jd_path: str, cv_path: str, stories_path: str, recording_path: str,
            scorer) -> tuple[EvalReport, DemoReport]:
    """Run the golden-set eval and one offline demo run (always with the stand-in embedder, so it repeats)."""
    golden = load_json(golden_path)
    eval_report = run_fit_eval(golden["cv"], golden["cases"], scorer)
    backend = offline_backend(recording_path, jd_path=jd_path)
    demo_report = run_demo(jd_path, cv_path, stories_path, backend, out=lambda *args, **kwargs: None)
    return eval_report, demo_report


def format_metrics(eval_report: EvalReport, demo: DemoReport) -> str:
    """The text the metrics command prints."""
    lines = ["METRICS (sample data, offline run. Not benchmarks.)", ""]

    lines.append("Fit scorer on the golden set (data/sample/golden_fit.json)")
    lines.append(f"  {eval_report.passed}/{eval_report.total} passed ({eval_report.rate:.0%})")
    lines.extend(f"  FAIL {failure}" for failure in eval_report.failures)

    models = sorted(set(demo.models_used + [pick_model("agent")]))
    cost = f"${demo.spend.dollars:.4f}" if models_priced(models) else "prices not set"
    lines += [
        "",
        "One demo run (replayed answers. Token counts are estimates at about 4 characters per token)",
        f"  tokens: {demo.spend.input_tokens:,} in, {demo.spend.output_tokens:,} out",
        f"  estimated cost if run live: {cost}  (prices from copilot/cost.py)",
        f"  keyword fit: {demo.fit_percent}%  ({demo.matched} of {demo.jd_keywords} job keywords in the CV)",
    ]
    if demo.coverage is not None:
        lines.append(f"  semantic coverage: {demo.coverage:.0%} of {demo.requirement_count} must-haves at "
                     f"{demo.threshold:.2f}  ({demo.embed_label})")
    grounded = "every number comes from the CV or a tool result" if not demo.ungrounded else f"NOT grounded: {demo.ungrounded}"
    lines.append(f"  grounding check on the agent answer: {grounded}")

    lines += ["", "Latency per step (this machine, one run, milliseconds)"]
    for name, seconds in demo.step_seconds.items():
        lines.append(f"  {name:<20} {seconds * 1000:8.1f}")
    lines.append(f"  {'total':<20} {demo.total_seconds * 1000:8.1f}")
    return "\n".join(lines)
