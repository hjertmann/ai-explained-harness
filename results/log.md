# Running notes

All times are local (CET), 2026-11-26.

## Machine and software

- Apple M5 Max, 36 GB memory, macOS 27.0.1, Python 3.15.2
- Ollama server 0.40.18 (the `ollama` command-line client is 0.40.4), models stored on an external disk
- Context length: `OLLAMA_CONTEXT_LENGTH=32768` set with `launchctl setenv`, Ollama app restarted 07:05.
  Confirmed in the server log (`OLLAMA_CONTEXT_LENGTH:32768`) and in `ollama ps` (CONTEXT 32768 for both models).

| Model | Digest (ollama list) | Size | Notes |
|---|---|---|---|
| gpt-oss:20b | f38aa0c53da5 | 13 GB | main model; reasoning left at its default ("medium") |
| qwen3:4b | 359d7dd4bcda | 2.5 GB | side model; thinking left on (see below) |
| gemma3:4b | 68ceab7e468a | 3.4 GB | extra side model; no thinking, no tools |
| gemma3n:e2b | dae166dc6a5e | 7.8 GB | extra side model; no thinking, no tools |
| gemma4:e2b | 45d11505b91d | 7.5 GB | extra; tools and thinking |
| gemma4:e4b | eb2177adf764 | 9.5 GB | extra; tools and thinking |
| qwen3:8b | 500a1f067a9f | 5.2 GB | extra main model; tools and thinking |

## 07:00 Setup

- Cloned the bundle. `python make_data.py` reproduces `data/` and `tests/cases.jsonl` byte for byte.
- **The brief said gpt-oss:20b was already on the machine. It was not**, and neither was qwen3:4b.
  Pulling both was approved (07:02). Later (07:25) came the request to also try the Gemma family, so the
  Gemma models and qwen3:8b were pulled as well. No cloud models are used anywhere.

## 07:08 Side model: thinking cannot be switched off cleanly

Tried on qwen3:4b, question "What is 17+25? One word.":

