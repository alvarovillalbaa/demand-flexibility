"""Supplement the frozen study with candidate-specific dominance certificates."""

import argparse
from collections import Counter
from fractions import Fraction as Q
from math import lcm

from audit import periodic, rotate, transform
from run import HERE, bind, digest, encoded, need, read
from thermal import bernstein, bisect, losses, peak


def partition(rows, index, depth):
    for shift in range(depth - 1, -1, -1):
        side = (index >> shift) & 1
        rows = [bisect(row)[side] for row in rows]
    return rows


def classify(reference, candidate, original, maximum, before, after):
    common = lcm(*(v.denominator for v in before + after))
    old, new = (tuple(tuple(int(x * common ** 2) for x in p) for p in rows)
                for rows in (reference, candidate))
    b_old, b_new = (bernstein(rows, common ** 2) for rows in (reference, candidate))
    pending = [(original["index"], original["depth"])]
    conclusions = []
    while pending:
        index, depth = pending.pop()
        a, b = (transform(p, index, depth) for p in (old, new))
        certified_by = [next((j for j, f in enumerate(a) if all(x >= y for x, y in zip(f, g, strict=True))), None)
                        for g in b]
        if None not in certified_by:
            upper, lower = (partition(rows, index, depth) for rows in (b_old, b_new))
            need(all(all(x >= y for x, y in zip(upper[j], row, strict=True))
                     for j, row in zip(certified_by, lower, strict=True)), "independent dyadic dominance")
            conclusions.append({"index": index, "depth": depth, "status": "nonincrease", "baseline_hours": certified_by})
            continue
        point = Q(2 * index + 1, 1 << (depth + 1))
        effect = peak(candidate, point) - peak(reference, point)
        if effect > 0:
            need(periodic(after, point) - periodic(before, point) == effect, "independent counterexample recurrence")
            return {"status": "raised", "retention": point, "difference_kW2": effect}
        if depth == maximum:
            conclusions.append({"index": index, "depth": depth, "status": "unresolved"})
        else:
            pending.extend(((index * 2 + 1, depth + 1), (index * 2, depth + 1)))
    cursor = Q(original["index"], 1 << original["depth"])
    for leaf in conclusions:
        need(Q(leaf["index"], 1 << leaf["depth"]) == cursor, "supplementary proof partition")
        cursor = Q(leaf["index"] + 1, 1 << leaf["depth"])
    need(cursor == Q(original["index"] + 1, 1 << original["depth"]), "complete parent leaf coverage")
    status = "unresolved" if any(r["status"] == "unresolved" for r in conclusions) else "nonincrease"
    return {"status": status, "partition": conclusions}


def analysis(p, base, sources):
    _, original, source, hourly, parent = sources
    calendar, _, tape = source.dataset(original, source.read(original, hourly))
    need(tape == base["source_hour_tape_sha256"], "same paired electricity data")
    items = []
    for base_day, parent_day, (label, _, observed) in zip(base["days"], parent["days"], calendar, strict=True):
        need(label == base_day["day"] == parent_day["day"], "same calendar")
        if base_day["status"] != "analyzed":
            continue
        for extension, case in base_day["extensions"].items():
            scheduled = list(map(Q, parent_day["extensions"][extension]["post_guarded"]["schedule_kWh"]))
            signed = [i - e for i, e, _, _ in observed]
            gross = [i - e + pv for i, e, pv, _ in observed]
            change = [s - r[-1] for s, r in zip(scheduled, observed, strict=True)]
            for boundary, rec in case["proxies"].items():
                if rec["status"] != "unresolved":
                    continue
                before = gross if boundary == "gross" else signed
                after = [x + y for x, y in zip(before, change, strict=True)]
                ref, new = losses(before), losses(after)
                squared = [v ** 2 for v in before]
                need(tuple(rotate(i, squared) for i in range(len(before))) == ref, "independent hour rotation")
                original_leaves = [l for l in rec["leaves"] if l["sign"] == "unresolved"]
                refined = [classify(ref, new, leaf, p["maximum_depth"], before, after) for leaf in original_leaves]
                stats = Counter(r["status"] for r in refined)
                status = "raised" if stats["raised"] else "unresolved" if stats["unresolved"] else "certified_nonincrease"
                items.append({"day": label, "extension_h": extension, "boundary": boundary,
                              "status": status, "source_leaves": original_leaves, "refined": refined})
    return {"study": p["study"], "base_study_sha256": p["base_study_sha256"],
            "roles": items, "classification_counts": Counter(r["status"] for r in items)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("freeze", "capture", "replay"))
    cli.add_argument("--freeze-sha256")
    args = cli.parse_args()
    p = read(HERE / "refinement-protocol.json")
    base_path = HERE / "results/study.json"
    need(digest(HERE / "freeze.json") == p["base_freeze_sha256"] and digest(base_path) == p["base_study_sha256"],
         "preserve the first thermal study")
    for name, h in read(HERE / "freeze.json")["files_sha256"].items():
        need(digest(HERE / name) == h, f"preserved frozen proof code {name}")
    input_plan = read(HERE / "protocol.json")
    sources = bind(input_plan)
    freeze = HERE / "refinement-freeze.json"
    pins = {name: digest(HERE / name) for name in ("refine.py", "refinement-protocol.json")}
    registration = {"study": p["study"], "before_refinement": True, "files_sha256": pins}
    if args.mode == "freeze":
        with freeze.open("xb") as writer:
            writer.write(encoded(registration))
        print(digest(freeze))
        return
    need(digest(freeze) == args.freeze_sha256 and read(freeze) == registration, "frozen supplementary proof")

    def retain(name, value):
        path, content = HERE / "results" / name, encoded(value)
        if args.mode == "capture":
            with path.open("xb") as writer:
                writer.write(content)
        else:
            need(path.read_bytes() == content, "exact supplementary replay")

    retain("refinement-first-attempt.json", {"freeze_sha256": args.freeze_sha256, "exclusive": True})
    result = analysis(p, read(base_path), sources)
    retain("refinement.json", result)
    print(encoded({"status": "PASS", "roles": len(result["roles"]), "counts": result["classification_counts"],
                   "sha256": digest(HERE / "results/refinement.json")}).decode().strip())


if __name__ == "__main__":
    main()
