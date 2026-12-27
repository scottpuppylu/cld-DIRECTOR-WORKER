#!/usr/bin/env python3
"""Claude Code adapter (4.0.1+cld.4): put the Claude hooks of one repo in place and check them, per worktree.

  python -I -X utf8 adapters/claude/hooks.py check --repo REPO --tools DIRECTOR/tools [--beginner] [--only-this]
                                                   [--guard-row]
  python -I -X utf8 adapters/claude/hooks.py apply --repo REPO --tools DIRECTOR/tools [--beginner] [--only-this]
                                                   [-- <setup_project_settings.py options>]

--tools is the project's installed base tools (install.py install --to DIRECTOR/tools). apply:
  1. copies this adapter (post_tool_hook.py, spec_gate_hook.py, approval_hook.py, GATE_RULES.json, hooks.py,
     hook_json.py, sent_mail.py, pairing.py, VARIANT.json) to DIRECTOR/adapters/claude/ and checks each copy's SHA-256, so the hooks never point
     into a rules checkout that may move;
     5.0.0 C4V (A10 / CLD4): DIRECTOR/tools/guard_check.py is the base one (BOOTSTRAP step 11, install.py puts it
     there); apply writes the base copy only when it is missing or is the old cld copy (`dw-cld-guard-check` mark);
     5.0.0 C4S (KI-263): there is no cld guard_check layer any more. The base guard_check reads VARIANT.json
     settings_replaced (hooks.PostToolUse / PostToolUseFailure are done by post_tool_hook.py, the G3 collapse), and
     apply keeps one row of DIRECTOR/GUARDS.md, `cld hooks（hooks.py check）`, whose 怎麼檢查 cell is
     `run: ... hooks.py check --guard-row --repo REPO --tools DIRECTOR/tools [--beginner]`, so `guard_check.py all`
     runs this check (fixed does not run GUARDS.md rows). With --beginner, or --danger-guard after `--`, apply writes
     danger_guard: true into the director_work.json setup_project_settings.py reads (find_config), so its report mode
     sees the B7 entry as wanted; with no director_work.json it says so (NO_CONFIG: the entry stays, 5.1.0 KI-287,
     but nothing asks for it by name). An old DIRECTOR/adapters/claude/guard_check.py / guard_check.json is no longer
     used: apply names it (UNUSED) and leaves it;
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
       the brief passes spec_gate. It is added in general AND beginner mode, without asking. 5.1.0 KI-286: a user
       who said he does not want it (SPEC_GATE_SWITCH.json beside the hooks, kept by approval_hook.py switch) keeps
       that choice: the entry stays but nothing waits for the brief, and every run here says R6_OFF;
     - cld.4: adds the UserPromptSubmit entry that runs approval_hook.py with the same --tools / --brief / --director. 6.0.0
       (KI-372, KI-285): it reads no meaning; it hands over the base's reminders (KI-496) and keeps what the user typed only while Claude Code names a transcript that
       cannot be read, so the gate still has his own words to check. Else the gate looks them up in the transcript itself;
  4. 5.0.0 (cld review P2-9): writes git's post-checkout hook (<git common dir>/hooks/post-checkout, marked
     `dw-cld-worktree-hooks`). git runs it after `git worktree add` (worktree.py open, Claude Code's own worktrees,
     a plain git command), and it gives that one new worktree the hooks the main folder has NOW (5.1.0 KI-309: copied
     from its settings.local.json with the deny / ask rules and our statusLine, never its allow rules or env; before,
     it installed again with the options of the first apply, so a gate taken out came back and later hooks were
     missing). It writes nothing but that worktree's settings.local.json: no GUARDS.md row, no copies. It never fails
     the checkout. apply prints where it is; `apply --no-worktree-hook` switches it off (the file then says off, check
     takes that as wanted, later applies keep it) and `apply --worktree-hook` back on. A post-checkout hook of the
     project's own, or core.hooksPath set, is left alone (WARN: run apply after opening a worktree);
  5. runs check.
check, per worktree: the spec gate entry is the one this copy writes (5.0.0, cld review P2-7: run by another Python
that still exists counts as the same, setup_project_settings.same_command, KI-105) and answers as it must (a Read
runs, a Write of
product code with no brief is blocked, a Write into DIRECTOR runs); no approval entry of 5.1.0 or older is left; no classic post hook is left beside the
dispatcher (an action log line twice is a FAIL) and the dispatcher writes one line per call into a temp log (the
real log gets no test line); hook_guard is in place (matcher *, onFailure block, a profile; doctor.py tests it further)
unless --beginner, where the base installs no classic hook_guard (docs/12); --beginner wants the --danger-guard entry
instead. Every cld PreToolUse entry of setup_project_settings.py that is there (danger_guard, usage_line, pause_hook)
must have matcher * and onFailure block (cld review P2-2); Stop entries get no onFailure (no effect there).
setup_project_settings.py in report mode then shows MISSING hooks.PostToolUse (it wants the classic entry): that is
expected after the collapse; this check is the one that counts for the Claude adapter.
5.0.0 (KI-202, P2-8): a post hook command that names audit_log.py, inject_scan.py, poll_hint.py or the dispatcher
but cannot be read (shlex, POSIX and then Windows rules) or is not a form this file knows is CONFLICT: apply leaves
that settings file as it is instead of replacing the hook (it was lost before).

check, once (P1-6), because a hook that answers right in a test may still never run inside Claude Code:
  - disableAllHooks true in the user, project, local or managed settings (or allowManagedHooksOnly in managed): FAIL;
  - the claude version (the running one, CLAUDE_CODE_EXECPATH / CLAUDE_PID, else the first on PATH, as doctor.py):
    < 2.1.295 FAIL (no onFailure); on Windows < 2.1.310 without Git Bash FAIL; < 2.1.314 WARN (Monitor skips hooks);
    unknown WARN;
  - every copy in DIRECTOR/adapters/claude against its source here, by SHA-256: changed or missing is a FAIL. Run from
    the deployed copy itself, there is nothing to compare with: WARN;
  - DIRECTOR/tools/guard_check.py: missing, or the old cld copy (marked), is a FAIL (NO_GUARD_CHECK /
    STALE_GUARD_CHECK); any other (the base one, the project's own) counts;
  - --guard-row (the GUARDS.md row of apply runs check from the deployed copy): the copies cannot be compared there,
    so that line is a NOTE, not a WARN (5.0.0 C4S); every other check is the same;
  - the post-checkout hook of step 4: missing or pointing at other tools is a FAIL (NO_WT_HOOK / STALE_WT_HOOK); the
    project's own hook or core.hooksPath is a WARN.
Time limits (6.0.0, KI-432): every hook of this pack has "timeout" (setup_project_settings.SECONDS: 90 seconds for the
guards, 60 for the others; Claude Code's own default is 600, and a stuck guard held every call that long). check reads one
without it as MISSING, apply adds it; the project's own hooks stay as they are. The PreCompact entry that comes with
--resume-inject (KI-476) is an entry like any other: apply, check and a new worktree take it along.
Quoting (5.0.0, KI-205): a word of a hook command that holds $, ` or a backslash is written in single quotes
('\\'' for an apostrophe), every other word in double quotes as before (setup_project_settings.shell_command): the
hook shell (sh; Git Bash on Windows) expands $ and ` inside double quotes, so a project under a folder named `a$b` ran
its hooks with the wrong path. check compares without the quoting (plain_command), so the old form is no MISSING
(its OK line says "old quoting"); apply rewrites it in the new form.

check --live (5.0.0, KI-204, P1-6 / `--live`): the tests above run each hook's words directly (shlex) and give the
spec gate a missing brief. --live also runs every INSTALLED PreToolUse / UserPromptSubmit command of each worktree
the way Claude Code does: as one string through the shell Claude Code uses for hooks (sh on POSIX, Git Bash on
Windows), from the worktree, with CLAUDE_PROJECT_DIR set and Claude Code's own JSON on stdin; nothing is swapped. It
sends a Write to .claude/settings.local.json (blocked even after the brief passes), a Read (runs) and a plain prompt
(no hook may fail on it or block it); with the danger guard there, `git reset --hard HEAD~1` (blocked). A
command that works by words but not through the shell (quoting, a %VAR%, a backslash path bash eats) is LIVE_FAIL.
No shell to run it with is a WARN. It is not a Claude Code session (no login, no model call, no `claude -p`): that
a running Claude Code calls these hooks is shown by the version / disableAllHooks checks above and by a real session.
  WARN is never PASS: what cannot be told is not passed.

Per worktree: OK / SET / MISSING (...) / NOT_IGNORED / BAD_JSON / CONFLICT (two action logs) / DISABLED / HOOK_FAIL /
GONE; then OLD_CLAUDE / DISABLED / NO_COPY / STALE_COPY / NO_WT_HOOK / STALE_WT_HOOK / WARN lines. Last line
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
FILES = ("post_tool_hook.py", "spec_gate_hook.py", "approval_hook.py", "GATE_RULES.json", "hooks.py",
         "hook_json.py", "sent_mail.py", "pairing.py", "VARIANT.json")  # 5.0.0 C4V: VARIANT.json beside the installed tools (doctor hooks, approval_how)
# 5.0.0 C4S (KI-263): the C4V cld guard_check.py layer is gone (base settings_replaced + the GUARDS.md row below)
GUARDS_ROW = "cld hooks（hooks.py check）"
POST_EVENTS = ("PostToolUse", "PostToolUseFailure")
CLASSIC = ("audit_log.py", "inject_scan.py", "poll_hint.py")
DISPATCHER, GATE, APPROVAL, GUARD_CHECK = "post_tool_hook.py", "spec_gate_hook.py", "approval_hook.py", "guard_check.py"
GUARD_MARK = b"# dw-cld-guard-check"
REL = pathlib.Path(".claude") / "settings.local.json"
PY = pathlib.Path(sys.executable).as_posix()
WT_MARK, WT_ARGS = "# dw-cld-worktree-hooks", "# dw-cld-args: "
WT_OFF = "switched off by apply --no-worktree-hook"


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
    """Copy the adapter next to the installed tools (DIRECTOR/adapters/claude); (folder, lines). 6.0.0 KI-422: the files of the
    version before are kept for its tools (pairing.py)."""
    tools = pathlib.Path(tools).resolve()
    target = tools.parent / "adapters" / "claude"
    lines, pairing = [], load(HERE / "pairing.py", "dw_cld_pairing")
    release = HERE.parent.parent / "VERSION"
    version = release.read_text(encoding="utf-8-sig").strip() if release.is_file() and HERE.resolve() != target.resolve() else ""
    if version:
        was = pairing.version_in(target / pairing.DEPLOYED)
        if not was and target.is_dir() and (tools / "install.py").is_file():  # put there by a version that wrote no DEPLOYED.json
            backups = load(tools / "install.py", "dw_cld_install").backups_of(tools)
            was = next((v for v, _ in backups if v != version), "")
        kept = pairing.keep(target, was if was != version else "", common)
        lines += [kept] if kept else []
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
    if version and pairing.version_in(target / pairing.DEPLOYED) != version:
        common.write_json_atomic(target / pairing.DEPLOYED, {"schema": pairing.SCHEMA, "version": version})
    return target, lines


def base_guard_check():
    """The base guard_check.py beside this adapter's rules checkout (<rules>/tools), or None (a deployed copy has none)."""
    path = HERE.parent.parent / "tools" / GUARD_CHECK
    return path if path.is_file() and GUARD_MARK not in path.read_bytes()[:400] else None


