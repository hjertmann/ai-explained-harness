# A small agent harness, built by hand

Companion code for **"Building Your Own Harness"** in the *AI, explained* series on Medium. It is a working agent harness of about 300 lines of plain Python, with no framework and no dependencies. You can read it in one sitting and see every step the software takes around the model.

The agent helps a finance team check expense claims against a travel policy. It can list and read files in one folder and submit a claim for payment. All the files are made up.

## What is in it

| File | What it shows |
|---|---|
| `model.py` | One call to a model: the whole context goes out, one reply comes back. Works with any OpenAI-compatible endpoint, Ollama on your own machine by default. |
| `tools.py` | The tools: ordinary functions, plus the description the model reads. A path check keeps every tool inside `data/`. |
| `harness.py` | The loop (`run`), the stop rules, and what happens around each tool call (`use_tool`): approval for actions, a note when a failed request is repeated, and the hand-over to the reader. |
| `side.py` | Two helpers on a second, smaller model. The **reader** reads long tool output and passes on only what the agent asked for. The **rubber duck** asks the agent 1 to 3 questions at a few moments: when it is stuck, going in circles or taking long. |
| `run.py` | Ask one question and watch every step. |
| `evaluate.py` | Runs the test set (`tests/cases.jsonl`, 22 cases) on each variant of the harness and scores the answers and the actions. |
| `framework/strands_agent.py` | The same agent on a framework ([Strands Agents](https://strandsagents.com)), so you can see which of our pieces become hooks. |
| `make_data.py` | Makes the example folder and the test set from a fixed seed, so the right answers always match the files. |

## Try it

You need Python 3.11 or newer and [Ollama](https://ollama.com).

```bash
ollama pull gpt-oss:20b        # the main model (about 14 GB)
ollama pull qwen3:4b           # the smaller side model
python make_data.py            # only needed if you change the data
python run.py "Is claim C-104 within the policy?"
python run.py --reader --duck --repeat-guard "Is Maria Jensen's claim within the policy?"
python evaluate.py --repeats 1
```

Ollama uses a small context window by default. Give both models room before you start, for example `OLLAMA_CONTEXT_LENGTH=32768 ollama serve`.

Other models and providers are set with environment variables:

```bash
export HARNESS_BASE_URL=https://openrouter.ai/api/v1   # any OpenAI-compatible endpoint
export HARNESS_API_KEY=...
export HARNESS_MODEL=...          # does the task
export HARNESS_SIDE_MODEL=...     # reader and duck
export HARNESS_MODEL_EXTRA='{"reasoning_effort": "low"}'   # extra request fields, optional
```

## The variants in the test

| Variant | What is switched on |
|---|---|
| `base` | The loop, stop rules (turns and tokens), approval before an action |
| `guard` | + a note when a request that already failed is sent again |
| `reader` | + the reader on every tool result over 2,000 characters |
| `duck` | + the rubber duck |
| `all` | all of the above |

Every run is saved in full in `results/<time>.jsonl`, and the summary goes to `results/<time>.md`. A test is passed only when the answer is right **and** the agent submitted exactly the claims it should, with the right total.

## What this is not

It is a teaching harness. It has no streaming, no memory between tasks, no summarizing of long conversations and no sandbox for running code. The tools can only read one folder and write one file. Before you build something like this for real work, read the article's section on when building your own is worth it.

## License

MIT
