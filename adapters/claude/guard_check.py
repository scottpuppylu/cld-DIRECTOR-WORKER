#!/usr/bin/env python3
# dw-cld-guard-check (hooks.py apply replaces a file with this mark; a guard_check.py without it is the project's own)
"""Claude Code adapter (4.0.1+cld.4): BOOTSTRAP step 11's DIRECTOR/tools/guard_check.py, put in place by
`hooks.py apply` (a trusted install step, like install.py), so neither Claude nor the user has to write it into
DIRECTOR/tools, which the spec gate never lets Claude Write / Edit (docs/13 section 11, docs/06b).

  python -I -X utf8 <D>/tools/guard_check.py [fixed|all] [--repo REPO] [--director D] [--beginner]

fixed (default) is read-only and runs before the brief passes (GATE_RULES.json: guard_check.py first fixed):
  hooks        <D>/adapters/claude/hooks.py check: the cld hooks (spec gate, chat approval, post dispatcher,
               hook_guard / danger guard) in every worktree; only its own "copies cannot be compared" WARN (it runs
               from the deployed copy) is not a problem
  settings     setup_project_settings.py report mode, every worktree OK; MISSING hooks.PostToolUse /
               hooks.PostToolUseFailure (the cld G3 collapse into post_tool_hook.py, checked by `hooks` above; a named
               classic hook such as `inject_scan.py` only while the dispatcher carries its option) and
               entries marked "(not wanted)" (flags this check does not know) do not count; any other line does
  ignored      git -C REPO check-ignore -q .claude/settings.local.json
  setup        setup_check.py <D> (PO page line and pin, PO_PENDING, RESUME_STATE header, director_work.json)
  rounds       round_check.py --dir for DIRECTOR and every worktree of REPO that has a RESUME_STATE*.md
all also runs every row of <D>/GUARDS.md whose 怎麼檢查 cell holds `run: COMMAND` (shell, cwd D, 300 s); a row
without one prints a NOTE (checked by hand). `all` runs project commands, so the spec gate lets it wait for the brief.

REPO and the mode come from --repo / --beginner, else from <D>/adapters/claude/guard_check.json (hooks.py apply
writes it), else REPO is the folder above DIRECTOR and the mode is director_work.json's `mode`.
Each item prints `OK      name (detail)` or `MISSING name (detail)` with a `  重建:` line; last line
`GUARD_CHECK: PASS|FAIL items=N missing=M`; exit 0 PASS, 1 a missing item, 2 cannot run. Standard library only.
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
PY = [sys.executable, "-I", "-X", "utf8"]
G3_ITEMS = re.compile(r"hooks\.PostToolUse(?:Failure)?")
# 5.0.0 (base KI-168): the base now names the classic post hook it misses ("hooks.PostToolUse inject_scan.py"), and
# inject_scan is on by default; after the G3 collapse that hook runs inside post_tool_hook.py (--inject / --audit /
# --poll), so the item counts only when the worktree's dispatcher does not carry that option.
G3_SCRIPT = re.compile(r"hooks\.PostToolUse(?:Failure)?\s+(audit_log|inject_scan|poll_hint)\.py")
G3_OPTION = {"audit_log": "--audit", "inject_scan": "--inject", "poll_hint": "--poll"}
COPIES_WARN = "WARN        copies:"


def run(argv, cwd=None, timeout=600, shell=False):
    """(exit code, stdout + stderr)."""
    try:
        done = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, shell=shell)
    except (OSError, subprocess.TimeoutExpired) as error:
        return type(error).__name__, ""
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def tail(text, n=3):
    lines = [line for line in text.splitlines() if line.strip()]
    return " | ".join(lines[-n:])[:400]


def split_items(inside):
    """'a, b (x, y), c' -> ['a', 'b (x, y)', 'c']."""
    out, depth, cur = [], 0, ""
    for ch in inside:
        depth += ch == "("
        depth -= ch == ")"
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    return [x for x in out + [cur.strip()] if x]


def dispatcher_options(worktree):
    """The options of the cld post dispatcher (post_tool_hook.py) in that worktree's settings.local.json."""
    try:
        data = json.loads((pathlib.Path(worktree) / ".claude" / "settings.local.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return ""
    hooks = data.get("hooks") if isinstance(data, dict) else None
    return " ".join(str(h.get("command", "")) for event in ("PostToolUse", "PostToolUseFailure")
                    for e in ((hooks or {}).get(event) or []) if isinstance(e, dict)
                    for h in (e.get("hooks") or []) if isinstance(h, dict) and "post_tool_hook.py" in str(h.get("command")))


def collapsed(item, carried):
    """True when item is a classic post hook the G3 dispatcher already runs."""
    if G3_ITEMS.fullmatch(item):
        return True
    found = G3_SCRIPT.fullmatch(item)
    return bool(found) and G3_OPTION[found.group(1)] + " " in carried + " "


def settings_problems(text):
    """The setup report lines that are real problems (see the docstring)."""
    bad = []
    for line in text.splitlines():
        word = line.split(" ", 1)[0]
        if word in ("OK", "GONE", "RESULT", "STATUSLINE", "USER_LEVEL", "") or line.startswith(" "):
            continue
        if word == "MISSING":
            found = re.match(r"MISSING\s+(.*?)\s+\((.*)\)\s*$", line)
            items = split_items(found.group(2)) if found else [line]
            carried = dispatcher_options(found.group(1)) if found else ""
            left = [i for i in items if not collapsed(i, carried) and not i.endswith("(not wanted)")]
            if left:
                bad.append(f"{line.split('(')[0].strip()} ({', '.join(left)})")
            continue
        if re.match(r"[A-Z_]{2,}\s", line):
            bad.append(line.strip())
    return bad


def guard_rows(path):
    """[(機制, check cell)] of the GUARDS.md table."""
    rows = []
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8-sig")
    except OSError:
        return rows
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4 or not line.lstrip().startswith("|") or set(cells[0]) <= set("-: ") or cells[0] == "機制":
            continue
        rows.append((cells[0], cells[3]))
    return rows


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scope", nargs="?", default="fixed", choices=("fixed", "all"))
    ap.add_argument("--director", help="the DIRECTOR folder (default: the folder above this tools folder)")
    ap.add_argument("--repo", help="the project's git checkout")
    ap.add_argument("--beginner", action="store_true", help="beginner mode (no classic hook_guard wanted)")
    ap.add_argument("--hooks-option", action="append", default=[], help=argparse.SUPPRESS)  # tests: --hooks-option=--home ...
    a = ap.parse_args(argv)
    director = pathlib.Path(a.director).resolve() if a.director else HERE.parent
    tools = director / "tools"
    hooks = director / "adapters" / "claude" / "hooks.py"
    saved = {}
    try:
        saved = json.loads((director / "adapters" / "claude" / "guard_check.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    try:
        mode = json.loads((director / "director_work.json").read_text(encoding="utf-8")).get("mode")
    except (OSError, ValueError, AttributeError):
        mode = None
    repo = pathlib.Path(a.repo or saved.get("repo") or director.parent).resolve()
    beginner = a.beginner or bool(saved.get("beginner")) or mode == "beginner"
    if not (tools / "setup_project_settings.py").is_file() or not hooks.is_file():
        print(f"guard_check: {tools} / {hooks.parent} is not an installed DIRECTOR (install.py, hooks.py apply)")
        print("GUARD_CHECK: FAIL (cannot run)")
        return 2
    print(f"GUARD_CHECK {a.scope} director={director.as_posix()} repo={repo.as_posix()} "
          f"mode={'beginner' if beginner else 'general'}")
    flag = ["--beginner"] if beginner else []
    apply_cmd = (f"python -I -X utf8 <rules>/adapters/claude/hooks.py apply --repo {repo.as_posix()} "
                 f"--tools {tools.as_posix()}{' --beginner' if beginner else ''} [-- <setup options>]")
    results = []

    def item(name, ok, detail, rebuild):
        results.append(ok)
        print(f"{'OK     ' if ok else 'MISSING'} {name} ({detail})")
        if not ok:
            print(f"  重建: {rebuild}")

    code, out = run([*PY, str(hooks), *a.hooks_option, "check", "--repo", str(repo), "--tools", str(tools), *flag])
    last = next((line for line in reversed(out.splitlines()) if line.startswith("CLAUDE_HOOKS:")), "")
    warns = [line for line in out.splitlines() if line.startswith("WARN")]
    hooks_ok = code == 0 or (code == 1 and " problems=0 " in last + " " and all(w.startswith(COPIES_WARN) for w in warns))
    item("hooks", hooks_ok, last or tail(out), apply_cmd)

    code, out = run([*PY, str(tools / "setup_project_settings.py"), "--repo", str(repo)])
    bad = settings_problems(out)
    item("settings", code in (0, 1) and not bad, "; ".join(bad)[:400] or "every worktree OK (G3 post hooks: see hooks)",
         apply_cmd)

    code, out = run(["git", "-C", str(repo), "check-ignore", "-q", ".claude/settings.local.json"])
    item("ignored", code == 0, f"git check-ignore exit {code}",
         f"python -I -X utf8 {tools.as_posix()}/bootstrap_repo.py --repo {repo.as_posix()}")

    code, out = run([*PY, str(tools / "setup_check.py"), str(director)])
    item("setup", code == 0, tail(out, 2), f"fix what setup_check.py {director.as_posix()} lists (BOOTSTRAP step 6)")

    dirs = [director]
    code, out = run(["git", "-C", str(repo), "worktree", "list", "--porcelain"])
    if code == 0:
        dirs += [pathlib.Path(line[9:].strip()) for line in out.splitlines() if line.startswith("worktree ")]
    seen = set()
    for folder in dirs:
        if str(folder).lower() in seen or not folder.is_dir() or not list(folder.glob("RESUME_STATE*.md")):
            continue
        seen.add(str(folder).lower())
        code, out = run([*PY, str(tools / "round_check.py"), "--dir", str(folder)])
        item(f"rounds {folder.as_posix()}", code == 0, tail(out, 2),
             "write the ROOT_CAUSE_STUDY / FIX_ROUNDS lines round_check.py asks for (docs/07)")

    if a.scope == "all":
        for name, cell in guard_rows(director / "GUARDS.md"):
            found = re.search(r"`run:\s*([^`]+)`", cell)
            if not found:
                print(f"NOTE    guard {name}: no `run:` command in 怎麼檢查, checked by hand")
                continue
            code, out = run(found.group(1).strip(), cwd=str(director), timeout=300, shell=True)
            item(f"guard {name}", code == 0, f"exit {code}: {tail(out, 2)}", "the 重建指令 of this row in GUARDS.md")

    missing = results.count(False)
    print(f"GUARD_CHECK: {'FAIL' if missing else 'PASS'} items={len(results)} missing={missing}")
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