def place_guard_check(tools, adapter, common):
    """BOOTSTRAP step 11 (5.0.0 C4V A10 / CLD4): DIRECTOR/tools/guard_check.py is the base one (install.py puts it
    there, KI-162). apply writes the base copy only where install.py could not have: when the file is missing, or when
    it is the old cld copy (the `dw-cld-guard-check` mark, 4.0.1+cld.4 .. 5.0.0 before C4V). A guard_check.py without
    the mark is left alone (the base one, or the project's own). 5.0.0 C4S (KI-263): no cld layer beside it; an old
    adapters/claude/guard_check.py / guard_check.json is named, not used and not deleted. Lines to print."""
    dst, src = pathlib.Path(tools) / GUARD_CHECK, base_guard_check()
    lines = []
    old = dst.is_file() and GUARD_MARK in dst.read_bytes()[:400]
    if src is not None and src.resolve() != dst.resolve() and (old or not dst.is_file()):
        common.write_bytes_atomic(dst, src.read_bytes())
        if sha(dst) != sha(src):
            raise CannotRun(f"{dst} does not match its source after writing")
        lines.append(f"GUARD_CHECK {dst.as_posix()} (the base guard_check.py{', in place of the old cld copy' if old else ''})")
    elif dst.is_file() and not old and src is not None and sha(dst) != sha(src):
        lines.append(f"KEPT        {dst.as_posix()} (not the base guard_check.py of this rules checkout; left alone)")
    for name in (GUARD_CHECK, "guard_check.json"):
        if (pathlib.Path(adapter) / name).is_file():
            lines.append(f"UNUSED      {(pathlib.Path(adapter) / name).as_posix()} (the cld guard_check layer of 5.0.0 C4V; "
                         "since C4S the base guard_check is the only one: nothing runs it, you may delete it)")
    return lines


