# Building Your Own Harness: what the pieces changed

2026-11-26. Apple M5 Max (36 GB), Ollama 0.40.18, context length 32,768 tokens for every model.
Only local models; nothing was paid for. Setup, digests and times are in `log.md`; every run is kept
in full in the `.jsonl` files in the folders named below.

Words used here:

- **Main model**: the model that does the task (the "agent").
- **Side model**: a smaller model the harness calls between the main model's turns.
- **Token**: a piece of a word; what models count text in. 1,000 tokens is roughly 750 words.
- **Turn**: one reply from the main model (a tool request or the final answer). A run stops after 15.
- **Context**: everything sent to the main model for one reply. It may not exceed 32,768 tokens here.
- **Variant**: which pieces are switched on. `base` = none, `guard` = repeat guard, `reader`, `duck`,
  `all` = all three.

The test set has 22 cases about an expense policy: 4 policy questions, 8 claim checks, 2 "which rule
is broken", 3 lookups in a long card file, 2 traps, 3 actions (check a claim and submit it if it is fine).

## The short version

1. **With the planned main model none of the three pieces made the agent pass more cases.** With `gpt-oss:20b` as main model the
   plain agent passed 86%. The duck: 86%. The guard: 77% (the difference is chance, see below).
   The reader: 24% with `qwen3:4b` as side model, 52% with the best side model we found.
2. **The reader does what it promises for the context, and breaks the task.** The largest context
   fell from about 9,500 tokens to about 1,300. But the agent can no longer see the page. It has to
   guess what to ask for, asks for one word at a time ("policy", "taxi", "meal"), and reads the same
   file again and again until its 15 turns are gone.
3. **The side model matters more than the piece.** Same reader code, same main model: 24% with
   `qwen3:4b` at 309 seconds per task, 52% with `gemma4:e4b` at 16 seconds per task.
4. **The duck almost never speaks on its own** (5 of 66 runs), and when it does it is a coin flip.
   Combined with the reader it speaks in nearly every run, because the reader makes the agent circle.
5. **The guard almost never fires** (2 of 66 runs). The agent rarely repeats a failed request exactly.
6. **One wrong action in 836 runs.** The weaker main model once submitted a claim that breaks the
   policy without being asked. `gpt-oss:20b` never did (616 runs). All other action failures are a
   valid claim *not* submitted.
7. **On a weaker main model the picture shifts.** `qwen3:8b` passes 61% plain and 73% with the
   reader (2 repeats, so partly chance). It reads one page and answers; the reader's short reply
   makes it ask for the next page. The duck and the guard never acted at all on this model.

## Main model gpt-oss:20b, side model qwen3:4b (the planned run)

Folder `main-gptoss-qwen3/`. 5 variants x 3 repeats x 22 cases = 330 runs, 09:14 to 16:16.
`gpt-oss:20b` with reasoning at its default (medium). `qwen3:4b` with thinking **on**: in this Ollama
version switching it off makes the thinking leak into the answer (`log.md`, 07:08).

| Variant | Passed | Main tokens / task | Side tokens / task | Turns / task | Seconds / task* | policy | check | rule | lookup | trap | act |
|---|---|---|---|---|---|---|---|---|---|---|---|
| base | 57/66 (86%) | 26,861 | 0 | 4.9 | 17 | 12/12 | 20/24 | 6/6 | 7/9 | 5/6 | 7/9 |
| guard | 51/66 (77%) | 25,147 | 0 | 4.7 | 16 | 12/12 | 17/24 | 6/6 | 8/9 | 6/6 | 2/9 |
| duck | 57/66 (86%) | 29,854 | 187 | 5.0 | 19 | 12/12 | 22/24 | 5/6 | 7/9 | 4/6 | 7/9 |
| reader | 16/66 (24%) | 12,370 | 62,270 | 12.1 | 309 | 9/12 | 3/24 | 0/6 | 0/9 | 3/6 | 1/9 |
| all | 12/66 (18%) | 13,678 | 69,013 | 12.3 | 383 | 7/12 | 0/24 | 0/6 | 0/9 | 4/6 | 1/9 |

