#!/usr/bin/env python3
"""Claude Code adapter (4.0.0+cld.3; since 3.0.0-cld.1, G3): ONE PostToolUse / PostToolUseFailure hook that does the
work of the three
classic post hooks in one process with one read of the hook input.

  "PostToolUse":        [{"matcher": "*", "hooks": [{"type": "command", "command": "<PY> -I -X utf8 <D>/adapters/claude/post_tool_hook.py
                          --audit <D>/tools/audit_log.py --log <LOG> [--inject <D>/tools/inject_scan.py]
                          [--poll <D>/tools/poll_hint.py [--poll-state-dir DIR] [--poll-window S] [--poll-times N]]"}]}]
  "PostToolUseFailure": the same command.

What it runs, in this order, on the same input:
  audit   audit_log.py `append --log LOG` (in process): one line in the action log; a Bash output with secrets is
          masked (updatedToolOutput). Every event.
  inject  inject_scan.py `hook` (in process): a warning next to a tool result that holds planted instructions. Only
          PostToolUse and only the tools of its classic matcher (Read|WebFetch|WebSearch|Bash|PowerShell|Grep|mcp__.*).
  poll    poll_hint.py (in process, with its --state-dir / --window / --times): the "wait for the completion notice"
          hint. Only PostToolUse; poll_hint itself looks at Bash / PowerShell only.
Their answers are merged into one hookSpecificOutput (the masked output from audit, the additionalContext texts joined
by a blank line). Each part is optional, at least one is needed. Why one hook: every hook is a process start and a
separate answer that Claude Code has to merge; three post hooks per call cost three times that, and two of them could
disagree on the same output.

The exit code is the audit part's (0, or 1 when its line was not written and nothing was masked: a PostToolUse hook
cannot block, so 1 shows the failure without stopping work). A failing inject or poll part is ignored, as the classic
hooks never fail. The command keeps `audit_log.py` and `--log "<LOG>"` on it, so doctor.py still finds the action
log; `adapters/claude/hooks.py check` is what says the dispatcher is in place. A later setup_project_settings.py
--apply puts the classic entries back (it replaces every entry that runs audit_log.py); `hooks.py apply` collapses
them again. Nothing logs twice. Standard library only.
"""
import argparse
import contextlib
import importlib.util
import io
import json
import pathlib
import re
import sys

INJECT_MATCHER = re.compile(r"Read|WebFetch|WebSearch|Bash|PowerShell|Grep|mcp__.*")  # setup_project_settings.INJECT_MATCHER


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def stream(raw):
    """A text stdin over raw (with .buffer, as poll_hint reads sys.stdin.buffer)."""
    return io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8", errors="replace")


def captured(fn, raw):
    """(return value, stdout text) of fn() with stdin = raw and stdout captured (it may call reconfigure)."""
    out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", newline="\n")
    old_in = sys.stdin
    sys.stdin = stream(raw)
    try:
        with contextlib.redirect_stdout(out):
            code = fn()
    finally:
        sys.stdin = old_in
    out.flush()
    return code, out.buffer.getvalue().decode("utf-8", errors="replace")


def answers(text, plain=False):
    """The hookSpecificOutput objects printed by a part (one JSON object per line; anything else is ignored).
    plain (5.0.0 C4V A8): the part's plain lines become one additionalContext too. The base audit_log append prints
    its rule hints (rule_hints, H-*) as plain stdout when it has no JSON answer to send (5.0.0 C3W hook #1); Claude
    Code shows a PostToolUse hook's plain stdout to the user only, so without this the hints never reached Claude."""
    found, loose = [], []
    for line in text.splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            if line.strip():
                loose.append(line.rstrip())
            continue
        if isinstance(value, dict) and isinstance(value.get("hookSpecificOutput"), dict):
            found.append(value["hookSpecificOutput"])
        elif line.strip():
            loose.append(line.rstrip())
    if plain and loose:
        found.append({"additionalContext": "\n".join(loose)})
    return found


def own_hints(call, sibling):
    """5.0.0 C4V A8 (base C3W hook #1): without --audit no base audit_log runs, so this hook asks rule_hints (beside
    the installed inject_scan.py / poll_hint.py) itself for the PostToolUse reminders (H-178M, H-179, H-180D, H-183)
    of the project in the call's cwd. Reminders only; any failure gives none."""
    cwd = call.get("cwd")
    if not isinstance(cwd, str) or not cwd.strip() or not pathlib.Path(cwd).is_dir():
        return []
    try:
        lines = load(pathlib.Path(sibling).with_name("rule_hints.py"), "dw_cld_post_rule_hints").hook_lines(
            "PostToolUse", call, pathlib.Path(cwd))
    except Exception:  # noqa: BLE001 - a reminder never costs the hook its job
        return []
    return [{"additionalContext": "\n".join(lines)}] if lines else []


CLAUDE_RULES = re.compile(r"(^|/)\.claude/rules/(.+/)?[^/]+\.md$", re.I)
EDIT_TOOLS = ("Write", "Edit", "MultiEdit")


