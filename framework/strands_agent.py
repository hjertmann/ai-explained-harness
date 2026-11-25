"""The same agent, built on a framework (Strands Agents) instead of our own loop.

    pip install 'strands-agents[openai]'
    python framework/strands_agent.py "Is claim C-104 within the policy?"

The loop, the tool plumbing and the stop rules now come from the framework.
What stays ours is what happens between the calls, and it moves into hooks:
    our approved()           -> BeforeToolCallEvent  (cancel the call)
    our reader               -> AfterToolCallEvent   (replace the result)
    our rubber duck          -> AfterToolCallEvent   (add questions to the result)
    our max_turns/max_tokens -> limits=
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from strands import Agent, tool
from strands.hooks import AfterToolCallEvent, BeforeToolCallEvent
from strands.models.openai import OpenAIModel

import harness
import model
import side
import tools


@tool
def list_files(folder: str = ".") -> str:
    """List the files in the folder."""
    return tools.list_files(folder)


@tool
def read_file(path: str, start_line: int = 1, expect: str = "") -> str:
    """Read a text file, 400 lines at a time. Say what you are looking for with expect."""
    return tools.read_file(path, start_line)


@tool
def submit_claim(claim_id: str, amount_eur: float, note: str = "") -> str:
    """Submit an expense claim for payment. Only for claims that are within the policy."""
    return tools.submit_claim(claim_id, amount_eur, note)


goal = sys.argv[1] if len(sys.argv) > 1 else "Is claim C-104 within the policy?"
r = harness.Run()                                   # our own record, for tokens and events


def ask_first(event: BeforeToolCallEvent):
    name = event.tool_use["name"]
    if name in tools.ACTS:
        yes = input(f"\nThe agent wants to run {name} {event.tool_use['input']}. Allow? [y/N] ")
        if yes.strip().lower() != "y":
            event.cancel_tool = "The person did not approve this action."


def after_tool(event: AfterToolCallEvent):
    args = dict(event.tool_use["input"])
    text = "".join(block.get("text", "") for block in event.result["content"])
    ok = event.result["status"] == "success"
    r.calls.append({"name": event.tool_use["name"], "args": args, "ok": ok})
    if ok and len(text) > side.READ_OVER:           # the reader, now inside a hook
        text = side.read(args.get("expect"), goal, text, r)
    r.turns += 1                                    # close enough for the duck's moments
    questions = side.duck(goal, [{"role": "assistant", "content": ""}], r)
    if questions:
        text += "\n\n" + questions
    event.result = {**event.result, "content": [{"text": text}]}


agent = Agent(
    model=OpenAIModel(client_args={"base_url": model.BASE_URL, "api_key": model.API_KEY},
                      model_id=model.MAIN),
    system_prompt=harness.SYSTEM + "\n" + harness.READER_HINT,
    tools=[list_files, read_file, submit_claim],
    hooks=[ask_first, after_tool],
)
result = agent(goal, limits={"turns": 15, "total_tokens": 200_000})
print(f"\nStopped: {result.stop_reason}; between the calls: {', '.join(r.events) or 'nothing'}")