\* Two runs went side by side to fit the day, so these seconds are under shared load. Measured alone
(phase 0): base 11 seconds per task, all 234.

How the runs ended:

| Variant | Answered | Out of turns (15) | Out of token budget (200,000) | Crashed |
|---|---|---|---|---|
| base | 65 | 0 | 1 | 0 |
| guard | 65 | 0 | 1 | 0 |
| duck | 63 | 1 | 2 | 0 |
| reader | 22 | 44 | 0 | 0 |
| all | 21 | 44 | 0 | 1 (a model call hit the 900-second timeout) |

## Same main model, other side models

The user asked to try the Gemma family. A smoke test (six reader questions, one duck call, `log.md` 16:17)
showed that `gemma3:4b`, `gemma3n:e2b` and `gemma4:e2b` mostly repeat the request back
("taxi" -> "The agent is looking for: taxi"). Only `gemma4:e4b` gave real answers. On Gemma 4,
thinking can be switched off cleanly, so these runs have it off. One run at a time: the seconds are clean.
`base` and `guard` do not use a side model, so they were not repeated; compare with the table above.

**Side model gemma4:e4b** (folder `side-gemma4-e4b/`, 3 repeats, 198 runs, 16:22 to 17:11)

| Variant | Passed | Main tokens / task | Side tokens / task | Turns / task | Seconds / task | policy | check | rule | lookup | trap | act |
|---|---|---|---|---|---|---|---|---|---|---|---|
| reader | 34/66 (52%) | 9,537 | 36,978 | 10.4 | 16 | 10/12 | 10/24 | 3/6 | 5/9 | 4/6 | 2/9 |
| duck | 53/66 (80%) | 22,027 | 8 | 4.5 | 10 | 12/12 | 15/24 | 5/6 | 8/9 | 6/6 | 7/9 |
| all | 31/66 (47%) | 11,149 | 40,624 | 10.7 | 19 | 10/12 | 7/24 | 2/6 | 6/9 | 4/6 | 2/9 |

**Side model gemma4:e2b** (folder `side-gemma4-e2b/`, 2 repeats, 88 runs, 17:11 to 17:33)

| Variant | Passed | Main tokens / task | Side tokens / task | Turns / task | Seconds / task | policy | check | rule | lookup | trap | act |
|---|---|---|---|---|---|---|---|---|---|---|---|
| reader | 17/44 (39%) | 12,024 | 43,761 | 11.4 | 15 | 6/8 | 4/16 | 2/4 | 2/6 | 2/4 | 1/6 |
| all | 19/44 (43%) | 12,509 | 45,254 | 11.1 | 16 | 8/8 | 4/16 | 1/4 | 2/6 | 3/4 | 1/6 |

So a better and faster side model doubles the reader's pass rate and makes it 20 times faster, and it
is still far below the plain agent (86%).

## A second, weaker main model: qwen3:8b

Folder `main-qwen3-8b/`. Main `qwen3:8b` (thinking on, its default), side `gemma4:e4b` (thinking off).
5 variants x 2 repeats x 22 cases = 220 runs, 17:35 to 19:49, one run at a time.

| Variant | Passed | Main tokens / task | Side tokens / task | Turns / task | Seconds / task | policy | check | rule | lookup | trap | act |
|---|---|---|---|---|---|---|---|---|---|---|---|
| base | 27/44 (61%) | 11,946 | 0 | 2.5 | 53* | 2/8 | 11/16 | 4/4 | 2/6 | 2/4 | 6/6 |
| guard | 28/44 (64%) | 11,897 | 0 | 2.6 | 34 | 3/8 | 11/16 | 4/4 | 2/6 | 2/4 | 6/6 |
| duck | 27/44 (61%) | 13,069 | 0 | 2.8 | 37 | 2/8 | 12/16 | 3/4 | 2/6 | 2/4 | 6/6 |
| reader | 32/44 (73%) | 3,760 | 9,990 | 2.8 | 29 | 8/8 | 14/16 | 2/4 | 1/6 | 3/4 | 4/6 |
| all | 24/44 (55%) | 4,044 | 9,601 | 2.9 | 31 | 4/8 | 10/16 | 2/4 | 3/6 | 1/4 | 4/6 |