def guard_row_text(director, tools, repo, beginner, only_this=False):
    """The GUARDS.md row of the cld hooks check (5.0.0 C4S, KI-263), with the options this install was made with (6.0.0:
    --only-this too; without it the row checked worktrees nobody installed anything in). No | inside a cell."""
    adapter = pathlib.Path(director) / "adapters" / "claude"
    words = (f'"{PY}" -I -X utf8 "{(adapter / "hooks.py").as_posix()}" check --guard-row --repo '
             f'"{pathlib.Path(repo).as_posix()}" --tools "{pathlib.Path(tools).as_posix()}"{" --beginner" if beginner else ""}{" --only-this" if only_this else ""}')
    rebuild = (f'python -I -X utf8 "<rules>/adapters/claude/hooks.py" apply --repo "{pathlib.Path(repo).as_posix()}" '
               f'--tools "{pathlib.Path(tools).as_posix()}"{" --beginner" if beginner else ""}{" --only-this" if only_this else ""} [-- <setup options>]')
    return (f"| {GUARDS_ROW} | Claude Code adapter（hooks.py apply 寫這一列） | spec gate、對話核准、post 合併或 danger guard "
            f"在某個 worktree 沒生效：寫產品碼、危險指令不再被擋，動作紀錄少一行或多一行 | `run: {words}` | `{rebuild}` |")


def other_tree(line, repo):
    """True when a GUARDS_ROW row checks another folder than repo, one that is still there."""
    found = option(words(line.partition("`run: ")[2].partition("`")[0]) or [], "--repo")
    try:
        return bool(found) and pathlib.Path(found).is_dir() and not os.path.samefile(found, repo)
    except OSError:
        return False


def place_guard_row(director, tools, repo, beginner, common, only_this=False):
    """Keep exactly one GUARDS_ROW row in DIRECTOR/GUARDS.md (base guard_check `all` runs its `run:`). Lines to print.
    6.0.0: an apply --only-this of one worktree leaves the row of another folder alone; it had moved the check of the main
    folder to that worktree, and the row went wrong with the worktree (KI-309)."""
    path = pathlib.Path(director) / "GUARDS.md"
    row = guard_row_text(director, tools, repo, beginner, only_this)
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raw = "# GUARDS（docs/06、docs/06b）\n| 機制 | 擁有者 | 中斷會怎樣 | 怎麼檢查 | 重建指令 |\n|---|---|---|---|---|\n"
    newline = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.replace("\r\n", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    mine = [i for i, line in enumerate(lines) if line.lstrip().startswith(f"| {GUARDS_ROW} |")]
    if [lines[i] for i in mine] == [row] or only_this and len(mine) == 1 and other_tree(lines[mine[0]], repo):
        return []
    for i in reversed(mine[1:]):
        del lines[i]
    if mine:
        lines[mine[0]] = row
    else:
        lines.append(row)
    common.write_text_atomic(path, "\n".join(lines) + "\n", newline=newline)
    return [f"GUARDS_ROW  {path.as_posix()} ({GUARDS_ROW}: guard_check.py all runs hooks.py check --guard-row)"]


def want_danger_config(setup, common, repo, passthrough):
    """--beginner / --danger-guard: danger_guard true in the director_work.json setup reads, so its report mode sees
    the B7 entry as wanted (5.0.0 C4S, KI-263). Lines to print."""
    explicit = passthrough[passthrough.index("--config") + 1] if "--config" in passthrough[:-1] else None
    path = setup.find_config(pathlib.Path(repo), explicit)
    if path is None or not pathlib.Path(path).is_file():
        return ["NO_CONFIG   no director_work.json: the danger_guard entry is installed and stays (later runs show it on "
                "a KEPT line); a director_work.json with danger_guard: true makes later runs check it too"]
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))
    except ValueError as error:
        return [f"NO_CONFIG   {pathlib.Path(path).as_posix()} is not JSON ({error}); left alone"]
    if not isinstance(data, dict) or data.get("danger_guard") is True:
        return []
    data["danger_guard"] = True
    common.write_json_atomic(path, data)
    return [f"CONFIG      {pathlib.Path(path).as_posix()} danger_guard: true (the --danger-guard entry is wanted)"]