def claude_rule_edit(audit, call, log):
    """5.0.0 C4V KI-161 ④ (cld): Claude Code also loads every .claude/rules/**/*.md (VARIANT.json rule_files); the base
    audit_log logs a rule file edit by name (CLAUDE.md, AGENTS.md ...) and misses these. A write of one adds the same
    kind=rule_change line (file and a digest, never the text) after the call's own line; a file the base already
    logged is not logged twice. Never blocks; any failure gives no extra line."""
    try:
        given = call.get("tool_input")
        path = given.get("file_path") if isinstance(given, dict) else None
        if call.get("hook_event_name", "PostToolUse") != "PostToolUse" or call.get("tool_name") not in EDIT_TOOLS \
                or not isinstance(path, str) or not CLAUDE_RULES.search(path.replace("\\", "/")):
            return
        if audit.rule_edit_fields(call):
            return
        made = call.get("tool_name") == "Write" and isinstance(call.get("tool_response"), dict) and \
            call["tool_response"].get("type") == "create"
        audit.append_event(log, "rule_change", "-", f"{call['tool_name']} {pathlib.PurePath(path).name} "
                           f"input_sha256={audit.input_digest(given)[:16]}",
                           {"status": "added" if made else "changed", "file": path.replace("\\", "/"), "anchor": "-"},
                           call.get("session_id") if isinstance(call.get("session_id"), str) else None)
    except Exception as error:  # noqa: BLE001 - the call's own line is written; this one is extra
        print(f"post_tool_hook: rule_change line not written: {type(error).__name__}: {error}", file=sys.stderr)


def dispatch(a, raw):
    """(exit code, merged hookSpecificOutput or None)."""
    try:
        call = json.loads(raw.decode("utf-8", errors="replace"))
    except ValueError:
        call = None
    event = call.get("hook_event_name", "PostToolUse") if isinstance(call, dict) else "PostToolUse"
    tool = call.get("tool_name") if isinstance(call, dict) else None
    code, parts = 0, []
    if a.audit:
        try:  # the load too (review P2-6): an audit_log.py that cannot load must not take inject / poll with it
            audit = load(a.audit, "audit_log")
            code, text = captured(lambda: audit.cmd_append(argparse.Namespace(log=a.log)), raw)
        except Exception as error:  # noqa: BLE001 - shown like the classic hook's failure, never a crash
            print(f"post_tool_hook: audit part failed: {type(error).__name__}: {error}", file=sys.stderr)
            code, text = 1, ""
        parts += answers(text, plain=True)  # C4V A8: the base prints its hints as plain lines
        if code == 0 and isinstance(call, dict):
            claude_rule_edit(audit, call, a.log)  # C4V KI-161 (cld): .claude/rules/**/*.md
    if not a.audit and event == "PostToolUse" and isinstance(call, dict):
        parts += own_hints(call, a.inject or a.poll)  # C4V A8: no audit_log part, so no base hints through it
    if event == "PostToolUse" and isinstance(tool, str):
        if a.inject and INJECT_MATCHER.search(tool):  # 5.0.0 P2-11: unanchored, as Claude Code
            try:
                parts += answers(load(a.inject, "inject_scan").hook(raw.decode("utf-8", errors="replace")) or "")
            except Exception:  # noqa: BLE001 - a warning is help, never a reason for the hook to fail
                pass
        if a.poll:
            argv = [f"--state-dir={a.poll_state_dir}"] if a.poll_state_dir else []
            argv += [f"--window={a.poll_window}"] if a.poll_window is not None else []
            argv += [f"--times={a.poll_times}"] if a.poll_times is not None else []
            try:
                poll = load(a.poll, "poll_hint")
                parts += answers(captured(lambda: poll.main(argv), raw)[1])
            except Exception:  # noqa: BLE001 - the classic poll hook always exits 0
                pass
    if not parts:
        return code, None
    merged = {"hookEventName": event}
    for part in parts:
        if "updatedToolOutput" in part:
            merged["updatedToolOutput"] = part["updatedToolOutput"]
    notes = [p["additionalContext"] for p in parts if isinstance(p.get("additionalContext"), str) and p["additionalContext"]]
    if notes:
        merged["additionalContext"] = "\n\n".join(notes)
    return code, merged


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints during parsing
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--audit", metavar="audit_log.py", help="the installed audit_log.py (needs --log)")
    ap.add_argument("--log", help="action log, as audit_log.py append --log takes it ({worktree} / {container})")
    ap.add_argument("--inject", metavar="inject_scan.py", help="the installed inject_scan.py")
    ap.add_argument("--poll", metavar="poll_hint.py", help="the installed poll_hint.py")
    ap.add_argument("--poll-state-dir")
    ap.add_argument("--poll-window", type=int)
    ap.add_argument("--poll-times", type=int)
    a = ap.parse_args(argv)
    if bool(a.audit) != bool(a.log):
        ap.error("--audit and --log go together")
    if not (a.audit or a.inject or a.poll):
        ap.error("nothing to run: give --audit/--log, --inject or --poll")
    raw = sys.stdin.buffer.read() if sys.stdin is not None else b""
    code, merged = dispatch(a, raw)
    if merged:
        print(json.dumps({"hookSpecificOutput": merged}, ensure_ascii=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
