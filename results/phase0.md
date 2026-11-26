# Phase 0: setup report

2026-11-26, Apple M5 Max (36 GB), Ollama 0.40.18. Details and times are in `log.md`.

## What works

- **Context length** is 32,768 for both models (checked in the server log and `ollama ps`).
- **Models:** main `gpt-oss:20b` (f38aa0c53da5), reasoning at its default (medium). Side `qwen3:4b`
  (359d7dd4bcda). Neither was on the machine as the brief assumed; both were pulled after approval.
- **Tool calls parse.** The reader keeps the paging note (`[lines 1-400 of 507; call again ...]`).
  The duck spoke only at its moments ("circling" and "long"), never on a plain tool call.
- **The data and the test set** regenerate identically from `make_data.py`.

## What does not work as the brief hoped

- **Thinking cannot be switched off on qwen3:4b** in this Ollama version. With thinking "off" the
  model still thinks and the thinking leaks into the visible reply. So the side model runs with
  thinking on. Each reader or duck call takes 10 to 45 seconds instead of 2 or 3.

## What was fixed (commits e91bd7f and 2fed001)

1. Logging added: the largest single context per task, and what the reader, duck and guard said.
2. **Crash:** a tool request with broken JSON from gpt-oss made Ollama answer HTTP 500 and the run died
   (3 of the first 8 `all` runs). Now it costs a turn and the request goes out again.
3. **Empty answer taken as the final answer.** Same handling.
4. **Scoring:** right answers failed because the model writes non-breaking hyphens and narrow spaces
   in dates. Answers are now compared on plain characters.
5. **Scoring:** the missing-claim pattern did not accept "is not present in the claims folder".

## Phase 0 run on the fixed code (`results/phase0.jsonl`, 1 repeat, 22 cases)

| Variant | Passed | Main tokens / task | Side tokens / task | Turns / task | Seconds / task |
|---|---|---|---|---|---|
| base | 15/22 | 19,011 | 0 | 4.5 | 11 |
| all | 5/22 | 13,913 | 71,081 | 12.4 | 234 |

The failures were read one by one and are real, not scoring mistakes:

- `base`: wrong verdicts (C-104 "yes" although it names the wine; C-108 misses the late submission;
  C-110 misses the 72 EUR dinner; Maria Jensen's claim judged over the meal limit by adding two days
  together), and two claims not submitted because the agent decided a train ticket is "not covered".
- `all`: 14 of 22 runs ran out of turns (15) without an answer. The agent asks the reader for one
  word at a time ("policy", "taxi", "meal"), gets one line back, and reads the same file again for
  the next word. One answer was a tool request written as plain text.

## Time

- `base`: 11 seconds per case. `all`: 234 seconds per case; almost all of it is the side model thinking.
- Estimate for the full run (5 variants, 3 repeats, 330 runs), one run at a time:
  base, guard and duck about 15 minutes each per 66 runs; reader about 3 hours; all about 4.3 hours.
  **About 8 hours in total**, right at the brief's limit.

## Decision

Keep 3 repeats, but run two streams side by side (Ollama restarted with `OLLAMA_NUM_PARALLEL=2`,
09:20): stream A runs base, guard, duck, then reader; stream B runs all. Pass rates, tokens and turns
are not affected by this. **Seconds per task are**: they are measured under shared load and are
higher than a run alone would give. The clean, one-at-a-time timings are the two in the table above.

## Added later: one pass was a scoring mistake

The base figure above was 16/22 when this was written. A later review found that the pattern for
"which rule does C-108 break" matched "vio**late**s"; one of the 16 was such a false pass. The pattern
is fixed in `make_data.py` and the table shows the rescored figure. See `log.md` (review entry).
The side-by-side run started at 09:14, not 09:20 as written above.