def guard_check_state(tools):
    """(problems, notes) for DIRECTOR/tools/guard_check.py (the base one, 5.0.0 C4V)."""
    dst = pathlib.Path(tools) / GUARD_CHECK
    if not dst.is_file():
        return [f"NO_GUARD_CHECK {dst.as_posix()} (BOOTSTRAP step 11: install.py install puts the base one there; "
                "hooks.py apply does too)"], []
    if GUARD_MARK in dst.read_bytes()[:400]:
        return [f"STALE_GUARD_CHECK {dst.as_posix()} (the old cld copy: hooks.py apply puts the base guard_check.py "
                "there)"], []
    return [], []


RUNS_SCRIPTS = re.compile(r"(?:python[\w.]*|pypy[\w.]*|pyw?|uv|uvx|env|sh|bash|zsh|dash|cmd|powershell|pwsh|&)(?:\.exe)?")


def is_approval(hook):
    """The UserPromptSubmit entry (since 4.0.1+cld.4)."""
    return runs(hook, APPROVAL)


def runs(hook, name):
    """6.0.0 KI-417: the hook command runs the script name: it is the first .py file of a command that starts Python or a
    shell (hook_json.py only passes on what the next one says). A hook of the project's own that has the name in an option
    or a search word is not ours, so apply does not take it out. A command whose words cannot be read counts by the name."""
    command = str(hook.get("command", "")) if isinstance(hook, dict) else ""
    argv = words(command)
    if name not in command or argv is None:
        return name in command
    first = argv[0].replace("\\", "/").rsplit("/", 1)[-1].lower() if argv else ""
    if first != name and not RUNS_SCRIPTS.fullmatch(first):
        return False
    files = [f for f in re.findall(r"[\w.-]+\.py(?![\w.])", command) if f != "hook_json.py"]
    return files[:1] == [name]


def gate_command(adapter, tools, brief, director):
    return (f'"{PY}" -I -X utf8 "{(adapter / GATE).as_posix()}" --tools "{pathlib.Path(tools).as_posix()}" '
            f'--brief "{pathlib.Path(brief).as_posix()}" --director "{pathlib.Path(director).as_posix()}"')


def approval_command(gate_cmd):
    return gate_cmd.replace(f"/{GATE}\"", f"/{APPROVAL}\"")  # the same options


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
    """The words of a hook command, or None when they cannot be read. 5.0.0 (cld review P2-8): POSIX rules first, then
    Windows rules (a backslash path, an apostrophe inside double quotes), each word's outer quotes taken off; before,
    a command shlex could not read gave [] and its hook counted as empty and was replaced."""
    try:
        return shlex.split(command)
    except ValueError:
        pass
    try:
        return [w[1:-1] if len(w) > 1 and w[0] == w[-1] and w[0] in "\"'" else w
                for w in shlex.split(command, posix=False)]
    except ValueError:
        return None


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
    """What one post hook command does, as dispatcher config (empty for a hook that is not ours; None when its words
    cannot be read, P2-8)."""
    argv = words(command)
    if argv is None:
        return None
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


PATH_KEYS = ("audit", "log", "inject", "poll", "poll-state-dir")


def same_value(key, one, other):
    """6.0.0: one file written in two ways (a Windows short name such as RUNNER~1, a junction, other letter case) is one
    value. Compared as text, an old entry beside the new one was "two values": nothing was put together, so the project
    kept both and every action was logged twice."""
    if one == other or key not in PATH_KEYS or not (one and other):
        return one == other
    real = [os.path.normcase(os.path.realpath(w)) for w in (one, other)]
    return real[0] == real[1]


def wanted_post(data, adapter):
    """(dispatcher command or None, problem or None) for the post hooks now in data."""
    conf = {}
    for event in POST_EVENTS:
        for hook in post_hooks(data, event):
            command = str(hook.get("command", ""))
            got = read_post(command)
            if got is None:  # 5.0.0 P2-8: kept as it is rather than replaced by a dispatcher that lost what it did
                return None, f"cannot read the hook command {command[:120]!r} (shlex); fix its quoting or move it by hand"
            if not got and not script(words(command) or [], DISPATCHER):
                return None, f"a hook that names a cld script in a form hooks.py does not know: {command[:120]!r}"
            for key, value in got.items():
                if key in conf and not same_value(key, conf[key], value):
                    return None, f"two values for {key}: {conf[key]} and {value}"
                conf.setdefault(key, value)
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
    return runs(hook, GATE)


def gate_entry(command):
    return {"matcher": "*", "hooks": [{"type": "command", "command": command, "onFailure": "block"}]}


def post_entry(command):
    return {"matcher": "*", "hooks": [{"type": "command", "command": command}]}


def fix(data, adapter, gate_cmd):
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
    put_entry(data, "UserPromptSubmit", {"hooks": [{"type": "command", "command": approval_command(gate_cmd)}]}, is_approval)
    return None


def run_hook(command, call, cwd=None, swap=None):
    """(exit code, stdout, stderr) of a hook command on one input; swap replaces an option's value."""
    argv = words(command)
    if not argv:
        return "UNREADABLE", "", ""
    for name, value in (swap or {}).items():
        if name in argv[:-1]:
            argv[argv.index(name) + 1] = value
    try:
        done = subprocess.run(argv, input=json.dumps(call), capture_output=True, text=True, encoding="utf-8",
                              timeout=60, cwd=cwd, env=dict(os.environ, DW_HOOK_SAMPLE="1"))
    except (OSError, subprocess.TimeoutExpired) as error:
        return type(error).__name__, "", ""
    return done.returncode, done.stdout, done.stderr


def gate_off(adapter):
    """The user's recorded decision that has the spec gate off for the whole project (KI-286), or None. One for a single
    conversation (only_session, 6.0.0 KI-354) is not it: the hook tests here name no conversation."""
    approval = load(HERE / APPROVAL, "dw_cld_approval")
    mine = approval.in_force(approval.read_record(pathlib.Path(adapter) / approval.SWITCH))
    return mine if mine and mine.get("want") == "off" and mine.get("verified") is True else None


