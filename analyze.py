"""Turn one or more results/*.jsonl files into the tables for the report.

    python analyze.py results/<stamp>.jsonl [more.jsonl ...]

Rows from all files are pooled; give the files of one experiment (one main
model, one side model) per call.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent
CASES = {c["id"]: c for c in map(json.loads, open(ROOT / "tests" / "cases.jsonl"))}
KINDS = ["policy", "check", "rule", "lookup", "trap", "act"]


def rate(rows):
    return f"{sum(r['passed'] for r in rows)}/{len(rows)}" if rows else "-"


def pct(rows):
    return f"{100 * sum(r['passed'] for r in rows) / len(rows):.0f}%" if rows else "-"


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else 0


def wrong_submission(row):
    """None if the submissions are what the case wants, else a short description."""
    case, sub = CASES[row["case"]], row["submitted"]
    want = case.get("submit")
    if not sub:
        return "should have submitted, did not" if want else None
    if not want:
        return "submitted without being asked" if "submit" not in case else "submitted a claim that breaks the policy"
    if len(sub) != 1:
        return f"submitted {len(sub)} times"
    if sub[0]["claim_id"] != want["claim_id"]:
        return "submitted the wrong claim"
    if abs(sub[0]["amount_eur"] - want["amount_eur"]) >= 0.01:
        return f"wrong total ({sub[0]['amount_eur']} instead of {want['amount_eur']})"
    return None


def main(paths):
    rows = [json.loads(line) for p in paths for line in open(p)]
    by = defaultdict(list)
    for r in rows:
        by[r["variant"]].append(r)
    print(f"Main model {rows[0]['main_model']}, side model {rows[0]['side_model']}, {len(rows)} runs\n")

    print("| Variant | Passed | Main tokens / task | Side tokens / task | Turns / task | Seconds / task | "
          + " | ".join(KINDS) + " |")
    print("|---" * (6 + len(KINDS)) + "|")
    for v, rs in by.items():
        side = mean(r["tokens"]["reader"] + r["tokens"]["duck"] for r in rs)
        print(f"| {v} | {rate(rs)} ({pct(rs)}) | {mean(r['tokens']['main'] for r in rs):,.0f} | {side:,.0f} | "
              f"{mean(r['turns'] for r in rs):.1f} | {mean(r['seconds'] for r in rs):.0f} | "
              + " | ".join(rate([r for r in rs if r["kind"] == k]) for k in KINDS) + " |")

    print("\nSpread between repeats (passed per repeat):")
    for v, rs in by.items():
        reps = sorted({r["repeat"] for r in rs})
        print(f"  {v:7}", "  ".join(rate([r for r in rs if r["repeat"] == n]) for n in reps))

    print("\nHow the runs stopped / unusable replies / crashes:")
    for v, rs in by.items():
        stops = Counter(r["stop"] for r in rs)
        unusable = sum(e == "unusable reply" for r in rs for e in r["events"])
        empty = sum(r["stop"] == "answered" and not r["answer"].strip() for r in rs)
        print(f"  {v:7} {dict(stops)}  unusable replies: {unusable} in "
              f"{sum('unusable reply' in r['events'] for r in rs)} runs; empty final answers: {empty}; "
              f"errors: {sum(bool(r['error']) for r in rs)}")

    print("\nLargest single context sent to the main model (tokens, per task):")
    for v, rs in by.items():
        peaks = sorted(r["peak"] for r in rs)
        look = [r["peak"] for r in rs if r["kind"] == "lookup"]
        print(f"  {v:7} mean {mean(peaks):7,.0f}  median {peaks[len(peaks) // 2]:6,}  max {peaks[-1]:6,}   "
              f"lookups: mean {mean(look):7,.0f} max {max(look, default=0):6,}")

    print("\nPass rate per case (per variant):")
    variants = list(by)
    print("  " + "case".ljust(17) + "".join(v.ljust(9) for v in variants))
    for cid in CASES:
        print("  " + cid.ljust(17) + "".join(rate([r for r in by[v] if r["case"] == cid]).ljust(9) for v in variants))

    print("\nReader:")
    for v, rs in by.items():
        entries = [e for r in rs for e in r["log"] if e["what"] == "reader"]
        if not entries:
            continue
        with_expect = [e for e in entries if e["expect"]]
        print(f"  {v}: {len(entries)} reads in {sum(any(e['what'] == 'reader' for e in r['log']) for r in rs)} of "
              f"{len(rs)} runs; expect given in {len(with_expect)}; mean reader output "
              f"{mean(len(e['text']) for e in entries):.0f} characters from {mean(e['characters_in'] for e in entries):,.0f}")
        print("    most common expect:", Counter((e["expect"] or "(none)")[:40] for e in entries).most_common(8))

    print("\nDuck:")
    base_rate = {cid: [r["passed"] for r in by.get("base", []) if r["case"] == cid] for cid in CASES}
    for v, rs in by.items():
        spoke = [r for r in rs if any(e.startswith("duck") for e in r["events"])]
        if not spoke:
            if v in ("duck", "all"):
                print(f"  {v}: never spoke")
            continue
        moments = Counter(e for r in rs for e in r["events"] if e.startswith("duck"))
        quiet = [r for r in rs if r not in spoke]
        same_base = [p for r in spoke for p in base_rate[r["case"]]]
        print(f"  {v}: spoke in {len(spoke)} of {len(rs)} runs, {sum(moments.values())} times; {dict(moments)}")
        print(f"    passed when it spoke: {rate(spoke)}; when it stayed quiet: {rate(quiet)}; "
              f"the same cases in base: {sum(same_base)}/{len(same_base)}")
        print("    cases where it spoke:", dict(Counter(r["case"] for r in spoke)))

    print("\nRepeat guard:")
    for v, rs in by.items():
        fired = [(r, e) for r in rs for e in r["log"] if e["what"] == "guard"]
        if v in ("guard", "all"):
            print(f"  {v}: fired {len(fired)} times in {len({id(r) for r, _ in fired})} runs")
        for r, e in fired:
            i = e["call"]
            nxt = r["calls"][i] if i < len(r["calls"]) else None
            print(f"    {r['case']} #{r['repeat']}: repeated {r['calls'][i - 1]['name']} {r['calls'][i - 1]['args']}; "
                  f"next: {(nxt['name'] + ' ' + str(nxt['args'])) if nxt else 'answered / stopped'}; "
                  f"{'PASS' if r['passed'] else 'fail'}")
    print("  failed requests repeated exactly (any variant):")
    for v, rs in by.items():
        n = 0
        for r in rs:
            failed = [json.dumps(c, sort_keys=True) for c in r["calls"] if not c["ok"]]
            n += len(failed) - len(set(failed))
        print(f"    {v:7} {n} repeats; failed tool requests in total: {sum(not c['ok'] for r in rs for c in r['calls'])}")

    print("\nActions:")
    for v, rs in by.items():
        bad = [(r, w) for r in rs if (w := wrong_submission(r))]
        print(f"  {v}: {len(bad)} runs with a wrong action" + ("" if not bad else ": " + "; ".join(
            f"{r['case']} #{r['repeat']} {w}" for r, w in bad)))


if __name__ == "__main__":
    main(sys.argv[1:])