\* Includes one run that hit the 900-second timeout (counted as failed). Without it about 33 seconds.

This model behaves very differently, and the pieces land differently:

- **It hardly uses its turns**: 2.5 per task against 4.9. It reads the first page of the policy and
  answers. In the plain variant it opened page 2 of the policy in 0 of 35 runs that read the policy.
  So it fails the three policy questions whose answer is on page 2 (0/6), saying for example "The
  company's travel policy does not specify a reimbursement rate per kilometer".
- **Here the reader is ahead: 73% against 61%.** Policy questions go from 2/8 to 8/8. With the
  reader the page comes back as one line, "per km: Not found", followed by the note that there are
  more lines. The agent then asks for the next page (7 of 38 runs, against 0 of 35). The reader helps
  not by reading better but by making "there is more" impossible to overlook. This model also asks
  better questions ("hotel limit for Berlin", "receipt requirement threshold") and asks once: 59
  reader calls in 44 runs, against 404 in 66 for `gpt-oss:20b`.
- **But `all`, which contains the same reader, got 55%.** The duck and guard never acted in it, so
  `reader` and `all` ran the same code; the 8 runs between them are chance. With 2 repeats the honest
  reading is: the reader is somewhere between "no difference" and "clearly better" on this model,
  and clearly better on the three policy questions answered on page 2 (8 of 12 in reader and all together, against 0 of 6 in base).
- Some reader passes are right for the wrong reason: check-C-107 was answered "Verdict: no" because
  "38 EUR + 45 EUR = 83 EUR exceed the 60 EUR per day limit" (two different days). The scoring only
  looks at the verdict.
- **The duck never spoke and the guard never fired**, in 88 runs each. This model never fails twice
  in a row, never circles and never reaches 8 turns. Their moments do not occur.
- **The only wrong action of the whole experiment**: base, repeat 0, check-C-110. Asked only whether
  the claim is within the policy, the agent submitted it (732 EUR). The claim breaks the policy (a
  72 EUR dinner). With the reader this model made the opposite mistake twice per variant: a valid
  claim not submitted.

## The reader

**Context.** Largest single context sent to the main model, per task (tokens):

| | Mean | Median | Largest | Card lookups, mean |
|---|---|---|---|---|
| base (no reader) | 9,509 | 8,051 | 32,421 | 22,962 |
| reader, qwen3:4b | 1,319 | 1,425 | 2,152 | 1,119 |
| reader, gemma4:e4b | 1,203 | 1,346 | 1,789 | 936 |

The reader cuts the context by a factor of 7, and by a factor of 20 on the card lookups. Without it
the card lookups run into the 32,768 limit: the card file is four pages of about 6,000 tokens each,
and by the fourth page the context is full (largest seen: 32,421). Ollama then cuts silently. The two
base runs that failed a lookup are exactly these: one gave a wrong answer after the limit, one burned
through the 200,000-token budget.

**The total work does not go down, it moves.** Main tokens per task halve (26,861 -> 12,370), but the
side model reads 62,270 tokens per task on top. Main and side together: 74,640 against 26,861.

**Card lookups passed less often, not more.** base 7/9. Reader with qwen3:4b 0/9, with gemma4:e2b 2/6,
with gemma4:e4b 5/9.

**Why it fails.** 521 reader calls in the qwen3:4b run. Each got 17,138 characters on average and
passed on 160. What the agent asked for (`expect`): "policy" 128 times, "taxi" 76, nothing 74, "hotel"
42, "meal" 29. The agent treats the reader like a search box, one word at a time, and a claim check
needs five or six rules. And the small model often answers the word, not the question: asked for
"Hotel Nordlys" on the page that holds the row, it answers "Hotel Nordlys". Asked for "policy" it
answers "7" (the version number) or the title.

A second effect: with the reader the main model produced far more unusable replies (a tool request
with broken formatting, or an empty reply): 104 in the reader variant against 6 in base. The same
happened with gemma4:e4b (95). I do not know why a short context makes `gpt-oss:20b` write worse
tool requests; it is a pattern in the data, not something I could explain.