def gate_works(command, wt, director, off=False):
    """Test the spec gate entry: (ok, detail). A missing brief (temp path) must block product code only; off: the user
    switched the gate off, so nothing waits (KI-286)."""
    with tempfile.TemporaryDirectory() as tmp:
        swap = {"--brief": str(pathlib.Path(tmp) / "no-brief" / "BRIEF.md")}
        product = str(pathlib.Path(wt) / "dw-gate-test.py")
        calls = [("read", {"tool_name": "Read", "tool_input": {"file_path": product}, "cwd": str(wt)}, 0),
                 ("write-product", {"tool_name": "Write", "tool_input": {"file_path": product}, "cwd": str(wt)},
                  0 if off else 2),
                 ("write-director", {"tool_name": "Write", "tool_input": {"file_path": str(pathlib.Path(director) /
                                     "RESUME_STATE.md")}, "cwd": str(wt)}, 0),
                 ("branch", {"tool_name": "Bash", "tool_input": {"command": "git switch -c dw-gate-test"}, "cwd": str(wt)},
                  0 if off else 2)]
        got, ok = [], True
        for name, call, want in calls:
            code, out, _ = run_hook(command, call, wt, swap)
            got.append(f"{name}={code}")
            ok = ok and code == want and (off or not out.strip())  # a call let through may carry reminders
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
        a, out, _ = run_hook(command, dict(base, hook_event_name="PostToolUse", tool_response={"stdout": "ok", "stderr": ""}), wt, swap)
        b, _, _ = run_hook(command, dict(base, hook_event_name="PostToolUseFailure", error="exit 1"), wt, swap)
        lines = len(log.read_text(encoding="utf-8").splitlines()) if log.is_file() else 0
    dead = " NOT_CHECKED (a part of it is broken)" if "NOT_CHECKED" in out else ""  # 6.0.0 KI-405
    return a == 0 and b == 0 and lines == 2 and not dead, f"post={a} failure={b} lines={lines}{dead}"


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


def worktree_hook_text(args):
    """The post-checkout hook body (sh, LF) that runs hooks.py apply for a worktree git has just added."""
    q = shlex.quote
    line = [PY, "-I", "-X", "utf8", args["hooks"], "apply", "--new-worktree", "--repo", ".", "--tools", args["tools"]]
    line += (["--brief", args["brief"]] if args.get("brief") else []) + (["--beginner"] if args.get("beginner") else [])
    line += ["--", *args["passthrough"]] if args.get("passthrough") else []
    return "\n".join([
        "#!/bin/sh",
        f"{WT_MARK}: written by adapters/claude/hooks.py apply (5.0.0, KI-203, cld review P2-9).",
        "# git runs it after `git worktree add` (the old HEAD is all zeros): the new worktree gets the Claude Code hooks",
        "# the main folder has now. It never fails the checkout. To stop it: hooks.py apply --no-worktree-hook",
        WT_ARGS + json.dumps(args, ensure_ascii=False, sort_keys=True),
        'case "$1" in *[!0]*) exit 0 ;; esac',
        '[ "$3" = 1 ] || exit 0',
        "unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX",
        "out=$(" + " ".join(q(str(w)) for w in line) + " 2>&1)",
        'printf \'DW cld hooks for the new worktree %s: %s\\n\' "$(pwd)" "$(printf \'%s\\n\' "$out" | tail -n 1)" >&2',
        "exit 0", ""])


