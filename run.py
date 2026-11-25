"""Ask the agent one question and watch what the harness does.

    python run.py "Is claim C-104 within the policy?"
    python run.py --reader --duck --repeat-guard "Is Maria Jensen's claim within the policy?"
"""
import argparse

from harness import Settings, run

p = argparse.ArgumentParser()
p.add_argument("goal")
p.add_argument("--reader", action="store_true", help="long tool output goes to the smaller model")
p.add_argument("--duck", action="store_true", help="the rubber duck asks questions at certain moments")
p.add_argument("--repeat-guard", action="store_true", help="add a note when a failed request is repeated")
p.add_argument("--max-turns", type=int, default=15)
a = p.parse_args()

r = run(a.goal, Settings(max_turns=a.max_turns, reader=a.reader, duck=a.duck,
                         repeat_guard=a.repeat_guard, trace=True))
print(f"\n{r.answer}\n")
print(f"Stopped: {r.stop} after {r.turns} turns, {len(r.calls)} tool calls")
print(f"Tokens: main {r.tokens['main']:,}, reader {r.tokens['reader']:,}, duck {r.tokens['duck']:,}")
if r.events:
    print("Between the calls:", ", ".join(r.events))
