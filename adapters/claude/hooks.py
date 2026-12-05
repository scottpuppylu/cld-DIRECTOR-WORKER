#!/usr/bin/env python3
"""Claude Code adapter (4.0.1+cld.4): put the Claude hooks of one repo in place and check them, per worktree.

  python -I -X utf8 adapters/claude/hooks.py check --repo REPO --tools DIRECTOR/tools [--beginner] [--only-this]
  python -I -X utf8 adapters/claude/hooks.py apply --repo REPO --tools DIRECTOR/tools [--beginner] [--only-this]
                                                   [-- <setup_project_settings.py options>]

--tools is the project's installed base tools (install.py install --to DIRECTOR/tools). apply:
  1. copies this adapter (post_tool_hook.py, spec_gate_hook.py, approval_hook.py, guard_check.py, GATE_RULES.json,
     hooks.py, hook_json.py) to DIRECTOR/adapters/claude/ and checks each copy's SHA-256, so the hooks never point
     into a rules checkout that may move;
     cld.4: puts guard_check.py into DIRECTOR/tools (BOOTSTRAP step 11; the spec gate never lets Claude write
     there, so a trusted install step does it): written when missing or when the file there carries the
     `dw-cld-guard-check` mark (an older copy); a guard_check.py without the mark is the project's own and is KEPT;
     guard_check.json beside the adapter keeps REPO and the mode for it;
  2. with options after `--`: runs DIRECTOR/tools/setup_project_settings.py --repo REPO --apply <options> first
     (hook_guard, audit log, inject_scan, resume_inject... exactly as the base documents them, e.g. --runtime-guard);
     with --beginner it always runs it and adds --danger-guard when it is not given (cld review P1-1): the B7
     hook_guard.py --hook pre-tool entry blocks force push, reset --hard and recursive delete (D01-D06) after the
     brief passes too;
  3. in every worktree's .claude/settings.local.json (git-ignored, like setup_project_settings; the old file is copied
     to <git common dir>/director-settings-backup/ first):
     - G3: the PostToolUse / PostToolUseFailure hooks that run audit_log.py, inject_scan.py or poll_hint.py become ONE
       entry (matcher *) that runs post_tool_hook.py with the same log, tools and poll options; other hooks the user
       put in those entries stay;
     - R6: adds the spec gate PreToolUse entry (matcher *, onFailure block) that runs spec_gate_hook.py --brief
       DIRECTOR/BRIEF.md (--brief to change it): no product-code write, branch, worktree or worker dispatch before
       the brief passes spec_gate. It is added in general AND beginner mode, without asking;
     - cld.4: adds the UserPromptSubmit entry that runs approval_hook.py with the same --tools / --brief /
       --director: the user approves the brief by typing 「核准規格」 in the chat (no terminal, no `!`);
  4. runs check.
check, per worktree: the spec gate entry is the one this copy writes and answers as it must (a Read runs, a Write of
product code with no brief is blocked, a Write into DIRECTOR runs); the approval entry is there once and answers a
plain prompt with nothing and exit 0; no classic post hook is left beside the
dispatcher (an action log line twice is a FAIL) and the dispatcher writes one line per call into a temp log (the
real log gets no test line); hook_guard is in place (matcher *, onFailure block, a profile; doctor.py tests it further)
unless --beginner, where the base installs no classic hook_guard (docs/12); --beginner wants the --danger-guard entry
instead. Every cld PreToolUse entry of setup_project_settings.py that is there (danger_guard, usage_line, pause_hook)
must have matcher * and onFailure block (cld review P2-2); Stop entries get no onFailure (no effect there).
setup_project_settings.py in report mode then shows MISSING hooks.PostToolUse (it wants the classic entry): that is
expected after the collapse; this check is the one that counts for the Claude adapter.

check, once (P1-6), because a hook that answers right in a test may still never run inside Claude Code:
  - disableAllHooks true in the user, project, local or managed settings (or allowManagedHooksOnly in managed): FAIL;
  - the claude version (the running one, CLAUDE_CODE_EXECPATH / CLAUDE_PID, else the first on PATH, as doctor.py):
    < 2.1.295 FAIL (no onFailure); on Windows < 2.1.310 without Git Bash FAIL; < 2.1.314 WARN (Monitor skips hooks);
    unknown WARN;
  - every copy in DIRECTOR/adapters/claude against its source here, by SHA-256: changed or missing is a FAIL. Run from
    the deployed copy itself, there is nothing to compare with: WARN;
  - DIRECTOR/tools/guard_check.py: missing, or a marked copy that is not this one, is a FAIL (NO_GUARD_CHECK /
    STALE_GUARD_CHECK); the project's own (no mark) prints KEPT.
  WARN is never PASS: what cannot be told is not passed.

Per worktree: OK / SET / MISSING (...) / NOT_IGNORED / BAD_JSON / CONFLICT (two action logs) / DISABLED / HOOK_FAIL /
GONE; then OLD_CLAUDE / DISABLED / NO_COPY / STALE_COPY / WARN lines. Last line
`CLAUDE_HOOKS: PASS|WARN|FAIL worktrees=N problems=N warnings=N`; exit 0 PASS, 1 WARN or FAIL, 2 cannot run.
Standard library only.
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import re
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
FILES = ("post_tool_hook.py", "spec_gate_hook.py", "approval_hook.py", "guard_check.py", "GATE_RULES.json", "hooks.py",
         "hook_json.py")
POST_EVENTS = ("PostToolUse", "PostToolUseFailure")
CLASSIC = ("audit_log.py", "inject_scan.py", "poll_hint.py")
DISPATCHER, GATE, APPROVAL, GUARD_CHECK = "post_tool_hook.py", "spec_gate_hook.py", "approval_hook.py", "guard_check.py"
GUARD_MARK = b"# dw-cld-guard-check"
REL = pathlib.Path(".claude") / "settings.local.json"
PY = pathlib.Path(sys.executable).as_posix()


class CannotRun(Exception):
    """exit 2"""


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def deploy(tools, common):
    """Copy the adapter next to the installed tools (DIRECTOR/adapters/claude); (folder, lines)."""
    target = pathlib.Path(tools).resolve().parent / "adapters" / "claude"
    lines = []
    for name in FILES:
        src, dst = HERE / name, target / name
        if src.resolve() == dst.resolve():
            continue
        if dst.is_file() and sha(dst) == sha(src):
            continue
        common.write_bytes_atomic(dst, src.read_bytes())
        if sha(dst) != sha(src):
            raise CannotRun(f"copy of {name} to {target} does not match its source")
        lines.append(f"DEPLOY      {dst.as_posix()}")
    return target, lines


def place_guard_check(tools, adapter, common, repo, beginner):
    """cld.4: BOOTSTRAP step 11's DIRECTOR/tools/guard_check.py from this adapter; lines to print."""
    src, dst = HERE / GUARD_CHECK, pathlib.Path(tools) / GUARD_CHECK
    lines = []
    if dst.is_file() and GUARD_MARK not in dst.read_bytes()[:400]:
        lines.append(f"KEPT        {dst.as_posix()} (the project's own guard_check.py, no {GUARD_MARK.decode()} mark)")
    elif not dst.is_file() or sha(dst) != sha(src):
        common.write_bytes_atomic(dst, src.read_bytes())
        if sha(dst) != sha(src):
            raise CannotRun(f"{dst} does not match its source after writing")
        lines.append(f"GUARD_CHECK {dst.as_posix()} (BOOTSTRAP step 11, written by hooks.py apply)")
    conf = pathlib.Path(adapter) / "guard_check.json"
    want = {"repo": pathlib.Path(repo).as_posix(), "beginner": bool(beginner)}
    try:
        have = json.loads(conf.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        have = None
    if have != want:
        common.write_json_atomic(conf, want)
    return lines


def guard_check_state(tools):
    """(problems, notes) for DIRECTOR/tools/guard_check.py."""
    src, dst = HERE / GUARD_CHECK, pathlib.Path(tools) / GUARD_CHECK
    if not dst.is_file():
        return [f"NO_GUARD_CHECK {dst.as_posix()} (BOOTSTRAP step 11: hooks.py apply puts it there)"], []
    if GUARD_MARK not in dst.read_bytes()[:400]:
        return [], [f"KEPT        {dst.as_posix()} (the project's own guard_check.py)"]
    if sha(dst) != sha(src):
        return [f"STALE_GUARD_CHECK {dst.as_posix()} (not this adapter's copy: hooks.py apply writes it again)"], []
    return [], []


def approval_command(adapter, tools, brief, director):
    return (f'"{PY}" -I -X utf8 "{(adapter / APPROVAL).as_posix()}" --tools "{pathlib.Path(tools).as_posix()}" '
            f'--brief "{pathlib.Path(brief).as_posix()}" --director "{pathlib.Path(director).as_posix()}"')


def is_approval(hook):
    return isinstance(hook, dict) and APPROVAL in str(hook.get("command", ""))


def approval_entry(command):
    return {"hooks": [{"type": "command", "command": command}]}


def approval_works(command, wt):
    """A plain prompt gets no output and exit 0 (the hook never blocks a prompt): (ok, detail)."""
    code, out, _ = run_hook(command, {"hook_event_name": "UserPromptSubmit", "prompt": "dw hook test",
                                      "session_id": "dw-hook-test", "cwd": str(wt)}, wt)
    return code == 0 and not out.strip(), f"approval={code}"


def gate_command(adapter, tools, brief, director):
    return (f'"{PY}" -I -X utf8 "{(adapter / GATE).as_posix()}" --tools "{pathlib.Path(tools).as_posix()}" '
            f'--brief "{pathlib.Path(brief).as_posix()}" --director "{pathlib.Path(director).as_posix()}"')


def dispatcher_command(adapter, conf):
    cmd = f'"{PY}" -I -X utf8 "{(adapter / DISPATCHER).as_posix()}"'
    if conf.get("audit"):
        cmd += f' --audit "{conf["audit"]}" --log "{conf["log"]}"'
    if conf.get("inject"):
        cmd += f' --inject "{conf["inject"]}"'
    if conf.get("poll"):
        cmd += f' --poll "{conf["poll"]}"'
        for key in ("state-dir", "window", "times"):
            if conf.get(f"poll-{key}") is not None:
                cmd += f' --poll-{key} "{conf[f"poll-{key}"]}"'
    return cmd


def words(command):
    try:
        return shlex.split(command)
    except ValueError:
        return []


def option(argv, name):
    """Value of --name in argv (also --name=value), or None."""
    for i, w in enumerate(argv):
        if w == name and i + 1 < len(argv):
            return argv[i + 1]
        if w.startswith(name + "="):
            return w.split("=", 1)[1]
    return None


def script(argv, name):
    return next((w for w in argv if w.replace("\\", "/").endswith("/" + name) or w == name), None)


def read_post(command):
    """What one post hook command does, as dispatcher config (empty for a hook that is not ours)."""
    argv = words(command)
    conf = {}
    if script(argv, DISPATCHER):
        for key in ("audit", "log", "inject", "poll", "poll-state-dir", "poll-window", "poll-times"):
            value = option(argv, "--" + key)
            if value is not None:
                conf[key] = value
        return conf
    if script(argv, "audit_log.py") and "append" in argv:
        conf.update(audit=script(argv, "audit_log.py"), log=option(argv, "--log"))
    if script(argv, "inject_scan.py") and "hook" in argv:
        conf["inject"] = script(argv, "inject_scan.py")
    if script(argv, "poll_hint.py"):
        conf["poll"] = script(argv, "poll_hint.py")
        for key in ("state-dir", "window", "times"):
            value = option(argv, "--" + key)
            if value is not None:
                conf["poll-" + key] = value
    return conf


def ours(hook):
    return isinstance(hook, dict) and any(n in str(hook.get("command", "")) for n in CLASSIC + (DISPATCHER,))


def post_hooks(data, event):
    entries = (data.get("hooks") or {}).get(event) or []
    return [h for e in entries if isinstance(e, dict) for h in e.get("hooks") or [] if ours(h)]


def wanted_post(data, adapter):
    """(dispatcher command or None, problem or None) for the post hooks now in data."""
    conf = {}
    for event in POST_EVENTS:
        for hook in post_hooks(data, event):
            got = read_post(str(hook.get("command", "")))
            for key, value in got.items():
                if key in conf and conf[key] != value:
                    return None, f"two values for {key}: {conf[key]} and {value}"
                conf[key] = value
    if conf.get("audit") and not conf.get("log"):
        return None, "an audit_log.py hook without --log"
    return (dispatcher_command(adapter, conf) if conf else None), None


def put_entry(data, event, want, drop):
    """Put want where the first hook matching drop was (or at the end); drop those hooks, keep the others."""
    entries = data.setdefault("hooks", {}).setdefault(event, [])
    at, kept = None, []
    for e in entries:
        if isinstance(e, dict) and any(drop(h) for h in e.get("hooks") or []):
            at = len(kept) if at is None else at
            rest = [h for h in e.get("hooks") or [] if not drop(h)]
            if rest:
                kept.append(dict(e, hooks=rest))
        else:
            kept.append(e)
    if want is not None:
        kept.insert(len(kept) if at is None else at, want)
    data["hooks"][event] = kept


def is_gate(hook):
    return isinstance(hook, dict) and GATE in str(hook.get("command", ""))


def gate_entry(command):
    return {"matcher": "*", "hooks": [{"type": "command", "command": command, "onFailure": "block"}]}


def post_entry(command):
    return {"matcher": "*", "hooks": [{"type": "command", "command": command}]}


def fix(data, adapter, gate_cmd, approval_cmd):
    """Write the wanted hooks into data; returns a problem text or None."""
    post_cmd, problem = wanted_post(data, adapter)
    if problem:
        return problem
    if post_cmd:
        has_audit = " --audit " in post_cmd
        for event in POST_EVENTS:
            want = post_entry(post_cmd) if event == "PostToolUse" or has_audit else None
            put_entry(data, event, want, ours)
    put_entry(data, "PreToolUse", gate_entry(gate_cmd), is_gate)
    put_entry(data, "UserPromptSubmit", approval_entry(approval_cmd), is_approval)
    return None


def run_hook(command, call, cwd=None, swap=None):
    """(exit code, stdout, stderr) of a hook command on one input; swap replaces an option's value."""
    argv = words(command)
    for name, value in (swap or {}).items():
        if name in argv[:-1]:
            argv[argv.index(name) + 1] = value
    try:
        done = subprocess.run(argv, input=json.dumps(call), capture_output=True, text=True, encoding="utf-8",
                              timeout=60, cwd=cwd)
    except (OSError, subprocess.TimeoutExpired) as error:
        return type(error).__name__, "", ""
    return done.returncode, done.stdout, done.stderr


def gate_works(command, wt, director):
    """Test the spec gate entry: (ok, detail). A missing brief (temp path) must block product code only."""
    with tempfile.TemporaryDirectory() as tmp:
        swap = {"--brief": str(pathlib.Path(tmp) / "no-brief" / "BRIEF.md")}
        product = str(pathlib.Path(wt) / "dw-gate-test.py")
        calls = [("read", {"tool_name": "Read", "tool_input": {"file_path": product}, "cwd": str(wt)}, 0),
                 ("write-product", {"tool_name": "Write", "tool_input": {"file_path": product}, "cwd": str(wt)}, 2),
                 ("write-director", {"tool_name": "Write", "tool_input": {"file_path": str(pathlib.Path(director) /
                                     "RESUME_STATE.md")}, "cwd": str(wt)}, 0),
                 ("branch", {"tool_name": "Bash", "tool_input": {"command": "git switch -c dw-gate-test"}, "cwd": str(wt)}, 2)]
        got, ok = [], True
        for name, call, want in calls:
            code, out, _ = run_hook(command, call, wt, swap)
            got.append(f"{name}={code}")
            ok = ok and code == want and not out.strip()
    return ok, " ".join(got)


def post_works(command, wt):
    """Test the dispatcher on a temp log: one Bash result and one failure, two lines, exit 0: (ok, detail)."""
    if " --audit " not in command:
        code, _, _ = run_hook(command, {"hook_event_name": "PostToolUse", "tool_name": "Read",
                                        "tool_input": {"file_path": "x"}, "tool_response": "plain text"}, wt)
        return code == 0, f"post={code}"
    with tempfile.TemporaryDirectory() as tmp:
        log = pathlib.Path(tmp) / "post-test.jsonl"
        swap = {"--log": str(log)}
        if "--poll-state-dir" in command:
            swap["--poll-state-dir"] = str(pathlib.Path(tmp) / "poll")
        base = {"session_id": "dw-hook-test", "cwd": str(wt), "tool_name": "Bash", "tool_input": {"command": "git status"}}
        a, _, _ = run_hook(command, dict(base, hook_event_name="PostToolUse", tool_response={"stdout": "ok", "stderr": ""}), wt, swap)
        b, _, _ = run_hook(command, dict(base, hook_event_name="PostToolUseFailure", error="exit 1"), wt, swap)
        lines = len(log.read_text(encoding="utf-8").splitlines()) if log.is_file() else 0
    return a == 0 and b == 0 and lines == 2, f"post={a} failure={b} lines={lines}"


def copies(adapter):
    """(problems, warnings): every deployed copy against its source here (P1-6)."""
    if HERE.resolve() == pathlib.Path(adapter).resolve():
        return [], [f"WARN        copies: this is the deployed hooks.py, so the copies in {pathlib.Path(adapter).as_posix()} "
                    "cannot be compared with their source; run hooks.py check from the rules checkout"]
    out = []
    for name in FILES:
        src, dst = HERE / name, pathlib.Path(adapter) / name
        if not dst.is_file():
            out.append(f"NO_COPY     {dst.as_posix()} (hooks.py apply copies it)")
        elif sha(dst) != sha(src):
            out.append(f"STALE_COPY  {dst.as_posix()} (sha256 {sha(dst)[:12]} is not the source's {sha(src)[:12]}; "
                       "changed after apply, or the rules are newer: hooks.py apply copies it again)")
    return out, []


def claude_version(a, doctor):
    """((2, 1, 317) or None, how it was found)."""
    if a.claude_version is not None:
        found = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", a.claude_version)
        return (tuple(int(x) for x in found.groups()) if found else None), "--claude-version"
    effective, via = None, "none"
    if os.environ.get("CLAUDE_CODE_EXECPATH"):
        effective, via = os.environ["CLAUDE_CODE_EXECPATH"], "CLAUDE_CODE_EXECPATH"
    elif doctor.exe_of_pid(os.environ.get("CLAUDE_PID")):
        effective, via = doctor.exe_of_pid(os.environ.get("CLAUDE_PID")), "CLAUDE_PID"
    else:
        on_path = doctor.path_claudes()
        if on_path:
            effective, via = on_path[0], "PATH"
    return doctor.version_of(effective), via


def environment(a, doctor):
    """(problems, warnings) that hold for every worktree: Claude Code version, user / managed settings (P1-6)."""
    if doctor is None:
        return [], ["WARN        DIRECTOR/tools/doctor.py is not installed: the claude version and the user / managed "
                    "settings were not checked"]
    out, warn = [], []
    version, via = claude_version(a, doctor)
    show = doctor.show(version)
    print(f"VERSION     claude {show} via {via}")
    if version is None:
        warn.append("WARN        claude version unknown (`claude --version` gave nothing): onFailure block needs >= 2.1.295, "
                    "so whether a broken hook blocks cannot be told")
    elif version < doctor.ON_FAILURE:
        out.append(f"OLD_CLAUDE  claude {show} < 2.1.295 has no onFailure: a broken hook lets the call through")
    elif os.name == "nt" and version < doctor.GIT_BASH_FIX and not doctor.git_bash():
        out.append(f"OLD_CLAUDE  claude {show} < 2.1.310 and no Git Bash: some hook commands are skipped")
    if version is not None and version < doctor.MONITOR:
        warn.append(f"WARN        claude {show} < 2.1.314: Monitor commands do not pass through the spec gate")
    home = pathlib.Path(a.home) if a.home else pathlib.Path.home()
    managed = pathlib.Path(a.managed) if a.managed else pathlib.Path(
        doctor.program_files("ProgramFiles", "ClaudeCode", "managed-settings.json") if os.name == "nt"
        else "/etc/claude-code/managed-settings.json")
    for name, path in (("user", home / ".claude" / "settings.json"), ("managed", managed)):
        data = doctor.read_layer(path)
        if data.get("disableAllHooks") is True:
            out.append(f"DISABLED    {name} settings {path.as_posix()}: disableAllHooks is true, no hook runs")
        if name == "managed" and data.get("allowManagedHooksOnly") is True:
            out.append(f"DISABLED    managed settings {path.as_posix()}: allowManagedHooksOnly is true, these hooks do not run")
    return out, warn


def disabled_here(wt, data, doctor):
    """The worktree's own layers that turn every hook off."""
    layers = [("project", doctor.read_layer(wt / ".claude" / "settings.json") if doctor else {}), ("local", data)]
    return [name for name, d in layers if d.get("disableAllHooks") is True]


def problems(data, adapter, gate_cmd, beginner, setup, approval_cmd):
    """What is missing in data (a list of short texts)."""
    out = []
    gates = [h for e in (data.get("hooks") or {}).get("PreToolUse") or [] if isinstance(e, dict)
             for h in e.get("hooks") or [] if is_gate(h)]
    entry = next((e for e in (data.get("hooks") or {}).get("PreToolUse") or [] if isinstance(e, dict)
                  and any(is_gate(h) for h in e.get("hooks") or [])), None)
    if len(gates) != 1 or gates[0].get("command") != gate_cmd or gates[0].get("onFailure") != "block" \
            or (entry or {}).get("matcher") != "*":
        out.append("spec_gate")
    approvals = [h for e in (data.get("hooks") or {}).get("UserPromptSubmit") or [] if isinstance(e, dict)
                 for h in e.get("hooks") or [] if is_approval(h)]
    if len(approvals) != 1 or approvals[0].get("command") != approval_cmd:
        out.append("chat approval (UserPromptSubmit approval_hook.py)")
    post_cmd, problem = wanted_post(data, adapter)
    if problem:
        out.append(f"post hooks ({problem})")
    for event in POST_EVENTS:
        hooks = post_hooks(data, event)
        if post_cmd and (event == "PostToolUse" or " --audit " in post_cmd):
            entries = [e for e in (data.get("hooks") or {}).get(event) or [] if isinstance(e, dict)
                       and any(ours(h) for h in e.get("hooks") or [])]
            if len(hooks) != 1 or hooks[0].get("command") != post_cmd or entries[0].get("matcher") != "*":
                out.append(f"G3 {event} (one dispatcher entry, matcher *)")
    if not beginner:
        guards = setup.classic_guard_entries(data)
        command = setup.hook_command(guards[0]) if guards else None
        if not command or guards[0].get("matcher") != "*" or setup.guard_hook(guards[0]).get("onFailure") != "block" \
                or not setup.profile_arg(command):
            out.append("hook_guard (setup_project_settings.py --runtime-guard; beginner mode: --beginner)")
    for name, (event, mark) in getattr(setup, "CLD_HOOKS", {}).items():
        if event != "PreToolUse":
            continue
        entries = [e for e in (data.get("hooks") or {}).get(event) or [] if isinstance(e, dict)
                   and any(isinstance(h, dict) and mark in str(h.get("command", "")) for h in e.get("hooks") or [])]
        hooks = [h for e in entries for h in e.get("hooks") or []
                 if isinstance(h, dict) and mark in str(h.get("command", ""))]
        if beginner and name == "danger_guard" and not hooks:
            out.append("danger_guard (beginner: hooks.py apply --beginner adds --danger-guard)")
        elif hooks and (any(e.get("matcher") != "*" for e in entries)
                        or any(h.get("onFailure") != "block" for h in hooks)):
            out.append(f"{name} (matcher *, onFailure block; rerun hooks.py apply)")
    return out


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # before parse_args: --help prints during parsing
    argv = sys.argv[1:] if argv is None else list(argv)
    passthrough = argv[argv.index("--") + 1:] if "--" in argv else []
    argv = argv[:argv.index("--")] if "--" in argv else argv
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("check", "apply"))
    ap.add_argument("--repo", required=True, help="any folder inside the target git repo")
    ap.add_argument("--tools", required=True, help="the installed base tools, DIRECTOR/tools")
    ap.add_argument("--brief", help="the brief the spec gate reads (default: DIRECTOR/BRIEF.md beside --tools)")
    ap.add_argument("--beginner", action="store_true", help="beginner mode: no classic hook_guard wanted; the spec gate "
                    "and the --danger-guard entry (apply adds the flag) still are")
    ap.add_argument("--only-this", action="store_true", help="only the worktree given by --repo")
    ap.add_argument("--home", help=argparse.SUPPRESS)  # tests: another user folder
    ap.add_argument("--managed", help=argparse.SUPPRESS)  # tests: another managed-settings.json
    ap.add_argument("--claude-version", help=argparse.SUPPRESS)  # tests: this version instead of `claude --version`
    a = ap.parse_args(argv)
    if passthrough and a.action != "apply":
        ap.error("options after -- are for apply only")
    if a.beginner and a.action == "apply" and "--danger-guard" not in passthrough:
        passthrough = passthrough + ["--danger-guard"]  # cld review P1-1: the beginner gets the danger rules too
    try:
        return run(a, passthrough)
    except CannotRun as error:
        print(f"hooks: {error}")
        print("CLAUDE_HOOKS: FAIL (cannot run)")
        return 2