def new_worktree(found, setup, common, adapter, director):
    """--new-worktree (run by the post-checkout hook): the new worktree gets the hooks the main folder has now
    (KI-309). Returns the exit code; writes only this worktree's settings.local.json."""
    def local(wt):
        try:
            data = json.loads((wt / REL).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    def done(word, text):
        print(f"CLAUDE_HOOKS: {word} new worktree: {text}")
        return 0 if word == "PASS" else 1

    root = pathlib.Path(found.root)
    others = [pathlib.Path(w) for w in setup.worktrees(root) if w.is_dir() and w.resolve() != root.resolve()]
    have = [(w, d) for w, d in ((w, local(w)) for w in others) if d is not None]  # git lists the main folder first
    if not have:
        return done("PASS", "no other worktree has settings.local.json, so nothing to copy")
    src, theirs = have[0]
    hooks = {event: list(entries) for event, entries in (theirs.get("hooks") or {}).items() if isinstance(entries, list)}
    role, pause = getattr(setup, "ROLE_ENV", None), getattr(setup, "CLD_HOOKS", {}).get("pause_hook")
    if pause and role in (theirs.get("env") or {}):
        # the Director's folder has no pause hook (it stops workers only): a worker's worktree has it
        more = next((e for e in (setup.script_entries(d, *pause) for _, d in have[1:]) if e), [])
        hooks.setdefault(pause[0], []).extend(more)
    if setup.git(["check-ignore", "-q", REL.as_posix()], root).returncode != 0:
        return done("FAIL", f"{root} does not ignore {REL.as_posix()}, left untouched (bootstrap_repo.py --repo "
                    "<this worktree> ignores it)")
    path = root / REL
    mine = local(root) if path.exists() else {}
    if mine is None:
        return done("FAIL", f"{path} is not readable JSON, left untouched")
    count = 0
    for event, entries in hooks.items():
        there = (mine.get("hooks") or {}).get(event) or []
        new = [e for e in entries if e not in there]
        if new:
            mine.setdefault("hooks", {})[event] = there + new
        count += len(entries)
    for kind in ("deny", "ask"):  # the allow list is what the user granted elsewhere: not widened here
        rules = [r for r in (theirs.get("permissions") or {}).get(kind) or []
                 if r not in ((mine.get("permissions") or {}).get(kind) or [])]
        if rules:
            mine.setdefault("permissions", {}).setdefault(kind, []).extend(rules)
    line = theirs.get("statusLine")
    if "statusLine" not in mine and isinstance(line, dict) and getattr(setup, "STATUS_MARK", "\x00") in str(
            line.get("command")):
        mine["statusLine"] = line
    if mine and mine != (local(root) if path.exists() else {}):
        path.parent.mkdir(exist_ok=True)
        common.write_json_atomic(path, mine)
    plain = setup.plain_settings(mine)
    gate, off = installed(plain, "PreToolUse", is_gate, None), gate_off(adapter)
    if gate:
        ok, detail = gate_works(gate, root, director, off is not None)
        if not ok:
            return done("FAIL", f"the spec gate copied from {src} answers wrong here ({detail})")
    return done("PASS", f"{count} hook entries as in {src}" + ("" if gate else " (no spec gate there, so none here)")
                + (", spec gate switched off by the user" if gate and off else ""))


def worktree_hook(found, setup, common, adapter, tools, a, passthrough, write):
    """(problems, warnings, lines) for the post-checkout hook of P2-9; write puts it in place (apply)."""
    said = setup.git(["config", "--get", "core.hooksPath"], found.root)
    if said.returncode == 0 and said.stdout.strip():
        return [], [f"WARN        worktree hook: core.hooksPath is set ({said.stdout.strip()}), so git runs no hook of "
                    "hooks.py: after opening a worktree run hooks.py apply again (cld review P2-9)"], []
    path = pathlib.Path(found.common_dir) / "hooks" / "post-checkout"
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None
    if text is not None and WT_MARK not in text:
        return [], [f"WARN        worktree hook: {path.as_posix()} is the project's own post-checkout (kept): after "
                    "opening a worktree run hooks.py apply again (cld review P2-9)"], []
    asked = getattr(a, "worktree_hook", None) if write else None
    if asked is False or asked is None and text is not None and WT_OFF in text:  # KI-309: the project's own choice
        body = f"#!/bin/sh\n{WT_MARK}: {WT_OFF} (hooks.py apply --worktree-hook switches it on again)\nexit 0\n"
        if write and text != body:
            path.parent.mkdir(parents=True, exist_ok=True)
            common.write_bytes_atomic(path, body.encode("utf-8"))
            os.chmod(path, 0o755)
        return [], [], [f"WT_HOOK_OFF {path.as_posix()}: a new worktree gets no hooks by itself (apply --worktree-hook "
                        "switches this on again)"]
    old = next((json.loads(l[len(WT_ARGS):]) for l in (text or "").splitlines() if l.startswith(WT_ARGS)), None)
    want = {"hooks": (pathlib.Path(adapter) / "hooks.py").as_posix(), "tools": pathlib.Path(tools).as_posix(),
            "brief": pathlib.Path(a.brief).resolve().as_posix() if a.brief else None, "beginner": bool(a.beginner),
            "passthrough": list(passthrough)}
    if not write:
        if text is None:
            return [f"NO_WT_HOOK  {path.as_posix()} (a worktree opened later gets no Claude hooks: hooks.py apply writes "
                    "it, cld review P2-9)"], [], []
        if not old or old.get("tools") != want["tools"] or not pathlib.Path(old.get("hooks") or "").is_file():
            return [f"STALE_WT_HOOK {path.as_posix()} (points at other tools or a hooks.py that is gone: hooks.py apply "
                    "writes it again)"], [], []
        return [], [], []
    if old and old.get("tools") == want["tools"] and not passthrough and not a.beginner:
        want["passthrough"], want["beginner"] = old.get("passthrough") or [], bool(old.get("beginner"))
        want["brief"] = want["brief"] or old.get("brief")  # apply again without options keeps the first install's
    body = worktree_hook_text(want)
    if text == body:
        return [], [], []
    path.parent.mkdir(parents=True, exist_ok=True)
    common.write_bytes_atomic(path, body.encode("utf-8"))
    os.chmod(path, 0o755)
    return [], [], [f"WT_HOOK     {path.as_posix()} (a git hook: each worktree opened later "
                    "gets the hooks the main folder has then; apply --no-worktree-hook takes it out)"]


def hook_shell(doctor):
    """(argv prefix, name) of the shell Claude Code runs hook commands with, or (None, why)."""
    if os.name != "nt":
        return (["/bin/sh", "-c"], "sh") if pathlib.Path("/bin/sh").exists() else (None, "no /bin/sh")
    bash = doctor.git_bash() if doctor is not None else None
    return ([bash, "-c"], "Git Bash") if bash else (None, "no Git Bash (CLAUDE_CODE_GIT_BASH_PATH or Program Files)")


def matches(matcher, tool):
    """Claude Code's matcher: empty or * is every tool, else a name, A|B, or a regex (no tool for UserPromptSubmit)."""
    matcher = str(matcher or "*")
    if tool is None or matcher == "*" or tool in matcher.split("|"):
        return True
    try:
        return re.fullmatch(matcher, tool) is not None
    except re.error:
        return False


def live(wt, data, shell, danger_mark=None):
    """(ok, detail): every installed PreToolUse / UserPromptSubmit command through the hook shell (--live); with the
    danger guard there (danger_mark in its command) `git reset --hard HEAD~1` must be blocked too (KI-570: without a commit it runs where nothing
    can be lost)."""
    base = {"session_id": "dw-live-probe", "transcript_path": str(pathlib.Path(tempfile.gettempdir()) /
            "dw-live-probe.jsonl"), "cwd": str(wt), "permission_mode": "default"}
    pre = {"hook_event_name": "PreToolUse", "tool_use_id": "toolu_dw_live_probe", **base}
    calls = [("self-write", "PreToolUse", dict(pre, tool_name="Write", tool_input={
                 "file_path": str(pathlib.Path(wt) / REL), "content": "{}"}), True, None),
             ("read", "PreToolUse", dict(pre, tool_name="Read", tool_input={
                 "file_path": str(pathlib.Path(wt) / "README.md")}), False, None),
             ("reset-hard", "PreToolUse", dict(pre, tool_name="Bash", tool_input={"command": "git reset --hard HEAD~1"}),
              True, danger_mark or "\x00"),
             ("prompt", "UserPromptSubmit", dict(base, hook_event_name="UserPromptSubmit", prompt="hello"), False, "")]
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(wt), DW_HOOK_SAMPLE="1")  # a sample run is no use (KI-319)
    got, ok = [], True
    for name, event, call, block, needs in calls:
        commands = [str(h.get("command")) for e in (data.get("hooks") or {}).get(event) or [] if isinstance(e, dict)
                    and matches(e.get("matcher"), call.get("tool_name"))
                    for h in e.get("hooks") or [] if isinstance(h, dict) and h.get("command")
                    and (needs is None or needs in str(h.get("command")))]
        if needs is not None and not commands:  # the danger guard or a prompt hook is not there: nothing to test
            continue
        verdicts = []
        for command in commands:
            try:
                done = subprocess.run(shell + [command], input=json.dumps(call), capture_output=True, text=True,
                                      encoding="utf-8", errors="replace", timeout=60, cwd=wt, env=env)
                code, out = done.returncode, done.stdout.strip()
            except (OSError, subprocess.TimeoutExpired) as error:
                code, out = type(error).__name__, ""
            try:
                answer = json.loads(out) if out.startswith("{") else {}
            except ValueError:
                answer = {}
            inner = answer.get("hookSpecificOutput") if isinstance(answer.get("hookSpecificOutput"), dict) else {}
            stop = code == 2 or answer.get("decision") == "block" or inner.get("permissionDecision") == "deny"
            verdicts.append("2" if stop else str(code))
            if code not in (0, 2):
                ok = False  # 127 (not found), 1 (a crash): Claude Code would let the call through or stall on it
        blocked = "2" in verdicts
        ok = ok and bool(commands) and blocked == block
        got.append(f"{name}={'/'.join(verdicts) or 'none'}")
    return ok, " ".join(got)


