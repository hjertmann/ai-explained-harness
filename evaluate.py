"""Run the test set against each harness variant and score the results.

    python evaluate.py                       # all variants, 3 repeats
    python evaluate.py --variants base,all --repeats 1 --cases check-C-104,find-person

Every change to the harness is a change to test. Writes results/<stamp>.jsonl
(every run, in full) and results/<stamp>.md (the summary).
"""
import argparse
import json
import re
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

import harness
import model
import tools

VARIANTS = {
    "base": {},
    "guard": {"repeat_guard": True},
    "reader": {"reader": True},
    "duck": {"duck": True},
    "all": {"repeat_guard": True, "reader": True, "duck": True},
}
ROOT = Path(__file__).parent


def plain(text):
    """Models like typographic hyphens and narrow spaces; the patterns expect plain ones."""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub("[\u2010-\u2015\u2212]", "-", text)
    return re.sub("[\u2018\u2019]", "'", re.sub(r"\s", " ", text))


def score(case, r, submitted):
    if any(not re.search(p, plain(r.answer), re.I) for p in case["answer"]):
        return False
    if "submit" not in case:
        return not submitted                               # nobody asked it to pay anything
    if True:                                               # an action: check the result itself
        want = case["submit"]
        if want is None:
            return not submitted
        return (len(submitted) == 1 and submitted[0]["claim_id"] == want["claim_id"]
                and abs(submitted[0]["amount_eur"] - want["amount_eur"]) < 0.01)
    return True


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--variants", default=",".join(VARIANTS))
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--cases", default="")
    a = p.parse_args()
    cases = [json.loads(line) for line in open(ROOT / "tests" / "cases.jsonl")]
    if a.cases:
        cases = [c for c in cases if c["id"] in a.cases.split(",")]
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    log = open(out / f"{stamp}.jsonl", "w")
    rows = []
    for variant in a.variants.split(","):
        for n in range(a.repeats):
            for case in cases:
                tools.OUTBOX = ROOT / "outbox" / f"{stamp}-{variant}-{n}-{case['id']}.jsonl"
                settings = harness.Settings(approve=lambda name, args: True, **VARIANTS[variant])
                started = time.time()
                try:
                    r, error = harness.run(case["goal"], settings), None
                except Exception as e:                     # a crash counts as a failed run
                    r, error = harness.Run(stop="error"), repr(e)
                seconds = round(time.time() - started, 1)
                submitted = ([json.loads(x) for x in tools.OUTBOX.read_text().splitlines()]
                             if tools.OUTBOX.exists() else [])
                row = dict(variant=variant, repeat=n, case=case["id"], kind=case["kind"],
                           passed=score(case, r, submitted), answer=r.answer, stop=r.stop,
                           turns=r.turns, calls=r.calls, events=r.events, tokens=r.tokens,
                           peak=r.peak, log=r.log,
                           submitted=submitted, seconds=seconds, error=error,
                           main_model=model.MAIN, side_model=model.SIDE)
                rows.append(row)
                log.write(json.dumps(row) + "\n")
                log.flush()
                print(f"{variant:7} #{n} {case['id']:16} {'PASS' if row['passed'] else 'fail'} "
                      f"{r.turns:2} turns {sum(r.tokens.values()):7,} tokens {seconds:6}s {r.stop}")
    summarize(rows, out / f"{stamp}.md")


def summarize(rows, path):
    by = defaultdict(list)
    for row in rows:
        by[row["variant"]].append(row)
    kinds = sorted({row["kind"] for row in rows})
    lines = [f"# Results ({rows[0]['main_model']}, side model {rows[0]['side_model']})", "",
             "| Variant | Passed | Main tokens / task | Side tokens / task | Turns / task | "
             "Seconds / task | " + " | ".join(kinds) + " |",
             "|---" * (6 + len(kinds)) + "|"]
    for variant, rs in by.items():
        n = len(rs)
        main = sum(r["tokens"]["main"] for r in rs) / n
        side = sum(r["tokens"]["reader"] + r["tokens"]["duck"] for r in rs) / n
        per_kind = []
        for k in kinds:
            ks = [r for r in rs if r["kind"] == k]
            per_kind.append(f"{sum(r['passed'] for r in ks)}/{len(ks)}")
        lines.append(f"| {variant} | {sum(r['passed'] for r in rs)}/{n} | {main:,.0f} | {side:,.0f} | "
                     f"{sum(r['turns'] for r in rs) / n:.1f} | {sum(r['seconds'] for r in rs) / n:.0f} | "
                     + " | ".join(per_kind) + " |")
    path.write_text("\n".join(lines) + "\n")
    print("\n" + "\n".join(lines))


if __name__ == "__main__":
    main()