def run(a, passthrough):
    tools = pathlib.Path(a.tools).resolve()
    if not (tools / "spec_gate.py").is_file() or not (tools / "setup_project_settings.py").is_file():
        raise CannotRun(f"{tools} is not an installed DIRECTOR/tools (no spec_gate.py / setup_project_settings.py)")
    director = tools.parent
    brief = pathlib.Path(a.brief).resolve() if a.brief else director / "BRIEF.md"
    common, setup = load(tools / "_common.py", "dw_common"), load(tools / "setup_project_settings.py", "setup_project_settings")
    found = common.find_repo(a.repo)
    if found is None:
        raise CannotRun(f"{a.repo} is not inside a git checkout")
    adapter = director / "adapters" / "claude"
    if a.action == "apply":
        adapter, lines = deploy(tools, common)
        lines += place_guard_check(tools, adapter, common, found.root, a.beginner)
        for line in lines:
            print(line)
        if passthrough:
            done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(tools / "setup_project_settings.py"), "--repo",
                                   str(found.root), "--apply", *(["--only-this"] if a.only_this else []), *passthrough],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace")
            for line in done.stdout.splitlines():
                print(f"  setup: {line}")
            if done.returncode != 0:
                print(f"SETUP_FAIL  setup_project_settings.py exit {done.returncode}: {done.stderr.strip()[-300:]}")
                print("CLAUDE_HOOKS: FAIL worktrees=0 problems=1")
                return 1
    gate_cmd = gate_command(adapter, tools, brief, director)
    approval_cmd = approval_command(adapter, tools, brief, director)
    doctor = load(tools / "doctor.py", "dw_doctor") if (tools / "doctor.py").is_file() else None
    fails, warns = environment(a, doctor)
    stale, more = copies(adapter)
    fails, warns = fails + stale, warns + more
    missing_guard, kept = guard_check_state(tools)
    fails += missing_guard
    for line in kept:
        print(line)
    trees = [found.root] if a.only_this else list(setup.worktrees(found.root))
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    count = 0
    for wt in trees:
        if not wt.is_dir():
            print(f"GONE        {wt}")
            continue
        path = wt / REL
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
            if not isinstance(data, dict):
                raise ValueError("top level is not an object")
        except ValueError as error:
            print(f"BAD_JSON    {wt} ({error}) left untouched")
            count += 1
            continue
        if setup.git(["check-ignore", "-q", REL.as_posix()], wt).returncode != 0:
            print(f"NOT_IGNORED {wt} left untouched (bootstrap_repo.py --repo <this worktree> ignores it)")
            count += 1
            continue
        miss = problems(data, adapter, gate_cmd, a.beginner, setup, approval_cmd)
        label = "OK"
        if miss and a.action == "apply" and miss != [m for m in miss if m.startswith("hook_guard")]:
            if path.exists():
                backup = found.common_dir / "director-settings-backup"
                backup.mkdir(parents=True, exist_ok=True)
                tag = hashlib.sha1(str(wt.resolve()).encode("utf-8")).hexdigest()[:8]
                shutil.copy2(path, backup / f"{wt.name}-{tag}-{stamp}.claude-hooks.settings.local.json")
            problem = fix(data, adapter, gate_cmd, approval_cmd)
            if problem:
                print(f"CONFLICT    {wt} ({problem}) left untouched")
                count += 1
                continue
            path.parent.mkdir(exist_ok=True)
            common.write_json_atomic(path, data)
            data = json.loads(path.read_text(encoding="utf-8"))
            miss, label = problems(data, adapter, gate_cmd, a.beginner, setup, approval_cmd), "SET"
        if miss:
            print(f"MISSING     {wt} ({', '.join(miss)})")
            count += 1
            continue
        off = disabled_here(wt, data, doctor)
        if off:
            print(f"DISABLED    {wt} (disableAllHooks is true in the {', '.join(off)} settings: no hook runs)")
            count += 1
            continue
        tests = [gate_works(gate_cmd, wt, director), approval_works(approval_cmd, wt)]
        post_cmd = wanted_post(data, adapter)[0]
        if post_cmd:
            tests.append(post_works(post_cmd, wt))
        detail = "; ".join(d for _, d in tests)
        if all(ok for ok, _ in tests):
            print(f"{label:<11} {wt} ({detail})")
        else:
            print(f"HOOK_FAIL   {wt} ({detail})")
            count += 1
    for line in fails + warns:
        print(line)
    count += len(fails)
    word = "FAIL" if count else "WARN" if warns else "PASS"
    print(f"CLAUDE_HOOKS: {word} worktrees={len(trees)} problems={count} warnings={len(warns)}"
          + (" (beginner: spec gate and danger guard, no classic hook_guard)" if a.beginner else ""))
    return 0 if word == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