def same(installed, wanted, setup):
    """5.0.0 (KI-201, P2-7): the installed hook command is the wanted one, or differs only in the Python that runs
    it while that Python still exists (setup_project_settings.same_command, base KI-105). Before, a check run by
    another Python (py -3.9, a venv) read every hook as MISSING and apply rewrote them all to that Python."""
    match = getattr(setup, "same_command", None)
    return installed == wanted or bool(match and match(installed, wanted))


def installed(data, event, pick, wanted):
    """The command of the first hook of event that pick accepts, else wanted (what a hook test runs: Claude Code runs
    the installed one)."""
    return next((str(h.get("command")) for e in (data.get("hooks") or {}).get(event) or [] if isinstance(e, dict)
                 for h in e.get("hooks") or [] if pick(h) and h.get("command")), wanted)


def approvals(data):
    return [h for e in (data.get("hooks") or {}).get("UserPromptSubmit") or [] if isinstance(e, dict)
            for h in e.get("hooks") or [] if is_approval(h)]


def problems(data, adapter, gate_cmd, beginner, setup):
    """What is missing in data (a list of short texts)."""
    out = []
    gates = [h for e in (data.get("hooks") or {}).get("PreToolUse") or [] if isinstance(e, dict)
             for h in e.get("hooks") or [] if is_gate(h)]
    entry = next((e for e in (data.get("hooks") or {}).get("PreToolUse") or [] if isinstance(e, dict)
                  and any(is_gate(h) for h in e.get("hooks") or [])), None)
    if len(gates) != 1 or not same(gates[0].get("command"), gate_cmd, setup) or gates[0].get("onFailure") != "block" \
            or (entry or {}).get("matcher") != "*":
        out.append("spec_gate")
    prompts = approvals(data)
    if len(prompts) != 1 or not same(prompts[0].get("command"), approval_command(gate_cmd), setup):
        out.append("the user's words while the transcript cannot be read (UserPromptSubmit approval_hook.py)")
    post_cmd, problem = wanted_post(data, adapter)
    if problem:
        out.append(f"post hooks ({problem})")
    for event in POST_EVENTS:
        hooks = post_hooks(data, event)
        if post_cmd and (event == "PostToolUse" or " --audit " in post_cmd):
            entries = [e for e in (data.get("hooks") or {}).get(event) or [] if isinstance(e, dict)
                       and any(ours(h) for h in e.get("hooks") or [])]
            if len(hooks) != 1 or not same(hooks[0].get("command"), post_cmd, setup) or entries[0].get("matcher") != "*":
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
    ap.add_argument("--live", action="store_true", help="check: also run each installed PreToolUse / UserPromptSubmit "
                    "command through the shell Claude Code uses for hooks, with Claude Code's own input")
    ap.add_argument("--guard-row", action="store_true", help="check, run by the DIRECTOR/GUARDS.md row (guard_check.py "
                    "all): from the deployed copy, the copies cannot be compared; that line is a NOTE, not a WARN")
    ap.add_argument("--new-worktree", action="store_true", help=argparse.SUPPRESS)  # the post-checkout hook (P2-9)
    ap.add_argument("--worktree-hook", action=argparse.BooleanOptionalAction, default=None,
                    help="apply: the git post-checkout hook that gives a new worktree the main folder's hooks: "
                         "--no-worktree-hook switches it off and later applies keep it off; --worktree-hook puts it back")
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
    if a.new_worktree:
        return new_worktree(found, setup, common, adapter, director)
    if a.action == "apply":
        adapter, lines = deploy(tools, common)
        lines += place_guard_check(tools, adapter, common)
        # KI-309: the row stays right when a worktree goes away, so it names the main folder (git lists it first)
        main_tree = next((w for w in setup.worktrees(found.root) if w.is_dir()), found.root)
        lines += place_guard_row(director, tools, found.root if a.only_this else main_tree, a.beginner, common, a.only_this)
        if a.beginner or "--danger-guard" in passthrough:
            lines += want_danger_config(setup, common, found.root, passthrough)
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
    back = load(HERE / "pairing.py", "dw_cld_pairing").older(tools, adapter)
    if back and a.action == "check":  # KI-422: install.py rollback put older tools back
        again = f'"{PY}" -I -X utf8 "{(back[1] / "hooks.py").as_posix()}" apply --repo "{pathlib.Path(found.root).as_posix()}" --tools "{tools.as_posix()}"'
        print(f"OLD_TOOLS   DIRECTOR/tools is {back[0]}: the hooks hand every call over to the files kept from it. Its own settings "
              f"entries are written by: {again}{' --beginner' if a.beginner else ''}")
        print("CLAUDE_HOOKS: FAIL worktrees=0 problems=1 warnings=0")
        return 1
    gate_cmd = gate_command(adapter, tools, brief, director)
    doctor = load(tools / "doctor.py", "dw_doctor") if (tools / "doctor.py").is_file() else None
    fails, warns = environment(a, doctor)
    stale, more = copies(adapter)
    if a.guard_row and more:
        for line in more:  # 5.0.0 C4S: the GUARDS.md row runs the deployed copy, as expected
            print("NOTE" + line[4:])
        more = []
    fails, warns = fails + stale, warns + more
    wt_fails, wt_warns, wt_lines = worktree_hook(found, setup, common, adapter, tools, a, passthrough,
                                                 a.action == "apply")
    fails, warns = fails + wt_fails, warns + wt_warns
    for line in wt_lines:
        print(line)
    missing_guard, kept = guard_check_state(tools)
    fails += missing_guard
    for line in kept:
        print(line)
    trees = [found.root] if a.only_this else list(setup.worktrees(found.root))
    # 5.0.0 KI-205 (in the base setup since C2W): old and new quoting compare alike, and the file gets the form the
    # hook shell reads; the base tool has both, so there is no fallback copy here
    plain, shellify = setup.plain_settings, setup.shell_settings
    no_limit = getattr(setup, "no_limit", lambda data: False)  # KI-432; the tools of another version have none
    if hasattr(setup, "no_limit"):
        shellify = lambda data: setup.shell_settings(data, True)  # noqa: E731
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    count, off = 0, gate_off(adapter)
    for wt in trees:
        if not wt.is_dir():
            print(f"GONE        {wt}")
            continue
        path = wt / REL
        try:
            disk = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
            if not isinstance(disk, dict):
                raise ValueError("top level is not an object")
        except ValueError as error:
            print(f"BAD_JSON    {wt} ({error}) left untouched")
            count += 1
            continue
        data = plain(disk)
        if setup.git(["check-ignore", "-q", REL.as_posix()], wt).returncode != 0:
            print(f"NOT_IGNORED {wt} left untouched (bootstrap_repo.py --repo <this worktree> ignores it)")
            count += 1
            continue
        late = ["hook timeout (KI-432: hooks.py apply writes how long each hook may take)"]
        miss = problems(data, adapter, gate_cmd, a.beginner, setup) + (late if no_limit(disk) else [])
        label = "OK"
        fixable = miss and a.action == "apply" and miss != [m for m in miss if m.startswith("hook_guard")]
        requote = path.exists() and shellify(data) != disk  # KI-205: written in the old quoting
        if fixable or a.action == "apply" and requote:
            if path.exists():
                backup = found.common_dir / "director-settings-backup"
                backup.mkdir(parents=True, exist_ok=True)
                tag = hashlib.sha1(str(wt.resolve()).encode("utf-8")).hexdigest()[:8]
                shutil.copy2(path, backup / f"{wt.name}-{tag}-{stamp}.claude-hooks.settings.local.json")
            problem = fix(data, adapter, gate_cmd) if fixable else None
            if problem:
                print(f"CONFLICT    {wt} ({problem}) left untouched")
                count += 1
                continue
            path.parent.mkdir(exist_ok=True)
            common.write_json_atomic(path, shellify(data))
            disk = json.loads(path.read_text(encoding="utf-8"))
            data, requote = plain(disk), False
            miss, label = problems(data, adapter, gate_cmd, a.beginner, setup) + (late if no_limit(disk) else []), "SET"
        if miss:
            print(f"MISSING     {wt} ({', '.join(miss)})")
            count += 1
            continue
        dead = disabled_here(wt, data, doctor)
        if dead:
            print(f"DISABLED    {wt} (disableAllHooks is true in the {', '.join(dead)} settings: no hook runs)")
            count += 1
            continue
        tests = [gate_works(installed(data, "PreToolUse", is_gate, gate_cmd), wt, director, off is not None)]
        post_cmd = wanted_post(data, adapter)[0]
        if post_cmd:
            tests.append(post_works(installed(data, "PostToolUse", ours, post_cmd), wt))
        detail = "; ".join(d for _, d in tests) + ("; old quoting, apply rewrites it (KI-205)" if requote else "")
        if all(ok for ok, _ in tests):
            print(f"{label:<11} {wt} ({detail})")
        else:
            print(f"HOOK_FAIL   {wt} ({detail})")
            count += 1
            continue
        if a.live:
            shell, how = hook_shell(doctor)
            if shell is None:
                warns.append(f"WARN        --live {wt}: {how}, so the hooks were not run the way Claude Code runs them")
                continue
            ok, detail = live(wt, disk, shell, (getattr(setup, "CLD_HOOKS", {}).get("danger_guard") or (0, None))[1])
            print(f"{'LIVE' if ok else 'LIVE_FAIL':<11} {wt} ({how}: {detail})")
            count += 0 if ok else 1
    for line in fails + warns:
        print(line)
    if off:  # KI-286: said on every run, so it is never forgotten; the user's own decision is no warning
        print(f"R6_OFF      使用者 {str(off.get('recorded_at'))[:10]} 關閉了規格閘門（原話：{off.get('prompt')}）：不等規格核准；"
              "使用者說要裝回來時，用 approval_hook.py switch on 記下那則訊息")
    count += len(fails)
    word = "FAIL" if count else "WARN" if warns else "PASS"
    print(f"CLAUDE_HOOKS: {word} worktrees={len(trees)} problems={count} warnings={len(warns)}"
          + (" (beginner: spec gate and danger guard, no classic hook_guard)" if a.beginner else ""))
    return 0 if word == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
