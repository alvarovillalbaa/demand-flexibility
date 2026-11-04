import argparse
import json
from pathlib import Path
from . import compose, estimate, schedule, verify
from .assets import reference
from .counterfactuals import realize
from .fixtures import calibration, case
from .scheduling import request_for


def main():
    parser = argparse.ArgumentParser(description="EN-05 offline synthetic demand-flexibility SDK")
    parser.add_argument("command", choices=["demo", "estimate", "compose", "schedule", "verify"])
    parser.add_argument("--input", type=Path, help="JSON argument record; see command reference")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "demo":
            c = case(1)
            s, assets = c["scenario"], c["assets"]
            p = compose([estimate(a, s, s["steps"]) for a in assets], calibration(assets))
            begin, end = s["event"]
            baseline = [s["uncontrolled_kw"][t] + sum(reference(a, s)[t] for a in assets) for t in range(s["steps"])]
            plan = schedule(request_for(s, max(baseline[begin:end])), p)
            d = {"stress": "nominal"}
            result = verify(plan, {"scenario": realize(s, d), "disturbance": d},
                            {"baseline_id": "reference-v1", "minimum_recovery_s": 86400, "minimum_baseline_kw": 0.01})
        else:
            if not args.input:
                parser.error("--input is required")
            payload = json.loads(args.input.read_text())
            result = {"estimate": estimate, "compose": compose, "schedule": schedule, "verify": verify}[args.command](**payload)
        value = json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n"
        if args.output:
            args.output.write_text(value)
        else:
            print(value, end="")
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(2, f"rejected: {exc}\n")


if __name__ == "__main__":
    main()