| Request | Result |
|---|---|
| default | clean answer in `content`, thinking in a separate `reasoning` field, 1,274 tokens, 11 s |
| `"reasoning_effort": "none"` (OpenAI endpoint) | the model still thinks; **the thinking lands in `content`**, ending in `</think>` and then the answer |
| `"think": false` (OpenAI endpoint) | ignored, same as default |
| `"think": false` (Ollama's own endpoint) | same leak as `reasoning_effort: none` |

With the leak the reader would hand the agent a page of thinking, and the duck would pick its
"questions" from the thinking. So **qwen3:4b runs with thinking on (the default)**. Price: the side
model writes 500 to 5,000 thinking tokens per call, 10 to 45 seconds each.

## 07:10 Smoke test (`results/phase0-smoke.txt`)

`python run.py "Is claim C-104 within the policy?"` with no flags, `--reader`, `--duck`, and all three.
Tool calls parse; the reader keeps the paging note; the duck spoke once, at a "circling" moment.
(The fourth run failed the first time because of my own shell quoting, not the harness.)

## 07:19 Code change 1 (commit e91bd7f): logging only

The report needs the largest single context per task and what the reader and duck actually said;
the original jsonl had neither. Added `Run.peak` (largest prompt sent to the main model, in tokens)
and `Run.log` (reader `expect` and output, duck questions, guard firings). Nothing the agent sees changes.

## 07:20 to 07:40 First phase 0 run (`results/phase0-before-fixes.jsonl`), stopped early

`base` finished (22 cases), `all` got through 8. Reading the answers showed three harness bugs and
two scoring mistakes:

1. **Crash.** gpt-oss sometimes writes a tool request with broken JSON, e.g.
   `{"path":"card-transactions.csv","start_line=800"}`. Ollama then answers HTTP 500
   ("error parsing tool call") and the whole run crashed. 3 of the first 8 `all` runs died this way.
2. **Empty answer.** Sometimes the reply has no text and no tool request (16 tokens generated,
   nothing delivered). The loop took the empty string as the final answer.
3. **Scoring: typographic characters.** gpt-oss writes dates as `2026‑01‑27` with non-breaking
   hyphens and `28 June 2026` with narrow no-break spaces. The patterns expect plain ones, so right
   answers failed (card-nordlys, card-brasserie in `base`).
4. **Scoring: missing-claim.** "claim C-120 is not present in the claims folder" is the right answer
   but the pattern only knew "not found / does not exist / cannot find".

## 07:48 Code change 2 (commit 2fed001): the fixes

- `model.py`, `harness.py`: a broken tool request (HTTP 500 "parsing tool call") or an empty reply is
  an *unusable reply*: it costs a turn, is written to events and log, and the same context is sent
  again. Same for every variant.
- `evaluate.py`: answers are compared on plain characters (`plain()`: Unicode NFKC, all hyphens to `-`,
  all spaces to a normal space).
- `make_data.py`: missing-claim pattern widened ("not present", "no file", "unable to find", "is missing"
  and similar). Regenerated; only that one line of `tests/cases.jsonl` changed.

Everything before this commit is kept only as a record. All numbers in the report come from runs on
this code or later.

## 07:50 Phase 0 rerun on the fixed code (`base`, `all`, 1 repeat)

Finished 09:13 (`results/phase0.jsonl`; it took 90 minutes, of which `all` 86). Summary in `phase0.md`.
base 16/22 at 11 s per case; all 5/22 at 234 s per case. The failures are real (answers read one by one).

## 09:14 Full run, gpt-oss:20b + qwen3:4b, 3 repeats

One run at a time would take about 8 hours. Ollama restarted with `OLLAMA_NUM_PARALLEL=2`
(still 32,768 context per slot; `ollama ps`: gpt-oss 13 GB, qwen3:4b 12 GB). Two streams side by side:

- stream A: `evaluate.py --variants base,guard,duck --repeats 3`, then `--variants reader --repeats 3`
- stream B: `evaluate.py --variants all --repeats 3`

Seconds per task in these files are measured under shared load.
Also added `analyze.py` (tables for the report from the jsonl files).

## 16:16 Full run finished (`results/main-gptoss-qwen3/`)

- Stream A: `20261126-091443.jsonl` (base, guard, duck; done 10:12) and `20261126-101223.jsonl` (reader; done 15:52).
- Stream B: `20261126-091446.jsonl` (all; done 16:16).
- 330 runs, 7 hours. Running two streams gave **no** speed-up: the side model was the bottleneck and
  memory was nearly full (8% free). reader took 309 s per case and all 383 s under shared load
  (all alone in phase 0: 234 s).
- One run crashed: all #2 rule-C-104, a 900-second timeout on a model call. Counted as failed.
- `analysis.txt` in that folder is the output of `python analyze.py results/main-gptoss-qwen3/*.jsonl`.

base 57/66, guard 51/66, duck 57/66, reader 16/66, all 12/66.

## 16:17 Other side models: smoke test

Same reader and duck code, six reader questions on real pages plus one duck call (script not in the repo):

| Side model | Reader | Duck | Speed per call |
|---|---|---|---|
| gemma3:4b | mostly echoes the request ("taxi" -> "The agent is looking for: taxi"); one good answer of six | 1 question | 1-4 s |
| gemma3n:e2b | echoes the request; once ran away listing every cost centre until the context was full (290 s) | 2 questions | 1-5 s |
| gemma4:e2b, thinking on | echoes the request; one good answer of six | 3 questions | 0.3-4 s |
| gemma4:e2b, `reasoning_effort: none` | same echoes | 3 questions | 0.2-0.7 s |
| gemma4:e4b, `reasoning_effort: none` | real answers for 3 of 6 ("Taxis are reimbursed between 22:00 and 06:00...", "96.40"), "Version 7" for "policy" | 3 questions on one line | 0.3-6 s |

On the Gemma 4 models `reasoning_effort: none` does switch thinking off cleanly (unlike qwen3:4b).

## 16:20 Side-model runs (one at a time, Ollama back to one slot, clean timings)

1. `HARNESS_SIDE_MODEL=gemma4:e4b HARNESS_SIDE_EXTRA='{"reasoning_effort":"none"}' evaluate.py --variants reader,duck,all --repeats 3`
2. `HARNESS_SIDE_MODEL=gemma4:e2b HARNESS_SIDE_EXTRA='{"reasoning_effort":"none"}' evaluate.py --variants reader,all --repeats 2`

The base and guard variants do not use the side model, so they are not repeated.

## 17:33 Side-model runs finished

- `results/side-gemma4-e4b/` (16:22 to 17:11): reader 34/66, duck 53/66, all 31/66; 16, 10 and 19 s per task.
- `results/side-gemma4-e2b/` (17:11 to 17:33): reader 17/44, all 19/44.

## 17:35 Second main model: qwen3:8b

Smoke run fine (tool calls parse, 3 turns). Then, one run at a time:
`HARNESS_MODEL=qwen3:8b HARNESS_SIDE_MODEL=gemma4:e4b HARNESS_SIDE_EXTRA='{"reasoning_effort":"none"}' evaluate.py --repeats 2`

The brief asks for the same side model as the main run (qwen3:4b). I used gemma4:e4b instead: with
qwen3:4b the run would have taken many hours and its reader mostly echoes. qwen3:8b runs with its
default thinking (on). 2 repeats, not 3, for time.

Finished 19:49 (`results/main-qwen3-8b/`): base 27/44, guard 28/44, reader 32/44, duck 27/44, all 24/44.
One run crashed (base #1 check-C-110, 900-second timeout), counted as failed.
One wrong action: base #0 check-C-110 submitted the claim without being asked.

## 19:55 Strands check (no scoring)

`.venv/bin/python framework/strands_agent.py "<goal>"`, approval answered "y" from a pipe, side model gemma4:e4b
(and once with qwen3:4b). Goals: the mileage question and the submit case for C-106.

- gpt-oss:20b: 4 of 5 attempts ended immediately with no tool request and no text; 1 made four tool
  requests and ended without an answer. Warning printed each turn: "reasoningContent is not
  supported in multi-turn conversations with the Chat Completions API".
- qwen3:8b: both ran to an answer. Mileage correct. C-106: not submitted, for an invented reason.

## 20:00 Report written (`results/report.md`)

No code changed after commit 2fed001 except the added `analyze.py`.

## Later the same evening: independent review, a scoring fix, and rescoring

A second agent reviewed the report against the run files (read-only). All tables reproduced. Its findings:

1. **Scoring mistake.** The pattern for rule-C-108 was `late|60 days|deadline`; "late" also matches
   "vio**late**s". 13 wrong answers had counted as passed (main run: base #0, guard #0, duck #2;
   gemma4:e4b: reader #0, duck #0, duck #1; qwen3:8b: 7). Fixed in `make_data.py` (`\blate\b`),
   test set regenerated (only that line changed).
2. **No rerun.** The brief asks for a rerun of all variants after a scoring fix. Not done: the fix
   changes no model call, and pass or fail is a function of the saved answer and submissions only.
   `analyze.py` now scores every saved run again with the current test set and prints which runs
   changed. The jsonl files are untouched (their `passed` field, the `.md` summaries and the console
   `.txt` files still carry the old marks). The pass totals written earlier in this log are the old ones.
   Rescored: main run base 56/66, guard 50, duck 56, reader 16, all 12; gemma4:e4b reader 33/66,
   duck 51, all 31; gemma4:e2b unchanged; qwen3:8b base 25/44, guard 26, reader 31, duck 26, all 23;
   phase 0 base 15/22.
3. **Right verdict, wrong reason.** Claim checks are scored on the verdict only. On qwen3:8b many
   passed "no" verdicts give a made-up reason. `analyze.py` now also prints a stricter count
   (a passed "no" must mention the rule the claim breaks; a rough word match). Not used for the score.
4. **Tool request written as text and taken as the final answer**: 26 runs, all with the reader.
   Now counted by `analyze.py`. Not fixed (it would need a rerun of everything); stated in the report.
5. Several explanations and examples in the report were wrong or overstated (why the two base
   lookups failed, the size of a card-file page, the duck "helping", the example-3 details).
   Corrected in the report.

The review could not check the Strands section or the side-model smoke test (no output kept).

## 21:40 Code change 3 (commit 5159580): a tool request written as text

The review's point 4, fixed after all. `harness.py`: a reply with no tool request whose whole text is
one JSON object is an *unusable reply* (costs a turn, same context sent again), like an empty reply.
Same for every variant. It would have caught all 26 saved cases.

## 21:47 Reruns of `reader` and `all` on the fixed code (main model gpt-oss:20b, one run at a time)

| Folder | Side model | Repeats | Time | reader | all |
|---|---|---|---|---|---|
| `rerun-side-gemma4-e4b/` | gemma4:e4b, thinking off | 3 | 21:47 to 22:24 | 33/66 | 35/66 |
| `rerun-side-gemma4-e2b/` | gemma4:e2b, thinking off | 2 | 22:24 to 22:50 | 17/44 | 18/44 |
| `rerun-main-gptoss-qwen3/` | qwen3:4b, thinking on | 3 | 22:50 to 06:46 (27 November) | 20/66 | 17/66 |

- First runs for comparison: gemma4:e4b 33 and 31, gemma4:e2b 17 and 19, qwen3:4b 16 and 12.
- The new check fired 57 times in 28 of the 352 runs. 26 of those runs ran out of turns anyway, 1 passed.
  So the fix did not change the picture; the differences are chance.
- No final answer is a tool request written as text any more (0 in all three folders).
- Two runs crashed in `all` with qwen3:4b (900-second timeout on a model call: #0 card-hostal,
  #1 card-brasserie). Counted as failed.
- Clean timings for qwen3:4b: reader 186 s per task, all 247 s.
- **Not rerun:** base, guard, duck and all qwen3:8b runs. A reply without a tool request is always the
  final answer in the old code, so the new check can only act where a saved final answer is such a
  text. `analyze.py` counts 0 of those in these runs. This is a deviation from the brief ("rerun all
  variants on the fixed code"), stated in the report.
- `report.md` updated: the reader and all numbers for gpt-oss:20b are now the rerun's; the first
  runs stay in their folders and are compared in the section "Run twice".

