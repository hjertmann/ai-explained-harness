"""A small agent harness with no framework: the loop, and what happens between the calls.

Read it top to bottom: run() is the loop, use_tool() is what happens around
each tool call, and side.py holds the two helpers that use a second model.
"""
import json
from dataclasses import dataclass, field

import model
import side
import tools

SYSTEM = """You help a finance team check expense claims against the travel policy.
The folder holds policy.md, the claims in claims/ and card-transactions.csv.
Look things up with the tools instead of guessing. When you are done, give a short answer."""

READER_HINT = ("Long tool output is read for you by a smaller model, which keeps your "
               "context small. Say what you are looking for with expect.")

SAME_AGAIN = ("[harness] This exact request already failed. Running it again will not "
              "help: try something else, or say what is missing.")


@dataclass
class Settings:
    max_turns: int = 15              # stop rule: turns
    max_tokens: int = 200_000        # stop rule: budget for the whole task
    repeat_guard: bool = False       # note on a failed request that is repeated
    reader: bool = False             # long tool output goes to the side model
    duck: bool = False               # the rubber duck asks questions at certain moments
    approve: object = None           # function(name, args) -> bool; None asks on the terminal
    trace: bool = False              # print every step


@dataclass
class Run:
    """What happened, for the person and for the test."""
    answer: str = ""
    stop: str = ""
    turns: int = 0
    tokens: dict = field(default_factory=lambda: {"main": 0, "reader": 0, "duck": 0})
    calls: list = field(default_factory=list)     # every tool request: name, args, ok
    events: list = field(default_factory=list)    # what the harness did between the calls
    duck_turn: int = -99                          # when the duck last spoke
    duck_times: int = 0
    peak: int = 0                                 # largest single context sent to the main model, in tokens
    log: list = field(default_factory=list)       # what the reader, duck and guard said (does not change the run)


def run(goal, settings=Settings()):
    system = SYSTEM + ("\n" + READER_HINT if settings.reader else "")
    context = [{"role": "system", "content": system}, {"role": "user", "content": goal}]
    r = Run()
    while True:
        if r.turns >= settings.max_turns:                       # stop rules first
            r.stop = "max turns"
            break
        if sum(r.tokens.values()) >= settings.max_tokens:
            r.stop = "budget"
            break
        r.turns += 1
        try:
            reply, used = model.chat(model.MAIN, context, tools.schemas(settings.reader))
        except model.Unreadable as error:                       # broken tool request: ask again
            again(r, settings, f"unreadable: {error}")
            continue
        r.tokens["main"] += used
        r.peak = max(r.peak, model.LAST.get("prompt_tokens", 0))
        calls = reply.get("tool_calls") or []
        if not calls and not model.text_of(reply):              # nothing came back: ask again
            again(r, settings, "empty")
            continue
        if not calls and request_as_text(model.text_of(reply)):  # a request written as text: ask again
            again(r, settings, f"tool request written as text: {model.text_of(reply)}")
            continue
        context.append({"role": "assistant", "content": reply.get("content") or "",
                        **({"tool_calls": calls} if calls else {})})
        if not calls:                                           # no request: that is the answer
            r.answer, r.stop = model.text_of(reply), "answered"
            break
        for call in calls:                                      # run each request, add the result
            result = use_tool(call, goal, settings, r)
            context.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": result})
        if settings.duck:                                       # between the calls
            questions = side.duck(goal, context, r)
            if questions:
                context.append({"role": "user", "content": questions})
                r.log.append({"what": "duck", "turn": r.turns, "call": len(r.calls), "text": questions})
                show(settings, "duck", questions)
    return r


def request_as_text(text):
    """True if the whole reply is one JSON object: a tool request the model wrote as text."""
    text = text.strip()
    if not (text.startswith("{") and text.endswith("}")):
        return False
    try:
        return isinstance(json.loads(text), dict)
    except ValueError:
        return False


def again(r, settings, why):
    """The reply could not be used. It costs a turn; the same context goes out again."""
    r.events.append("unusable reply")
    r.log.append({"what": "unusable reply", "turn": r.turns, "call": len(r.calls), "text": why[:400]})
    show(settings, "harness", f"unusable reply ({why[:120]}), asking again")


def use_tool(call, goal, settings, r):
    name = call["function"]["name"]
    args = call["function"].get("arguments") or {}
    if isinstance(args, str):
        try:
            args = json.loads(args or "{}")
        except json.JSONDecodeError:
            args = None
    expect = args.pop("expect", None) if isinstance(args, dict) else None

    # before the tool
    if args is None:
        result, ok = "Error: the arguments are not valid JSON.", False
    elif name not in tools.TOOLS:
        result, ok = f"Error: there is no tool called {name}.", False
    elif name in tools.ACTS and not approved(name, args, settings, r):
        result, ok = "The person did not approve this action.", False
    else:
        try:
            result, ok = tools.TOOLS[name](**args), True
        except Exception as error:                              # the error goes back as text
            result, ok = f"Error: {error}", False
    r.calls.append({"name": name, "args": args, "ok": ok})
    show(settings, "call", f"{name} {args} -> {'ok' if ok else 'failed'}, {len(result)} characters")

    # after the tool
    if not ok and settings.repeat_guard and r.calls[-1] in r.calls[:-1]:
        result += "\n" + SAME_AGAIN
        r.events.append("repeat guard")
        r.log.append({"what": "guard", "turn": r.turns, "call": len(r.calls)})
    if ok and settings.reader and len(result) > side.READ_OVER:
        size = len(result)
        result = side.read(expect, goal, result, r)
        r.log.append({"what": "reader", "turn": r.turns, "call": len(r.calls), "expect": expect,
                      "characters_in": size, "text": result})
        show(settings, "reader", result)
    return result


def approved(name, args, settings, r):
    if settings.approve:
        ok = settings.approve(name, args)
    else:
        ok = input(f"\nThe agent wants to run {name} {args}. Allow? [y/N] ").strip().lower() == "y"
    r.events.append(f"approval {name}: {'yes' if ok else 'no'}")
    return ok


def show(settings, what, text):
    if settings.trace:
        print(f"  [{what}] {text}")
