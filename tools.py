"""The tools: ordinary functions, plus a description the model reads.

The model never runs these. It writes a request ("call read_file with
path=policy.md"), and the harness runs the function and sends back the text.
"""
import json
from pathlib import Path

FOLDER = Path(__file__).parent / "data"   # the only folder the tools can reach
PAGE = 400                                # lines per read_file call
OUTBOX = Path(__file__).parent / "outbox" / "submitted.jsonl"


def inside_folder(path):
    """A wall, not a request: no path may leave the data folder."""
    full = (FOLDER / path).resolve()
    if not full.is_relative_to(FOLDER.resolve()):
        raise ValueError(f"{path} is outside the folder")
    return full


def list_files(folder="."):
    found = sorted(p.relative_to(FOLDER).as_posix()
                   for p in inside_folder(folder).rglob("*") if p.is_file())
    return "\n".join(found) or "(no files)"


def read_file(path, start_line=1, expect=None):
    full = inside_folder(path)
    if not full.is_file():
        raise FileNotFoundError(f"no file called {path}")
    lines = full.read_text().splitlines()
    start = max(int(start_line), 1)
    page = lines[start - 1:start - 1 + PAGE]
    end = start + len(page) - 1
    footer = f"\n[lines {start}-{end} of {len(lines)}"
    footer += f"; call again with start_line={end + 1} for more]" if end < len(lines) else "]"
    return "\n".join(page) + footer


def submit_claim(claim_id, amount_eur, note=""):
    """An action with a consequence. The harness asks before it runs."""
    OUTBOX.parent.mkdir(parents=True, exist_ok=True)
    with OUTBOX.open("a") as f:
        f.write(json.dumps({"claim_id": claim_id, "amount_eur": float(amount_eur),
                            "note": note}) + "\n")
    return f"Claim {claim_id} submitted for payment: {float(amount_eur):.2f} EUR."


TOOLS = {"list_files": list_files, "read_file": read_file, "submit_claim": submit_claim}
ACTS = {"submit_claim"}                  # tools that change something: ask first


def schemas(with_expect=False):
    """What the model reads about each tool. This text is part of the context."""
    read_params = {"path": {"type": "string", "description": "File path, e.g. claims/C-101.txt"},
                   "start_line": {"type": "integer", "description": f"First line to read; "
                                  f"each call returns at most {PAGE} lines"}}
    if with_expect:
        read_params["expect"] = {"type": "string", "description":
                                 "What you are looking for in the file, e.g. 'the hotel limit for Berlin'"}
    return [
        {"type": "function", "function": {
            "name": "list_files", "description": "List the files in the folder.",
            "parameters": {"type": "object", "properties": {
                "folder": {"type": "string", "description": "Subfolder, default the whole folder"}}}}},
        {"type": "function", "function": {
            "name": "read_file", "description": "Read a text file, a page of lines at a time.",
            "parameters": {"type": "object", "properties": read_params, "required": ["path"]}}},
        {"type": "function", "function": {
            "name": "submit_claim", "description": "Submit an expense claim for payment. "
            "Only for claims that are within the policy.",
            "parameters": {"type": "object", "properties": {
                "claim_id": {"type": "string"}, "amount_eur": {"type": "number"},
                "note": {"type": "string"}}, "required": ["claim_id", "amount_eur"]}}},
    ]
