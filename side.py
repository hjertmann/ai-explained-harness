"""Two helpers that use a second, smaller model, so the main context stays clean.

The reader sits between a tool and the main model: it reads a long result and
passes on only what was asked for. The rubber duck sits beside the loop: at a
few moments it asks the main model to explain itself. Neither ever sees the
whole conversation.
"""
import model

READ_OVER = 2000          # characters; shorter results go straight into the context

READER = """You read a tool result for an agent. Report only what the agent is looking for,
and copy exact values (numbers, dates, names) as they appear. If it is not in the
text, say so in one line. Never guess. Keep it short."""

DUCK = """You are a rubber duck sitting next to an agent that works on a task.
You never solve, suggest, judge or correct anything. Ask the 1 to 3 questions that
would make the agent explain its reasoning out loud. Write only the questions."""

QUIET = 3                 # turns the duck stays quiet after it spoke
MOST = 3                  # times per task at most
LONG = 8                  # turns after which a task counts as long


def read(expect, goal, result, r):
    body, _, footer = result.rpartition("\n[lines ")          # keep the paging note as it is
    if not body:
        body, footer = result, ""
    looking_for = expect or f"Whatever matters for this task: {goal}"
    reply, used = model.chat(model.SIDE, [
        {"role": "system", "content": READER},
        {"role": "user", "content": f"The agent is looking for: {looking_for}\n\n---\n{body}"}])
    r.tokens["reader"] += used
    r.events.append("reader")
    note = f"\n[a smaller model read {len(body)} characters for you and reported only this]"
    return model.text_of(reply) + note + (f"\n[lines {footer}" if footer else "")


def moment(r):
    """When is a question worth the interruption? Never on a plain tool call."""
    calls = r.calls
    if len(calls) >= 2 and not calls[-1]["ok"] and not calls[-2]["ok"]:
        return "stuck"                                         # two failures in a row
    last = calls[-1] if calls else None
    if last and sum(c["name"] == last["name"] and c["args"] == last["args"] for c in calls) >= 3:
        return "circling"                                      # the same request a third time
    if r.turns >= LONG:
        return "long"
    return None


def duck(goal, context, r):
    why = moment(r)
    if not why or r.turns - r.duck_turn <= QUIET or r.duck_times >= MOST:
        return None
    said = next((m["content"] for m in reversed(context)
                 if m["role"] == "assistant" and m["content"]), "(nothing yet)")
    recent = "\n".join(f"- {c['name']} {c['args']} -> {'ok' if c['ok'] else 'failed'}"
                       for c in r.calls[-5:])
    reply, used = model.chat(model.SIDE, [
        {"role": "system", "content": DUCK},
        {"role": "user", "content": f"The task: {goal}\n\nWhat the agent last said: "
                                    f"{said[-1500:]}\n\nIts last requests:\n{recent}"}])
    r.tokens["duck"] += used
    questions = [line.strip() for line in model.text_of(reply).splitlines() if "?" in line][:3]
    if not questions:
        return None
    r.duck_turn, r.duck_times = r.turns, r.duck_times + 1
    r.events.append(f"duck ({why})")
    return ("[Rubber duck] Explain your reasoning to me:\n" + "\n".join(questions) +
            "\nAnswer these for yourself, close any gap with the tools, then go on.")