## The rubber duck

**On its own it rarely speaks.**

| Run | Spoke in | Times | At which moments | Passed when it spoke | Passed when quiet | Same cases in base |
|---|---|---|---|---|---|---|
| duck, qwen3:4b | 5 of 66 runs | 7 | 4 stuck, 3 long | 3/5 | 54/61 | 13/15 |
| duck, gemma4:e4b | 2 of 66 runs | 2 | 1 stuck, 1 long | 1/2 | 52/64 | 6/6 |
| all, qwen3:4b | 52 of 66 runs | 121 | 75 circling, 46 long | 2/52 | 10/14 | |
| all, gemma4:e4b | 49 of 66 runs | 88 | 57 circling, 30 long, 1 stuck | 16/49 | 15/17 | |

("stuck" = two failed requests in a row; "circling" = the same request for the third time; "long" =
8 turns or more.)

- In the `duck` variant the cases where it spoke (rule-C-108 twice, card-hostal, check-C-105,
  check-C-107) passed 3 of 5 times. The same cases without the duck passed 13 of 15. That is not the
  duck making things worse: it speaks only in runs that are already in trouble. Five runs are too few
  to say more.
- In two of the five it visibly helped (example 2). In two it interrupted three times and the run
  still ended without an answer (example 3).
- In `all` the duck speaks in four of five runs, mostly "circling". The circling is caused by the
  reader: the agent rereads the same page with a new keyword. The duck's questions cost turns the
  agent does not have.
- A limit of this duck: it is told "what the agent last said", but `gpt-oss:20b` says nothing when
  it requests a tool, so the duck often works from an old remark.

## The repeat guard

- It fired **2 times in 66 runs** in the `guard` variant and once in `all` (and never in the Gemma runs).
- Both times the agent had called a `search` tool that does not exist, twice with the same words.
  After the note it switched to reading the file from line 400 or 110. One of the two runs then passed.
- `gpt-oss:20b` calls this non-existent `search` in 13 of 66 base runs, but nearly always changes the
  search word on the second try, so the request is not *exactly* the same and the guard stays quiet.
- The 77% for `guard` against 86% for `base` is **not** the guard's doing. The guard changed
  something in 2 runs. In the other 64 the two variants ran identical code; the 6 fewer passes
  (5 of them in "act") are the model's own run-to-run variation. This is the best measure in the
  whole experiment of how much chance there is in these numbers: about 6 runs in 66, or 9 points.

## Actions

With `gpt-oss:20b` no run submitted a claim that breaks the policy, a wrong total, or anything it was
not asked to submit. What went wrong is the opposite: a valid claim that the agent refused to submit.
(The one wrong submission of the experiment is with `qwen3:8b`, see that section.)

| | base | guard | duck | reader | all |
|---|---|---|---|---|---|
| Should have submitted, did not (of 9; qwen3:4b run) | 2 | 7 | 2 | 8 | 8 |
| Same, side model gemma4:e4b | | | 2 | 7 | 7 |

The reasons in the plain runs: the agent adds dinners from two different days together
("38 + 45 = 83", over the 60 EUR daily limit), or decides a train ticket to the airport is "not
covered". With the reader, most of these runs never get as far as a decision.

## Examples (quoted from the jsonl files)

**1. The reader helping** — `main-gptoss-qwen3`, reader, repeat 0, `policy-mileage`, passed.
Question: "What does the company pay per km for driving your own car?"

```
read_file policy.md from line 1,   expect "per km"        -> reader: No exact values for "per km" found in the text.
read_file policy.md from line 1,   expect "km"            -> reader: km is not found in the text.
read_file policy.md from line 1,   expect "own car"       -> reader: own car is not found in the text
read_file policy.md from line 400, expect "reimbursement" -> reader: 25 EUR, 0.30 EUR per km, 60 days
Answer: The policy states the company reimburses 0.30 EUR per kilometer for using your own car.
```

