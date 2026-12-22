"""cld 4.0.0+cld.3 (cld ruling 4): run a base tool in its --hook mode and give Claude Code the JSON answer it wants.

  hook_json.py --event Stop|PreToolUse <base tool .py> [the tool's arguments ...]

The base tools keep the platform-neutral hook contract of tools/_runtime.py (block: exit 2, reason on stderr; remind:
exit 0, text on stdout; pass: exit 0, nothing). This wrapper does no judging of its own: it forwards stdin to the tool
(same Python, -I -X utf8) and only changes the form of the answer
(https://code.claude.com/docs/en/hooks):

  tool result            Stop                                   PreToolUse
  exit 2 (block)         {"decision": "block", "reason": R}     {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                                 "permissionDecision": "deny",
                                                                 "permissionDecisionReason": R}}
  exit 0 with text       {"systemMessage": T} (shown to the     {"hookSpecificOutput": {"hookEventName": "PreToolUse",
  (remind)               user; the stop is not undone, so a      "additionalContext": T}} (Claude sees it, the tool
                         reminder never becomes a block)         call goes on)
  exit 0, nothing left   nothing                                nothing

A Stop systemMessage is on the user's screen only; the model never gets it (5.2.0 KI-359). So the same text also waits in
the project's box (tools/notices.py), and the next hook whose text the model does get hands it out: additionalContext of a
tool call, or the start of a round. stop_gate.py puts its reminders there itself; only what it left out is added here. It
counts as given when that hook gave it, not when the user saw it.

and always exits 0 for those. R is the tool's stderr plus its stdout notes; T is its stdout without the
`NAME: PASS ...` lines (a pass prints nothing). Any other exit code is passed on unchanged with the tool's output (a
non-blocking error for Claude Code); stdout that is already one JSON object is passed on as it is. When the tool
file is missing or cannot be started: a message on stderr, exit 1. Under Stop that is not a block; the PreToolUse
entries setup_project_settings.py writes have "onFailure": "block" (cld review P2-2), so there any exit but 0 / 2,
a missing tool or a timeout blocks the call (https://code.claude.com/docs/en/hooks).
"""
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

EVENTS = ("Stop", "PreToolUse")
PASS = re.compile(r"^[A-Z][A-Z_]*: PASS\b")


def answer(event, code, out, err):
    """(exit code, stdout, stderr) for Claude Code from the base tool's (exit code, stdout, stderr)."""
    try:
        own = json.loads(out) if out.strip() else None
    except ValueError:
        own = None
    if code not in (0, 2) or isinstance(own, dict):
        return code, out, err
    notes = "\n".join(line.rstrip() for line in out.splitlines() if line.strip() and not PASS.match(line))
    if code == 2:
        reason = "\n".join(part for part in (err.strip(), notes) if part) or "blocked (the tool gave no reason)"
        if event == "Stop":
            value = {"decision": "block", "reason": reason}
        else:
            value = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                            "permissionDecisionReason": reason}}
        return 0, json.dumps(value) + "\n", ""
    if not notes:
        return 0, "", err
    if event == "Stop":
        value = {"systemMessage": notes}
    else:
        value = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": notes}}
    return 0, json.dumps(value) + "\n", err


def keep_for_model(tool, raw, notes):
    """5.2.0 KI-359: the text of a Stop reminder also waits in notices.py for this conversation; "" takes the old one away.
    A failure only loses the reminder."""
    try:
        call = json.loads(raw.decode("utf-8", "replace"))
        session, path = str(call.get("session_id") or "-"), pathlib.Path(tool).with_name("notices.py")
        spec = importlib.util.spec_from_file_location("dw_cld_notices", path)
        box = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(box)
        state = box.home(call.get("cwd") or ".")
        if state is None:
            return
        there = (box.read_box(state).get(f"stop:{session}") or {}).get("text", "") if tool.endswith("stop_gate.py") else ""
        left = [line for line in notes.splitlines() if line.split(" ", 2)[-1].strip() not in there]
        box.post(state, f"stop:{pathlib.Path(tool).stem}:{session}",
                 "上一次停下時的提醒（使用者看得到，你當時收不到）：" + "\n".join(left) if left else "", session=session)
    except Exception:  # noqa: BLE001 - a reminder never changes the answer
        pass


def main(argv):
    if len(argv) < 3 or argv[0] != "--event" or argv[1] not in EVENTS:
        sys.stderr.write("usage: hook_json.py --event Stop|PreToolUse <base tool .py> [arguments ...]\n")
        return 1
    event, tool = argv[1], argv[2:]
    raw = sys.stdin.buffer.read()
    if not pathlib.Path(tool[0]).is_file():
        sys.stderr.write(f"HOOK_JSON: no tool file {tool[0]}; not blocked\n")
        return 1
    try:
        done = subprocess.run([sys.executable, "-I", "-X", "utf8", *tool], input=raw, capture_output=True)
    except OSError as error:
        sys.stderr.write(f"HOOK_JSON: cannot start {tool[0]}: {type(error).__name__}; not blocked\n")
        return 1
    code, out, err = answer(event, done.returncode, done.stdout.decode("utf-8", "replace"),
                            done.stderr.decode("utf-8", "replace"))
    if event == "Stop" and code == 0:
        try:
            said = json.loads(out).get("systemMessage") if out.strip() else ""
        except (ValueError, AttributeError):
            said = ""
        keep_for_model(tool[0], raw, said if isinstance(said, str) else "")
    sys.stdout.write(out)
    sys.stderr.write(err)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