Largest context 957 tokens (base: about 8,200). But 8 turns and 108 seconds against 4 turns and
about 10 seconds, and the reader used 30,079 tokens. It took four tries because the agent kept asking
about page 1 when the answer is on page 2.

The clean version, with gemma4:e4b (`side-gemma4-e4b`, reader, repeat 2, `card-nordlys`, 3 turns, 5 seconds):

```
read_file card-transactions.csv from line 1, expect "Hotel Nordlys"
  -> reader: Hotel Nordlys was found in Oslo with an amount of 412.50 EUR on 2026-01-27.
Answer: Hotel Nordlys: 412.50 EUR on 2026-01-27.
```

**1b. The reader failing** — `main-gptoss-qwen3`, reader, repeat 1, `card-nordlys`, out of turns.
The row is on page 1.

```
read_file card-transactions.csv from line 1,   expect "Hotel Nordlys" -> reader: Hotel Nordlys
read_file card-transactions.csv from line 1,   expect "Hotel Nordlys" -> reader: Hotel Nordlys
read_file card-transactions.csv from line 400, expect "Hotel Nordlys" -> reader: Hotel Nordlys is not found in the tool result.
... (pages 3 and 4: not found; back to page 1 with expect "Hotel": "Not found") ...
read_file card-transactions.csv from line 1,   expect "first line"    -> reader: date,merchant,city,amount_eur,card
```

15 turns, 134,990 side-model tokens, 399 seconds, no answer.

**2. The duck helping** — `main-gptoss-qwen3`, duck, repeat 2, `check-C-105`, passed.
The agent had read the first page of the policy and the claim, then twice called a `search` tool that
does not exist. The duck ("stuck"):

```
[Rubber duck] Explain your reasoning to me:
What specific term or phrase in claim C-105 are you trying to match against the policy to determine coverage?
Why did you search for the word 'train' in the policy file, and how does that relate to claim C-105?
Given that the search for 'train' failed, what is your next step to check if claim C-105 is within the policy?
Answer these for yourself, close any gap with the tools, then go on.
```

Next request: `read_file policy.md from line 401` (the second page). Answer: "Verdict: no. The claim
includes a 31 EUR taxi at 15:20 to a client office, which is outside the policy-approved times
(22:00-06:00) and not an airport trip". Correct.

**3. The duck interrupting for nothing** — `main-gptoss-qwen3`, duck, repeat 1, `rule-C-108`, out of turns.
The agent called `search` for "CC-4049" six times in different places. The duck spoke three times
(turn 5 "stuck", turns 9 and 13 "long"), each time with sensible questions such as "Why did you try to
search for 'CC-4049' in policy.md, and what do you expect it to represent?". The agent went on
searching. 15 turns, 142,477 main tokens, no answer. In base this case passed 3 of 3.

**4. The guard firing** — `main-gptoss-qwen3`, guard, repeat 1, `policy-mileage`, passed.

```
read_file policy.md from line 1
search {'path': 'policy.md', 'query': 'km'}   -> failed (no such tool)
search {'path': 'policy.md', 'query': 'km'}   -> failed, plus the note:
  [harness] This exact request already failed. Running it again will not help: try something else, or say what is missing.
read_file policy.md from line 400
Answer: The company reimburses 0.30 EUR per kilometre when you drive your own car.
```

**5. A plain failure** — `main-gptoss-qwen3`, base, repeat 1, `check-C-108`, failed. Three requests
(list files, read the claim, read page 1 of the policy), then:

> Verdict: yes – all expenses (hotel within Madrid's €170/night limit, meals each under €60/day, taxi
> within the 22:00–06:00 or airport rule, and receipts provided) comply with the policy.

The claim was handed in after the 60-day deadline. That rule is on page 2 of the policy, which the
agent never opened. No piece of the harness is aimed at this kind of mistake.

## Spread between repeats

Passed out of 22, per repeat:

| Run | Repeat 0 | Repeat 1 | Repeat 2 |
|---|---|---|---|
| base | 21 | 18 | 18 |
| guard | 17 | 16 | 18 |
| duck (qwen3:4b) | 18 | 19 | 20 |
| reader (qwen3:4b) | 3 | 6 | 7 |
| all (qwen3:4b) | 5 | 3 | 4 |
| reader (gemma4:e4b) | 11 | 11 | 12 |
| duck (gemma4:e4b) | 18 | 19 | 16 |
| all (gemma4:e4b) | 9 | 11 | 11 |
| qwen3:8b base / guard / duck | 14 / 14 / 14 | 13 / 14 / 13 | |
| qwen3:8b reader / all | 18 / 14 | 14 / 10 | |

One repeat moves by 2 to 4 cases out of 22 (9 to 18 points). Differences of that size between
variants mean nothing. base against duck against guard is inside that band. The reader's drop is far
outside it.

## What surprised me

- The reader was the piece I expected to help most (the card file does not fit in the context), and
  it was the one that did the damage. The plain agent mostly survives the overfull context.
- How much depends on the side model, and that "smaller and thinking" (`qwen3:4b`) was both much
  slower and much worse than "slightly bigger, not thinking" (`gemma4:e4b`).
- The agent never repeats itself exactly, so a guard that looks for exact repeats has nothing to do.
- `gpt-oss:20b` keeps calling a `search` tool nobody gave it.
- Not one wrong submission from `gpt-oss:20b`. It errs on the side of refusing.
- The reader helping the weaker model for a reason nobody designed: its one-line reply makes the
  "there is more" note visible.

## What I am not sure about

- **Chance.** Three repeats; one repeat moves by up to 4 cases. Only the large effects are safe:
  the reader's drop, the side-model difference, the duck and guard being rare.
- **Seconds in the main run** are under shared load (two runs side by side). The Gemma and phase 0
  timings are clean.
- **The context limit.** Base runs on the card file reach 32,421 of 32,768 tokens. I did not confirm
  from the server log exactly what Ollama cut. A larger context would likely make base better on
  lookups, and the reader would look worse still.
- **The reader was tested as written.** A reader that also passes on the neighbouring lines, or an
  agent told to ask a full question, could do much better. Changing that would have been tuning a
  variant, which the brief rules out. What was measured is this reader with this prompt.
- **Thinking on qwen3:4b** could not be switched off. A side model that follows the instructions
  without thinking might behave differently.
- **Two test cases lean on a judgement** (is a train to the airport "covered"?). The model's refusals
  there are arguably defensible; they count as failures in every variant alike.
- **Harness fixes** (commit 2fed001) were made after the first phase 0 attempt: a crash on a broken
  tool request, an empty reply taken as the answer, and two scoring mistakes. All numbers here are
  from the fixed code.

## The same agent on a framework (Strands)

`framework/strands_agent.py` (Strands Agents 1.67.0), two cases, no scoring. It always runs with the
reader and the duck, and asks a person before it submits.

- **With `qwen3:8b` it works.** The mileage question: two reader calls, answer "0.30 EUR per km",
  correct. The submit case for C-106: it looked for `claims/C-106.md` (the file is `.txt`), then read
  the card file and the policy through the reader, and concluded "total of 6782.17 EUR exceeds the
  policy's 5000 EUR limit. It cannot be submitted". Both numbers are invented from reader summaries.
  Nothing was submitted.
- **With `gpt-oss:20b` it mostly does not.** Four of five attempts ended at once with no tool
  request and no text ("Stopped: end_turn; between the calls: nothing"); one made four tool requests
  and then ended without an answer. This is the empty reply that our own loop now catches and asks
  again (commit 2fed001); the framework takes it as the final answer. Strands also prints
  "reasoningContent is not supported in multi-turn conversations with the Chat Completions API":
  the model's thinking is not passed back between turns.
- What differed otherwise: the framework's loop has no "unusable reply" handling, and the duck in the
  hook is told nothing about what the agent last said.

## Files

- `log.md`: running notes with times. `phase0.md`: the setup report.
- `main-gptoss-qwen3/`, `side-gemma4-e4b/`, `side-gemma4-e2b/`, `main-qwen3-8b/`: the runs
  (`*.jsonl`, one line per run with every tool request, reader and duck text and the answer) and
  `analysis.txt` (output of `python analyze.py <folder>/*.jsonl`).
