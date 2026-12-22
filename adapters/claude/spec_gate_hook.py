#!/usr/bin/env python3
"""Claude Code adapter (4.0.1+cld.4; since 3.0.0-cld.1, R6 / PLAN 6.3): the spec gate as a PreToolUse hook, in
general AND beginner mode.

  "PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "onFailure": "block", "command":
      "<PY> -I -X utf8 <D>/adapters/claude/spec_gate_hook.py --tools <D>/tools --brief <D>/BRIEF.md --director <D>"}]}]

R6 is a guard against slips, not a security boundary (adapters/claude/README.md lists the known ways around it).
Before the brief passes `spec_gate.py check` (LOCKED, the user's words and time, no open item, content filled in,
prior-art survey, approved snapshot = this exact brief) a call runs only when it is on the read-only side
(GATE_RULES.json beside this file, or --rules):
  read     Read / Glob / Grep / LS / NotebookRead / WebSearch / WebFetch, and an Agent / Task of a read-only type
           (--read-only-agent, default Explore, Plan, claude-code-guide, web-fetch) without isolation=worktree. These
           are answered from the tool name alone, before anything is loaded: they run even when the hook is broken.
  free     the built-in tools of free_tools (questions, plans, tool search...; no file written, no worker started)
  shell    Bash / PowerShell / Monitor when every simple command of the line is on the read-only list (git status /
           log / diff / show / branch --list..., ls, cat, grep, rg, find, the read-only DW tools in DIRECTOR/tools)
           and no output goes to a file; bash -c, sh -c, cmd /c, powershell -Command, pwsh -c, eval and env are opened
           and their commands checked too, and each wrapped string gets the same file-output check (cld fix L3); a
           line that cannot be split that way waits. Blocked options also match as a --long prefix and inside a
           one-letter bundle (cld fix L1 / L4); after cd, relative DW tools and git add / commit wait
  init     BOOTSTRAP steps 3, 4, 7 and 11 in general mode (cld fix L2): bootstrap_repo.py (--add CLAUDE.local.md only),
           setup_project_settings.py without --apply, git check-ignore, and `git add` / `git commit -m MSG -- NAME`
           of the git_commit_allow names (CLAUDE.md) only
  mcp      an MCP tool whose name reads (search / fetch / read / get / list...) and has no write word
  write    Write / Edit / MultiEdit / NotebookEdit of a DIRECTOR state file or a file of BOOTSTRAP step 3
           (director_allow), of CLAUDE.md, CLAUDE.local.md or .gitignore at the top of the checkout (exact names), or
           of a file outside this project's checkouts (outside any git checkout, or in another repo: 5.0.0 P2-3;
           a .git folder still waits)
Everything else waits for the brief (exit 2; the reason goes to Claude on stderr): product code, branches,
worktrees, workers (Agent, claude -p, start_session), other MCP tools, unknown tools.

Always blocked, also after the brief passes: an approval nothing checks against the user's words: `spec_gate.py approve`
without --from-chat (approve anywhere in the arguments) or with a --reader or a --transcript outside the transcripts
folder, `gate_check.py --snapshot` (also --snap, --sn, --snaps=DIR; 5.0.0: also with a variable as the runner,
`$PY spec_gate.py approve`, and inside a powershell -EncodedCommand), and any approval, or approval_hook.py switch, by a
subagent or a worker (5.2.0 KI-352 / KI-372: the Director reads the user's words and records them). `approve --from-chat`,
its --help and approval_hook.py switch / status from the main conversation run, also before the brief passes. Also deleting a
session (a delete_session-type MCP tool, or rm / del / Remove-Item... of a path in the
session transcripts folder; 5.0.0 KI-166, GATE_RULES.json session_delete; archive instead), and Write / Edit into DIRECTOR/tools, DIRECTOR/adapters, the snapshot folder, a .claude/settings*.json or
the session transcripts (<CLAUDE_CONFIG_DIR or ~/.claude>/projects; 5.2.0 KI-353: a project's memory/ folder there holds
Claude's own notes and is written freely).

cld.4 / 5.2.0 (KI-372): the user approves in the chat, in his own words. On a gated call approval_hook.settle looks for the
words the card quotes (使用者確認原話) in a line a person sent in this conversation and writes the approval; when he said more than
that, the block shows it (READ_FIRST) and the one command that records it. A snapshot with no such record does not open the
gate. While the user has the gate switched off, the approval is still written when the facts are there (KI-352).

5.2.0 (KI-354): the gate is for the conversations of this project's Director and workers. One is known by
runtime.roles.director_sessions, DW_SESSION_ROLE, a linked worktree, or because it wrote a file in DIRECTOR/ (kept in
DIRECTOR/.dw_state/gate_sessions.json). Another conversation in the same folder waits for nothing and is told so once, but only
while a known one was active in the last 24 hours; with none, every conversation counts as the Director's, as before.

When the brief passes, every other call runs. The brief is read on each gated call (no cache), so a brief edited
after approval (CHANGED) closes the gate again at once. A hook input that is not a JSON object, a brief that cannot be
read, a broken GATE_RULES.json or any error of this hook blocks a call that is not a read (exit 2): no result is
never a pass. The hook entry has "onFailure": "block" (Claude Code 2.1.295 or later), so a hook that cannot start
blocks too. Standard library only.
"""
import argparse
import fnmatch
import importlib.util
import json
import os
import pathlib
import re
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
READ_TOOLS = ("Read", "Glob", "Grep", "LS", "NotebookRead", "WebSearch", "WebFetch")
AGENT_TOOLS = ("Agent", "Task")
READ_ONLY_AGENTS = ("Explore", "Plan", "claude-code-guide", "web-fetch")
WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
SHELL_TOOLS = {"Bash": "bash", "Monitor": "bash", "PowerShell": "powershell"}
WORKTREE_TOOLS = ("EnterWorktree",)
CHANGE_DIR = ("cd", "chdir", "pushd", "popd", "set-location", "sl", "push-location", "pop-location")
SHELL_WRAPPERS = ("bash", "sh", "zsh", "dash", "ksh", "cmd", "powershell", "pwsh", "eval", "iex", "invoke-expression")
PYTHON = re.compile(r"(?:python[\d.]*|pythonw|py)")
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
BRANCH_LIST = {"-l", "--list", "-a", "--all", "-r", "--remotes", "-v", "-vv", "--verbose", "--show-current", "--column",
               "--no-column", "--color", "--no-color", "-i", "--ignore-case", "--omit-empty"}
BRANCH_VALUE = {"--contains", "--no-contains", "--merged", "--no-merged", "--points-at", "--sort", "--format", "--abbrev"}
APPROVE_NOTE = ("規格只能由使用者自己核准，程式要對得到他說的話。總監讀到使用者同意後，把原話抄進初衷卡「使用者確認原話」，再由主對話跑 "
                "`python -I -X utf8 <DIRECTOR>/tools/spec_gate.py approve --brief <初衷卡> --from-chat`（平常不用跑，閘門會自己核對）。"
                "使用者不用打固定的句子。子代理和工作者把那則訊息回報給總監。")
ROLE_ENV = "DW_SESSION_ROLE"
SESSIONS, ACTIVE_HOURS = "gate_sessions.json", 24  # 5.2.0 KI-354
LATE_SECONDS = 600  # 5.2.0 KI-352: gate off: how often the approval is looked for again


class Unsplittable(Exception):
    """A shell line, or a part of it, that cannot be read command by command."""


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def argv_values(argv, name):
    """The values of `name VALUE` / `name=VALUE` in argv, without argparse (the read path must not fail)."""
    out = []
    for i, word in enumerate(argv):
        if word == name and i + 1 < len(argv):
            out.append(argv[i + 1])
        elif word.startswith(name + "="):
            out.append(word.split("=", 1)[1])
    return out


def read_call(call, argv):
    """True when the call only reads and is answered from its name alone."""
    tool, given = call.get("tool_name"), call.get("tool_input")
    if tool in READ_TOOLS:
        return True
    if tool in AGENT_TOOLS and isinstance(given, dict) and given.get("isolation") != "worktree":
        return given.get("subagent_type") in (tuple(argv_values(argv, "--read-only-agent")) or READ_ONLY_AGENTS)
    return False


def load_rules(path):
    rules = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    for key, inner in (("free_tools", "names"), ("mcp", "block_words"), ("mcp", "allow_words"), ("mcp", "dispatch"),
                       ("mcp", "allow_tools"), ("shell", "commands"), ("shell", "git"), ("shell", "null_targets"),
                       ("shell", "git_options"), ("shell", "git_blocked_options"), ("director_allow", "globs"),
                       ("repo_root_allow", "names"), ("session_delete", "mcp_tools"), ("session_delete", "commands")):
        if not isinstance((rules.get(key) or {}).get(inner), list):
            raise ValueError(f"{path}: {key}.{inner} is not a list")
    if not isinstance(rules["shell"].get("dw_tools"), dict) or not isinstance(rules["shell"].get("blocked_options"), dict):
        raise ValueError(f"{path}: shell.dw_tools / shell.blocked_options is not an object")
    return rules


def key(path):
    return os.path.normcase(os.path.realpath(path))


def fold(name):
    """A name or glob as the file system compares it (case folded on Windows; / kept)."""
    return name.lower() if os.name == "nt" else name


def inside(path, folder):
    path, folder = key(path), key(folder)
    return path == folder or path.startswith(folder.rstrip("\\/") + os.sep)


# ---- shell lines ------------------------------------------------------------------------------------------------

def simple(command, shell, guard, depth=0, inner=None):
    """[(name, args, first word)] of every simple command, with bash -c / cmd /c / powershell -Command / eval / env
    opened; Unsplittable when a part cannot be read that way. inner (a list) gets (string, shell) of every command
    string a wrapper runs, for the redirect check (cld fix L3)."""
    if depth > 8:
        raise Unsplittable("nested too deep")
    out = []
    line = literal_reflog(command, shell)
    for words in guard.parse(read_blocks(line) if shell == "powershell" else line, shell):
        if words:
            out += expand(words, shell, guard, depth, inner)
    return out


REFLOG = re.compile(r"@\{[\w.:+-]*\}")
ESCAPE = {"bash": "\\", "powershell": "`", "cmd": "^"}


def literal_reflog(command, shell):
    """5.0.0 KI-020: a reflog selector outside quotes (git show stash@{0}, HEAD@{1}, @{u}, main@{2.days.ago}) is the
    word git gets: Bash keeps braces that are not a whole word and hold no comma or .. as they are, and PowerShell
    hands {0} to git as an argument without running it (git then reads other words, but the git command is the same).
    The base parser reads every { and } as a group, so git show stash@{0} turned into a command named 0 and waited.
    The selector is quoted here ('{0}', in cmd "{0}") so the parser sees one word; a brace with anything else inside
    ($, space, comma, ..) is left alone and still splits (errs on blocking)."""
    quote_char = '"' if shell == "cmd" else "'"
    esc = ESCAPE.get(shell, "\\")
    out, quote, i = [], None, 0
    while i < len(command):
        c = command[i]
        if quote:
            out.append(c)
            if c == esc and quote == '"' and i + 1 < len(command):
                out.append(command[i + 1])
                i += 2
                continue
            if c == quote:
                quote = None
            i += 1
            continue
        if c == esc and i + 1 < len(command):
            out.append(command[i:i + 2])
            i += 2
            continue
        if c in "'\"" and (shell != "cmd" or c == '"'):
            quote = c
        hit = REFLOG.match(command, i) if c == "@" and command[i - 1:i] != "$" else None
        if hit and ".." not in hit.group(0):
            out.append("@" + quote_char + hit.group(0)[1:] + quote_char)
            i = hit.end()
            continue
        out.append(c)
        i += 1
    return "".join(out)


# 5.1.0 KI-311: what a PowerShell script block may hold and still only read: variables and their properties (no method
# call), comparisons, plain strings, numbers, arithmetic, [math] / [datetime] and the like, (Get-Date).AddDays(...).
READ_WORD = "DW_READ_BLOCK"
READ_TOKEN = (r"""(?:[ \t]|'[^']*'|"[^"$`]*"|\$\w+(?:\.\w+)*(?![\w.(:\[])|\(Get-Date\)(?:\.\w+\(?)?"""
              r"|\[(?:math|int|long|double|string|datetime|bool)\](?:::\w+\(?)?|(?<![\w.])\d+(?:\.\d+)?(?:[kmgtp]b)?(?!\w)"
              r"|-(?:[ic]?(?:eq|ne|gt|ge|lt|le|like|notlike|match|notmatch|contains|notcontains|in|notin|replace|split)"
              r"|and|or|not|xor|is|isnot|as|f|join)(?!\w)|[!()+*/,-])")
READ_BLOCK = r"\{" + READ_TOKEN + r"+\}"
READ_BLOCKS = re.compile(rf"@\{{\s*(?:\w+\s*=\s*(?:'[^']*'|\"[^\"$`]*\"|\w+|{READ_BLOCK})\s*(?:;\s*|(?=\}})))+\}}|{READ_BLOCK}", re.I)


def read_blocks(command):
    """5.1.0 KI-311: the PowerShell line with every script block that only reads ({ $_.Length -gt 5 }, and the calculated
    column @{n='MB';e={$_.Length/1MB}}) as one word, so a filter does not look like a command named $_.Length. A block
    with anything else in it (a command, a method call, an assignment, | ; &) stays and is judged part by part. A line
    this cannot follow for certain (comments, here-strings, backticks, curly quotes) comes back as it was.
    The same function is in the cld and agy spec gates."""
    if "{" not in command or re.search("[`\u2018-\u201f#]|@['\"]|\\$'|--%|\\\\['\"{}]", command):
        return command
    out, quote, i = [], None, 0
    while i < len(command):
        c = command[i]
        if quote:
            quote = None if c == quote else quote
        elif c in "'\"":
            quote = c
        elif c in "@{" and command[i - 1:i] not in ("$", "@"):
            hit = READ_BLOCKS.match(command, i)
            if hit:
                out.append(READ_WORD)
                i = hit.end()
                continue
        out.append(c)
        i += 1
    return "".join(out)


def expand(words, shell, guard, depth, inner=None):
    if ASSIGN.match(words[0]):
        raise Unsplittable(f"sets {words[0].split('=', 1)[0]} for the command")
    name, rest = guard.command_name(words[0]), words[1:]
    if name == "env":
        i = 0
        while i < len(rest) and rest[i].startswith("-"):
            if rest[i] in ("-i", "--ignore-environment", "-0", "--null", "-"):
                i += 1
            elif rest[i] in ("-u", "--unset"):
                i += 2
            elif rest[i].startswith("--unset="):
                i += 1
            else:
                raise Unsplittable(f"env {rest[i]}")
        rest = rest[i:]
        if not rest:
            return [("env", [], words[0])]
        if ASSIGN.match(rest[0]):
            raise Unsplittable("env sets a variable for the command")
        return expand(rest, shell, guard, depth + 1, inner)
    if name in SHELL_WRAPPERS:
        low = [w.lower() for w in rest]
        if name in ("powershell", "pwsh") and any(w in ("-f", "-fi", "-fil", "-file", "-e", "-ec") or
                                                  len(w) > 3 and "-encodedcommand".startswith(w) for w in low):
            raise Unsplittable(f"{name} runs a file or an encoded command")
        run = guard.string_run(name, rest)
        if run is None:
            raise Unsplittable(f"{name} without a command string")
        if inner is not None:
            inner.append(run)
        return simple(run[0], run[1], guard, depth + 1, inner)
    return [(name, rest, words[0])]


def script_of(name, rest, word):
    """(script word, its args) when the command runs a Python script, else None; Unsplittable for python -c / -m."""
    if name.endswith(".py"):
        return word, rest
    if not PYTHON.fullmatch(name):
        return None
    i = 0
    while i < len(rest) and rest[i].startswith("-"):
        w = rest[i]
        if w in ("-I", "-B", "-u", "-E", "-s", "-S", "-O", "-OO", "-q") or name == "py" and re.fullmatch(r"-\d+(?:\.\d+)?(?:-\d+)?", w):
            i += 1
        elif w in ("-X", "-W"):
            i += 2
        elif w[:2] in ("-X", "-W"):
            i += 1
        else:
            raise Unsplittable(f"{name} {w}")
    if i >= len(rest):
        raise Unsplittable(f"{name} without a script reads its commands from the input")
    return rest[i], rest[i + 1:]


def positional(args):
    return [a for a in args if not a.startswith("-")]


def option_hit(word, option, takes=""):
    """True when word gives option (cld fix L1 / L4): the option itself or OPTION=VALUE; for a --long option also any
    longer-than-"--" prefix of it, as argparse, getopt_long and git take a unique prefix (--snap = --snapshot); for a
    one-letter -X option also -XVALUE and a bundle -aX (sort -ofile, git grep -Oless), read letter by letter up to the
    first letter of takes (an option whose value follows in the same word: date -Iseconds is -I seconds, not -s).
    Other one-dash words (find's -exec) only match whole. Errs on blocking: an ambiguous prefix the program itself
    would refuse still matches."""
    head = word.split("=", 1)[0]
    if head == option:
        return True
    if option.startswith("--"):
        return head.startswith("--") and len(head) > 2 and option.startswith(head)
    if len(option) == 2 and option[0] == "-" and option[1] != "-" and word.startswith("-") and not word.startswith("--"):
        for letter in word[1:]:
            if letter == option[1]:
                return True
            if letter in takes:
                return False
    return False


def first_hit(args, options, takes=""):
    """The first word of args that gives one of options (option_hit), or None."""
    return next((a for a in args if any(option_hit(a, o, takes) for o in options)), None)


APPROVE_OPTIONS = {"gate_check.py": ("--snapshot",)}  # cld fix L1: matched with option_hit, so --snap counts
CHAT_FORM = re.compile(r"\s(?:--from-chat|--help|-h)\b")
APPROVE_ROUGH = re.compile(r"spec_gate(?:\.py)?\W[^\n]*\bapprove\b|approval_hook|"
                           r"gate_check(?:\.py)?\W[^\n]*--sn(?:a(?:p(?:s(?:h(?:o(?:t)?)?)?)?)?)?(?![\w-])", re.I)


APPROVE_SCRIPTS = ("spec_gate.py", "gate_check.py", "approval_hook.py")
# 5.0.0 (batch 2 ruling 6): a variable in command-name position (`$PY`, `"$X"`); the script after it is still visible
VAR_HEAD = re.compile(r'^"?\$\w')


def encoded_texts(command, shell_name, guard):
    """5.0.0 C4V CLD1: the decoded text of every powershell / pwsh -EncodedCommand on the line, from the base
    (hook_guard.encoded_commands, KI-241: only where powershell / pwsh is the command, also inside bash -c and other
    wrappers). Until C4V cld read every `-e <base64>` on the line, so `X=1 grep -e <base64 of an approve>` was
    blocked as an approve. Nothing when the base cannot read the line."""
    try:
        return list(guard.encoded_commands(command, shell_name))
    except Exception:  # noqa: BLE001 - a line the base cannot read has no -EncodedCommand it can name
        return []


def not_director(call):
    """Why this call is not the Director's own (5.2.0 KI-372: who records the user's words), or None."""
    call = call if isinstance(call, dict) else {}
    if call.get("agent_id"):
        return "a subagent"
    role = os.environ.get(ROLE_ENV)
    return f"{ROLE_ENV}={role}" if role and role != "director" else None


def chat_approval(args, call):
    """None when `spec_gate.py approve ARGS` checks the user's words itself (5.2.0 KI-352), else why it may not run."""
    if any(a in ("-h", "--help") for a in args):
        return None
    if not any(option_hit(a, "--from-chat") for a in args):
        return "without --from-chat"
    if any(a.split("=", 1)[0] in ("--reade", "--reader") for a in args):  # not --read N, an option of its own
        return "with a --reader of its own"
    for i, arg in enumerate(args):
        if option_hit(arg, "--transcript"):
            given = arg.split("=", 1)[1] if "=" in arg else (args[i + 1] if i + 1 < len(args) else "")
            if not os.path.isabs(given) or not any(inside(given, root) for root in transcript_roots(transcripts())):
                return "with a --transcript outside the transcripts folder"
    who = not_director(call)
    return f"by {who}" if who else None


def approves(commands, call=None):
    """The words of a command that approves the brief (spec_gate.py approve, gate_check.py --snapshot) without checking the
    user's words, or None. 5.2.0 KI-352: approve --from-chat, --help and approval_hook.py switch / status are no such command.
    cld fix L1: `approve` counts anywhere in the arguments (spec_gate.py --brief B approve), --snapshot also as a
    prefix (--snap, --snaps=DIR)."""
    for name, rest, word in commands:
        try:
            found = script_of(name, rest, word)
        except Unsplittable:
            continue
        if not found and VAR_HEAD.match(word):  # 5.0.0 ruling 6: `$PY DIRECTOR/tools/spec_gate.py approve`
            at = next((i for i, w in enumerate(rest) if re.split(r"[\\/]", w)[-1].lower() in APPROVE_SCRIPTS), None)
            found = (rest[at], rest[at + 1:]) if at is not None else None
        if not found:
            continue
        script, args = found
        base = re.split(r"[\\/]", script)[-1].lower()
        shown, why = f"{base} {' '.join(args[:3])}".strip(), None
        if base == "approval_hook.py":
            known = args[:1] and args[0] in ("switch", "status", "-h", "--help")
            why = "in a form that is not switch / status" if not known else not_director(call) and f"by {not_director(call)}"
        elif base == "spec_gate.py" and "approve" in args:
            why = chat_approval(args, call)
        elif first_hit(args, APPROVE_OPTIONS.get(base, ())):
            why = "without the user's words"
        if why:
            return f"{shown} ({why})"
    return None


GIT_IDENTITY = re.compile(r"user\.(?:name|email)=[^\n]*")  # git -c user.name=... -c user.email=... (docs/13 step 4.3)
COMMIT_MESSAGE = ("-m", "--message")


def commit_reason(sub, args, base, rules, common):
    """cld fix L2: None when `git add` / `git commit` only touches a name of git_commit_allow (CLAUDE.md, BOOTSTRAP
    step 4.3), else why it waits. add: only `--` and those names. commit: -m MSG / -q and at least one pathspec, all
    of them those names; with pathspecs git commits only those files (--only), never other staged changes."""
    names = [fold(n) for n in rules["git_commit_allow"]["names"]]
    specs, j = [], 0
    while j < len(args):
        word = args[j]
        if word == "--":
            specs += args[j + 1:]
            break
        if sub == "commit" and word.startswith("-") and not word.startswith("--") and len(word) > 2 and word[1] == "m":
            j += 1  # -mMESSAGE
            continue
        if sub == "commit" and word.split("=", 1)[0] in COMMIT_MESSAGE:
            j += 1 if "=" in word else 2
            continue
        if sub == "commit" and word in ("-q", "--quiet"):
            j += 1
            continue
        if word.startswith("-"):
            return f"git {sub} {word.split('=', 1)[0]}"
        specs.append(word)
        j += 1
    if not specs:
        return f"git {sub} without a file name (only {', '.join(rules['git_commit_allow']['names'])} before the brief)"
    if base is None:
        return f"git {sub} with a relative folder and no cwd"
    repo = common.find_repo(base)
    if repo is None:
        return f"git {sub} outside a git checkout"
    for spec in specs:
        if re.search(r"[*?\[\]]", spec) or spec.startswith(":"):
            return f"git {sub} {spec} (a pattern, not a file name)"
        rel = os.path.relpath(key(os.path.join(base, spec)), key(repo.root))
        if rel not in names:
            return f"git {sub} {spec} (only {', '.join(rules['git_commit_allow']['names'])} at the top of the checkout)"
    return None


def git_reason(rest, rules, cwd=None, common=None):
    shell = rules["shell"]
    i, base = 0, cwd
    while i < len(rest) and rest[i].startswith("-"):
        opt = rest[i].split("=", 1)[0]
        if opt == "-c" and i + 1 < len(rest) and GIT_IDENTITY.fullmatch(rest[i + 1]):
            i += 2  # cld fix L2: only the identity of a local commit, no other setting (core.fsmonitor runs a program)
            continue
        if opt not in shell["git_options"]:
            return f"git {opt}"
        if opt == "-C":
            value = rest[i].split("=", 1)[1] if "=" in rest[i] else (rest[i + 1] if i + 1 < len(rest) else "")
            base = os.path.join(base, value) if base is not None else (value if os.path.isabs(value) else None)
        elif opt in ("--git-dir", "--work-tree"):
            base = None  # add / commit then wait: the hook does not follow another git folder
        i += 2 if opt in ("-C", "--git-dir", "--work-tree") and "=" not in rest[i] else 1
    if i >= len(rest):
        return None
    sub, args = rest[i].lower(), rest[i + 1:]
    if sub in ("add", "commit") and common is not None and rules.get("git_commit_allow"):
        return commit_reason(sub, args, base, rules, common)
    form = (shell.get("git_forms") or {}).get(sub) if sub not in ("about", "purpose", "why_not_remind", "exit",
                                                                     "example_allow") else None
    if sub not in shell["git"] and not isinstance(form, dict):
        return f"git {sub} is not on the read-only list"
    bad = first_hit(args, shell["git_blocked_options"])
    if bad:
        return f"git {sub} {bad.split('=', 1)[0]}"
    if isinstance(form, dict):
        reason = form_reason(sub, args, form)
        if reason:
            return reason
    if sub == "branch":
        listing = any(a in ("-l", "--list") for a in args)
        j = 0
        while j < len(args):
            opt = args[j].split("=", 1)[0]
            if opt in BRANCH_VALUE:
                j += 2 if "=" not in args[j] and j + 1 < len(args) and not args[j + 1].startswith("-") else 1
                continue
            if args[j].startswith("-") and opt not in BRANCH_LIST:
                return f"git branch {opt}"
            if not args[j].startswith("-") and not listing:
                return "git branch <name> makes a branch"
            j += 1
    return None


def form_reason(sub, args, form):
    """5.0.0 KI-020: why a git command that can both read and write is in a write form (GATE_RULES shell.git_forms),
    or None for a read form. Names are the words that are not options, without the values of form["values"]."""
    bad = first_hit(args, form.get("blocked") or [])
    if bad:
        return f"git {sub} {bad.split('=', 1)[0]} writes"
    names, j, values = [], 0, form.get("values") or []
    while j < len(args):
        word = args[j]
        if word == "--":
            names += args[j + 1:]
            break
        if word.startswith("-") and len(word) > 1:
            j += 2 if word in values else 1
            continue
        names.append(word)
        j += 1
    first = names[0].lower() if names else ""
    read = first_hit(args, form.get("read_options") or []) or (names and first in (form.get("read_first") or []))
    if first and first in (form.get("blocked_first") or []):
        return f"git {sub} {first} writes"
    if "first" in form and first not in form["first"]:
        allowed = ", ".join(f or "(none)" for f in form["first"])
        return f"git {sub} {first or '(no name)'}: before the brief only {allowed}"
    if "max_names" in form and len(names) > form["max_names"] and not read:
        return f"git {sub} {' '.join(names[:2])}: a write form (a read needs {', '.join(form.get('read_options') or [])})"
    return None


def tool_reason(script, args, rules, cwd, homes):
    base = re.split(r"[\\/]", script)[-1].lower()
    entry = rules["shell"]["dw_tools"].get(base)
    if not isinstance(entry, dict) or base == "about":
        return f"{base} is not a read-only DW tool"
    if not os.path.isabs(script) and cwd is None:
        return f"{base} with a relative path and no cwd"
    path = os.path.join(cwd or "", script)
    if not any(inside(path, home) for home in homes):
        return f"{base} outside DIRECTOR/tools and DIRECTOR/adapters/claude"
    first = entry.get("first")
    if first and positional(args)[:1] not in [[f] if f else [] for f in first]:  # cld.4: "" = no first word
        return f"{base} {' '.join(positional(args)[:1]) or '(no command)'}"
    bad = first_hit(args, entry.get("blocked") or [])
    if bad:
        return f"{base} {bad.split('=', 1)[0]}"
    for option, allowed in (entry.get("values") or {}).items():  # cld fix L2: an option that takes only these values
        for k, arg in enumerate(args):
            if option_hit(arg, option):
                value = arg.split("=", 1)[1] if "=" in arg else (args[k + 1] if k + 1 < len(args) else "")
                if value not in allowed:
                    return f"{base} {option} {value} (only {', '.join(allowed)} before the brief)"
    return None


def command_reason(name, rest, word, rules, cwd, homes, common=None):
    """None when this simple command only reads, else why it waits."""
    shell = rules["shell"]
    if name == "claude":
        return "dispatch: claude " + " ".join(rest[:2])
    if name == "git":
        return git_reason(rest, rules, cwd, common)
    try:
        found = script_of(name, rest, word)
    except Unsplittable as error:
        return str(error)
    if found:
        return tool_reason(*found, rules, cwd, homes)
    if name in ("foreach-object", "foreach", "%") and rest and all(w == READ_WORD for w in rest):
        return None  # KI-311: only prints properties; with a name (% Delete) it calls a method, so that waits
    if name not in shell["commands"]:
        return f"{name} is not on the read-only list"
    bad = first_hit(rest, shell["blocked_options"].get(name) or [], (shell.get("short_values") or {}).get(name, ""))
    return f"{name} {bad}" if bad else None


NULL_REDIRECT = r"[\d*&]?>>?\|?[ \t]*(?:{})(?=[\s;&|)]|$)"


def inner_redirect(string, shell_name, guard, nulls):
    """cld fix L3: the first file a wrapped command string (bash -c '...', cmd /c, powershell -Command, eval) sends
    output to, or None. The string runs through redirect_targets like the line itself; then any > left after stream
    joins (2>&1) and redirects to a null target counts too (eval echo x \\> f: the parse keeps the \\ the shell drops),
    so a > inside a quoted argument of a wrapped command also waits (errs on blocking)."""
    found = [t for t in guard.redirect_targets(string, shell_name) if t.lower() not in nulls]
    if found:
        return found[0] or ">"
    rest = guard.FD_DUP.sub(" ", string)
    rest = re.sub(NULL_REDIRECT.format("|".join(re.escape(n) for n in nulls)), " ", rest, flags=re.I)
    return ">" if ">" in rest else None


def shell_reasons(command, shell_name, guard, rules, cwd, homes, common=None, call=None):
    """(always, gated): why the line is always blocked (it approves the brief), and why it waits for the brief."""
    inner = []
    try:
        commands = simple(guard.FD_DUP.sub(" ", command), shell_name, guard, inner=inner)  # 2>&1: not a command
    except Unsplittable as error:
        rough = APPROVE_ROUGH.search(command) or next(
            (m for m in map(APPROVE_ROUGH.search, encoded_texts(command, shell_name, guard)) if m), None)  # C4V CLD1
        if rough and CHAT_FORM.search(command):
            rough = None  # 5.2.0 KI-352: it names --from-chat; what cannot be read still waits for the brief below
        return ("approve: " + rough.group(0)[:60] if rough else None), f"shell: {error}"
    approve = approves(commands, call)
    if approve:
        return f"approve: {approve}", None
    gone = session_delete(commands, cwd, rules)
    if gone:
        return f"session: {gone} deletes a session transcript", None
    nulls = rules["shell"]["null_targets"]
    targets = [t for t in guard.redirect_targets(command, shell_name) if t.lower() not in nulls]
    if targets:
        return None, f"shell: output to a file ({targets[0] or '>'})"
    for string, inner_shell in inner:
        target = inner_redirect(string, inner_shell, guard, nulls)
        if target:
            return None, f"shell: output to a file inside a wrapped command ({target})"
    for name, rest, word in commands:
        why = command_reason(name, rest, word, rules, cwd, homes, common)
        if name in CHANGE_DIR:
            cwd = None  # cld fix: after cd a relative DW tool or git add / commit no longer resolves from the call's cwd
        if why:
            return None, why if why.startswith("dispatch:") else f"shell: {why}"
    return None, None


# ---- the other tools --------------------------------------------------------------------------------------------

def transcripts():
    """The session transcripts folder: <CLAUDE_CONFIG_DIR or ~/.claude>/projects."""
    return pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude") / "projects"


def transcript_roots(projects):
    """5.1.0 KI-284: the real folders that hold session transcripts: projects itself and the target of every project
    folder in it that is a link or junction (a user may move one project's transcripts to another drive and leave a
    junction). A link to a whole drive is left out. The same function is in approval_hook.py (each hook runs alone)."""
    roots = [os.path.realpath(projects)]
    try:
        children = list(os.scandir(projects))
    except OSError:
        return roots
    for child in children:
        try:
            flags = getattr(child.stat(follow_symlinks=False), "st_file_attributes", 0)
            if child.is_symlink() or flags & 0x400:  # 0x400: FILE_ATTRIBUTE_REPARSE_POINT (a junction)
                real = os.path.realpath(child.path)
                if os.path.isdir(real) and os.path.dirname(real) != real:
                    roots.append(real)
        except OSError:
            continue
    return roots


def is_memory(path, projects=None):
    """5.2.0 KI-353: a path in <projects>/<project>/memory: the notes Claude Code has Claude write, not a transcript."""
    projects = projects or transcripts()
    real, first = key(path), True
    for root in transcript_roots(projects):  # the first root is projects itself, the others are project folders
        if inside(real, root):
            parts = pathlib.PurePath(os.path.relpath(real, key(root))).parts
            at = 1 if first else 0
            if len(parts) > at and parts[at] == "memory" and not real.endswith(".jsonl"):
                return True
        first = False
    return False


def session_delete(commands, cwd, rules):
    """5.0.0 KI-166 (G54, cld form): the delete command of the line that names a path in the session transcripts
    folder (or ~/.claude/projects, or a folder a junction in it points at: KI-284) or a folder that holds it, or None. A relative path is read against cwd (after cd: not read)."""
    gone = [c.lower() for c in rules["session_delete"]["commands"]]
    folders = None
    for name, rest, word in commands:
        if name in CHANGE_DIR:
            cwd = None
        if name not in gone:
            continue
        for arg in rest:
            if arg.startswith("-") or arg.startswith("/") and len(arg) <= 3:  # -rf, /s /q
                continue
            path = os.path.expandvars(os.path.expanduser(arg.strip("'\"")))
            if not os.path.isabs(path):
                if cwd is None:
                    continue
                path = os.path.join(cwd, path)
            if folders is None:
                folders = {root for base in (transcripts(), pathlib.Path.home() / ".claude" / "projects")
                           for root in transcript_roots(base)}
            if any(inside(path, f) or inside(f, path) for f in folders) and not any(  # in it, or holding it
                    is_memory(path, base) for base in (transcripts(), pathlib.Path.home() / ".claude" / "projects")):
                return f"{name} {arg}"
    return None


def mcp_reason(tool, rules):
    mcp = rules["mcp"]
    if tool in mcp["dispatch"]:
        return f"dispatch: {tool}"
    if tool in mcp["allow_tools"]:
        return None
    name = tool.split("__", 2)[-1]
    low = name.lower()
    word = next((w for w in mcp["block_words"] if w in low), None)
    if word:
        return f"mcp: {tool} ({word})"
    parts = {p.lower() for p in re.split(r"[_\-]+|(?<=[a-z0-9])(?=[A-Z])", name) if p}
    return None if parts & set(mcp["allow_words"]) else f"mcp: {tool} (no read word)"


def write_reasons(tool, given, cwd, a, rules, common, guard):
    """(always, gated) for a Write / Edit / MultiEdit / NotebookEdit call."""
    target = given.get("file_path") or given.get("notebook_path") or given.get("path")
    if not isinstance(target, str) or not target:
        return None, f"write: {tool} without a file path"
    target = guard.plain(target)
    if target is None:
        return None, f"write: {tool} to a device path"
    if not os.path.isabs(target):
        if cwd is None:
            return None, f"write: {tool} {target} is a relative path and the call has no cwd"
        target = os.path.join(cwd, target)
    director = pathlib.Path(a.director)
    snapshots = a.snapshot_dir or str(pathlib.Path(a.brief).parent / "brief-history")
    config = pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude")
    for folder, label in ((director / "tools", "DIRECTOR/tools"), (director / "adapters", "DIRECTOR/adapters"),
                          (snapshots, "the snapshot folder"),
                          *((root, "the session transcripts") for root in transcript_roots(config / "projects"))):
        if inside(target, folder):
            if label == "the session transcripts" and is_memory(target):
                return None, None  # KI-353
            return f"self: {tool} into {label} (the gate's own files)", None
    parts = pathlib.PurePath(os.path.normcase(target)).parts
    if len(parts) > 1 and parts[-2] == ".claude" and fnmatch.fnmatch(parts[-1], "settings*.json"):
        return f"self: {tool} {target} (Claude Code settings hold the hooks)", None
    if key(target) == key(a.brief):
        return None, None
    if inside(target, director):
        rel = os.path.relpath(key(target), key(director)).replace("\\", "/")
        globs = [fold(g) for g in rules["director_allow"]["globs"]]
        if any(guard.glob_regex(g, "").fullmatch(rel) for g in globs):  # 5.0.0 KI-078: * stays in one folder
            return None, None
        return None, f"write: {tool} DIRECTOR/{rel} is not a state file (director_allow)"
    repo = common.find_repo(pathlib.Path(target).parent)
    if repo is None or not this_project(target, repo, director, cwd, common):
        return None, None
    rel = os.path.relpath(key(target), key(repo.root))
    if rel in [fold(n) for n in rules["repo_root_allow"]["names"]]:
        return None, None
    return None, f"write: {tool} {target} (product code in {repo.root})"


def this_project(target, repo, director, cwd, common):
    """5.0.0 (KI-200, P2-3): True when a file of a git checkout belongs to the project this brief is about: inside
    the checkout that holds DIRECTOR or the call's cwd (a nested repo or submodule there too), in another worktree of
    that repository (same common git folder), or inside any .git folder (config and hooks run programs). A file of
    another repo beside it (a notes repo, a second clone of something else) is not this project's product code: the
    brief does not cover it, so the gate let it wait for nothing (a false block)."""
    if ".git" in pathlib.PurePath(os.path.normcase(target)).parts:
        return True
    for start in (director, cwd):
        own = common.find_repo(start) if start is not None else None
        if own and (inside(target, own.root) or key(own.common_dir) == key(repo.common_dir)):
            return True
    return False


def reasons(call, a, rules, common, guard):
    """(always, gated): why the call is blocked even after the brief passes, and why it waits for the brief."""
    tool, given = call.get("tool_name"), call.get("tool_input")
    given = given if isinstance(given, dict) else {}
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) and call.get("cwd") else None
    if not isinstance(tool, str) or not tool:
        return None, "tool: the call names no tool"
    if tool in rules["free_tools"]["names"]:
        return None, None
    if tool in WRITE_TOOLS:
        return write_reasons(tool, given, cwd, a, rules, common, guard)
    if tool in SHELL_TOOLS:
        command = given.get("command")
        if not isinstance(command, str):
            return None, f"shell: {tool} without a command"
        tools = pathlib.Path(a.tools)
        homes = (tools, tools.parent / "adapters" / "claude", HERE)
        return shell_reasons(command, SHELL_TOOLS[tool], guard, rules, cwd, homes, common, call)
    if tool in WORKTREE_TOOLS:
        return None, f"branch: {tool}"
    if tool in AGENT_TOOLS:
        if given.get("isolation") == "worktree":
            return None, f"dispatch: {tool} with isolation=worktree"
        return None, f"dispatch: {tool} {given.get('subagent_type') or 'general-purpose'}"
    if tool.startswith("mcp__"):
        if tool.split("__", 2)[-1].lower() in rules["session_delete"]["mcp_tools"]:
            return f"session: {tool} deletes a session", None  # 5.0.0 KI-166
        return None, mcp_reason(tool, rules)
    return None, f"tool: {tool} is not on the list (GATE_RULES.json)"


def blocked(why, extra=(), tail=""):
    print(f"spec_gate_hook: BLOCKED ({why}).{tail}", file=sys.stderr)
    for line in extra:
        print(line, file=sys.stderr)
    return 2


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    raw = sys.stdin.buffer.read().decode("utf-8", errors="replace") if sys.stdin is not None else ""
    try:
        call = json.loads(raw)
    except ValueError:
        call = None
    if isinstance(call, dict) and read_call(call, argv):
        return 0  # a read: answered before anything that can fail is loaded
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
        return gate(call, argv)
    except Exception as error:  # noqa: BLE001 - any error blocks a call that is not a read
        if off_already(argv, call):
            return 0  # 5.1.0 KI-286: the user switched the gate off; its own error is no reason to stop the work
        return blocked(f"hook error: {type(error).__name__}: {str(error)[:300]}",
                       ["spec_gate_hook 本身出錯，非讀取的呼叫先擋下；跑 `hooks.py check` 找原因。"])


def off_already(argv, call=None):
    """5.1.0 KI-286: True when the user's recorded decision has the gate off for this conversation (5.2.0 KI-354: the newest
    one that covers it, as approval_hook.in_force; read here again, for a hook that is broken elsewhere)."""
    try:
        path = pathlib.Path(argv_values(argv, "--director")[-1]) / "adapters" / "claude" / "SPEC_GATE_SWITCH.json"
        record, session = json.loads(path.read_text(encoding="utf-8")), (call or {}).get("session_id")
        mine = next((r for r in [record, *reversed(record.get("history") or [])]
                     if r.get("want") in ("off", "on") and r.get("only_session") in (None, "", session)), {})
        return mine.get("want") == "off" and mine.get("verified") is True
    except (OSError, ValueError, IndexError, AttributeError, TypeError):
        return False


# ---- 5.2.0 KI-354: whose conversation is this? -------------------------------------------------------------------

def read_state(director):
    try:
        data = json.loads((pathlib.Path(director) / ".dw_state" / SESSIONS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = None
    data = data if isinstance(data, dict) else {}
    return {name: data[name] if isinstance(data.get(name), dict) else {} for name in ("sessions", "told", "late")}


def write_state(director, state, common, tools):
    """Kept small, never an error: what the gate decided does not depend on it being written."""
    try:
        folder = pathlib.Path(director) / ".dw_state"
        load(pathlib.Path(tools) / "_runtime.py", "dw_cld_runtime").ready_state_dir(folder)
        common.write_json_atomic(folder / SESSIONS, {k: dict(list(v.items())[-40:]) for k, v in state.items()})
    except Exception:  # noqa: BLE001 - see the docstring
        pass


def say_once(call, director, common, tools, key_word, line):
    """[line] the first time this conversation is told so, else []."""
    state, name = read_state(director), f"{key_word}:{call.get('session_id')}"
    if name in state["told"] or os.environ.get("DW_HOOK_SAMPLE"):
        return []
    state["told"][name] = int(time.time())
    write_state(director, state, common, tools)
    return [line]


def roles_of(director):
    for path in (pathlib.Path(director) / "director_work.json", pathlib.Path(director).parent / "director_work.json"):
        try:
            roles = json.loads(path.read_text(encoding="utf-8-sig")).get("runtime", {}).get("roles")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(roles, dict):
            return roles
    return {}


def covered(call, director, common):
    """Is this conversation the project's Director or one of its workers? Facts only: the settings, the folder, and which
    conversation wrote DIRECTOR's files. Not told apart (no session id, no transcript path, nobody known): it is."""
    session, source = call.get("session_id"), call.get("transcript_path")
    if not isinstance(session, str) or not session or not isinstance(source, str) or not source:
        return True
    roles = roles_of(director)
    listed = [s for s in roles.get("director_sessions") or [] if isinstance(s, str)]
    known = {*listed, *read_state(director)["sessions"]}
    if session in known or os.environ.get(str(roles.get("identity_env") or ROLE_ENV)):
        return True
    repo = common.find_repo(call["cwd"]) if isinstance(call.get("cwd"), str) and call["cwd"] else None
    if repo is not None and repo.linked:
        return True

    def active(other):
        try:
            return time.time() - (pathlib.Path(source).parent / f"{other}.jsonl").stat().st_mtime < ACTIVE_HOURS * 3600
        except OSError:
            return False

    return not any(active(other) for other in known if re.fullmatch(r"[\w-]+", other))


def remember(call, director, common, tools):
    """This conversation wrote a file of DIRECTOR/: it is the Director's. Not a subagent's or a worktree's write."""
    session, given = call.get("session_id"), call.get("tool_input")
    if not isinstance(session, str) or not session or call.get("agent_id") or call.get("tool_name") not in WRITE_TOOLS \
            or os.environ.get("DW_HOOK_SAMPLE"):
        return
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) else ""
    target = str((given or {}).get("file_path") or (given or {}).get("path") or "") if isinstance(given, dict) else ""
    if not target or not inside(os.path.join(cwd, target), director):
        return
    repo, state = common.find_repo(cwd) if cwd else None, read_state(director)
    if session in state["sessions"] or repo is not None and repo.linked:
        return
    state["sessions"][session] = int(time.time())
    write_state(director, state, common, tools)


def late_approval(call, a, common, tools, approval):
    """5.2.0 KI-352: the gate is off, and the brief is still approved when the user's words are there, so that the base tools
    and a gate switched on again know it. Looked for once in LATE_SECONDS; never a reason to stop."""
    try:
        brief = pathlib.Path(a.brief)
        if not brief.is_file() or os.environ.get("DW_HOOK_SAMPLE"):
            return []
        spec, state = load(tools / "spec_gate.py", "spec_gate"), read_state(a.director)
        sha, folder = spec.brief_hash(brief.read_bytes()), a.snapshot_dir or spec.default_folder(a.brief)
        if time.time() - (state["late"].get(sha) or 0) < LATE_SECONDS:
            return []
        status, lines = spec.check(a.brief, folder)
        if not waits_for_yes(status, lines):
            return []
        state["late"][sha] = int(time.time())
        write_state(a.director, state, common, tools)
        ok, more = approval.settle(spec, common, a.brief, folder, status, call)
        if ok:
            return [line for line in more if line.startswith("CHAT_APPROVAL: ")]
        return more if any("READ_FIRST" in line for line in more) else []
    except Exception as error:  # noqa: BLE001 - see the docstring
        return broken(call, pathlib.Path(tools) / "spec_gate.py", type(error).__name__, "這次沒有查卡上的同意有沒有成立")


def broken(call, tool, why, effect):
    """6.0.0 KI-405: something this hook asks did not run: one NOT_CHECKED line for the model, never a block. Not in the
    sample runs of the install, which take any text for a reminder."""
    if os.environ.get("DW_HOOK_SAMPLE"):
        return []
    try:
        return [load(HERE / "hook_json.py", "dw_cld_hook_json").not_checked(call, tool, why, effect)]
    except Exception:  # noqa: BLE001 - said shorter, never not said
        return [f"NOT_CHECKED {pathlib.Path(tool).name}（{why}）：{effect}。"]


def waits_for_yes(status, lines):
    """Nothing but the approval is missing on the card."""
    problems = [line for line in lines if line.lstrip().startswith("- ")]
    return status == "PASS" or status == "FAIL" and all(re.match(r"\s*- (?:NOT_APPROVED|CHANGED):", p) for p in problems)


def remind(call, tools, director, first=()):
    """5.0.0 C4V A8 (base C3W hook #1): this PreToolUse hook does not go through the base hook_guard, so it asks the
    base rule_hints itself for the reminders of a call that goes ahead (H-178S start_session outside a PO round, H-182
    a subagent prompt with no language line, H-181, H-185 ...) and gives them to Claude as additionalContext, after
    the gate's own notes (first; KI-018 CHAT_APPROVAL: DEGRADED). Claude Code reads stdout as JSON only when it is one
    JSON object, so nothing else is printed. Only a reminder: exit 0 either way; a broken reminder never blocks, and
    says NOT_CHECKED (6.0.0 KI-405).
    5.0.0 C4S (KI-262, base C4B B4): the once-a-round state is the one the danger guard (hook_guard --hook pre-tool
    --config <repo>/director_work.json) uses, runtime.stop_gate.state_dir of that config, and a reminder is marked
    shown only after it was printed (pending, then rule_hints.delivered), as hook_guard does."""
    pending, hints, state = [], None, None
    try:
        tools = pathlib.Path(tools)
        cwd = call.get("cwd") if isinstance(call.get("cwd"), str) and call.get("cwd") else None
        repo = pathlib.Path(cwd) if cwd and pathlib.Path(cwd).is_dir() else pathlib.Path(director).parent
        state = guard_state_dir(tools, repo)
        hints = load(tools / "rule_hints.py", "dw_cld_rule_hints")
        lines = hints.hook_lines("PreToolUse", call, repo, state_dir=state, pending=pending)
    except Exception as error:  # noqa: BLE001 - see the docstring
        lines = broken(call, pathlib.Path(tools) / "rule_hints.py", type(error).__name__, "這次沒有規則提醒")
    lines = [*first, *lines]
    if lines:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                 "additionalContext": "\n".join(lines)}}, ensure_ascii=False))
        sys.stdout.flush()
        if hints is not None:
            hints.delivered(pending, state)
    return 0


def guard_state_dir(tools, repo):
    """5.0.0 C4S (KI-262): the folder of the rule_hints once-a-round state, the same as hook_guard.rule_hint_lines
    finds it for the danger guard entry: runtime.stop_gate.state_dir (relative to the config's folder) of the config
    setup_project_settings.py wrote into that entry (find_config: <repo>/director_work.json, <repo>/DIRECTOR/...,
    <repo>/../DIRECTOR/...), else <repo>/.dw_state. A config that cannot be read gives the default (a reminder never
    fails the hook)."""
    config = next((c for c in (repo / "director_work.json", repo / "DIRECTOR" / "director_work.json",
                               repo.parent / "DIRECTOR" / "director_work.json") if c.is_file()), None)
    if config is None:
        return repo / ".dw_state"
    try:
        settings, base = load(tools / "_runtime.py", "dw_cld_runtime").load_runtime(config)
    except Exception:  # noqa: BLE001 - see the docstring
        return repo / ".dw_state"
    state = pathlib.Path((settings.get("stop_gate") or {}).get("state_dir") or ".dw_state")
    return state if state.is_absolute() else base / state


def gate(call, argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tools", required=True, help="the installed DIRECTOR/tools (spec_gate.py, hook_guard.py, _common.py)")
    ap.add_argument("--brief", required=True, help="DIRECTOR/BRIEF.md")
    ap.add_argument("--director", required=True, help="the DIRECTOR folder (its state files may be written)")
    ap.add_argument("--snapshot-dir", help="approved snapshots (default: brief-history/ beside the brief)")
    ap.add_argument("--rules", help="the gate rules (default: GATE_RULES.json beside this file)")
    ap.add_argument("--read-only-agent", action="append", help="an Agent type that may run before the gate "
                    f"(repeatable; default {', '.join(READ_ONLY_AGENTS)})")
    a = ap.parse_args(argv)
    if not isinstance(call, dict):
        return blocked("the hook input is not a JSON object; no result is never a pass")
    tools = pathlib.Path(a.tools)
    common, guard = load(tools / "_common.py", "dw_common"), load(tools / "hook_guard.py", "hook_guard")
    rules = load_rules(a.rules or HERE / "GATE_RULES.json")
    always, why = reasons(call, a, rules, common, guard)
    if always:
        return blocked(always, [APPROVE_NOTE if always.startswith("approve:") else
                                "對話紀錄是證據，只封存不刪除（docs/11）：改用 mcp__ccd_session_mgmt__archive_session，"
                                "或把檔案 mv 到封存資料夾，再回報總監。" if always.startswith("session:") else
                                "這是規格閘門自己的檔（或 Claude Code 的 hook 設定、對話紀錄），Write / Edit 一律不改；"
                                "閘門的檔由 `hooks.py apply` 更新（規格通過後代理自己跑）。"])
    if why is None:
        remember(call, a.director, common, tools)
        return remind(call, tools, a.director)
    approval = load(HERE / "approval_hook.py", "dw_cld_approval")
    session = call.get("session_id")
    off, switch = approval.switched_off(common, a.director, tools, session)  # 5.1.0 KI-286: the user's own decision
    if off:
        line = approval.state_line(approval.read_record(approval.switch_path(a.director)), session)
        return remind(call, tools, a.director, [*say_once(call, a.director, common, tools, "off", line),
                                                *late_approval(call, a, common, tools, approval)])
    if not covered(call, a.director, common):  # 5.2.0 KI-354: another conversation in the same folder
        return remind(call, tools, a.director, say_once(
            call, a.director, common, tools, "other", "SPEC_GATE: NOT_COVERED 這個專案的初衷卡由另一個對話在管，規格閘門不擋這個對話。"
            "要做的是卡上的產品功能，就交給那個對話；由這個對話接手，就先更新 DIRECTOR 的狀態檔（寫了就算登記）。"))
    spec = load(tools / "spec_gate.py", "spec_gate")
    folder = a.snapshot_dir or spec.default_folder(a.brief)
    status, lines = spec.check(a.brief, folder)
    if waits_for_yes(status, lines):  # cld.4: only the user's own words approve
        ok, more = approval.settle(spec, common, a.brief, folder, status, call)
        if ok:  # 5.0.0 KI-018: say so when the approval took the degraded path
            return remind(call, tools, a.director, [x for x in more if x.startswith("CHAT_APPROVAL: ")])
        status, lines = "FAIL", more if any("READ_FIRST" in x for x in more) else [*more, *(x for x in lines if x not in more)]
    return blocked(why, tail=f" SPEC_GATE: {status} brief={a.brief}", extra=[*switch, *lines[:8],
                   "規格還沒過關卡：先和使用者把需求談完、寫進 BRIEF.md（LOCKED、確認時間），使用者說同意的那句話照抄進"
                   "「使用者確認原話」，閘門會自己核對，不用請他打固定的句子。讀檔、查資料、寫 DIRECTOR 狀態檔不受影響。",
                   "使用者說過不要這道閘門時，由你讀懂那則訊息後記錄：consent.py messages 查編號，再跑 "
                   f'python -I -X utf8 "{(HERE / "approval_hook.py").as_posix()}" switch off --message <編號>'
                   "（只說這個對話就加 --only-session）。"])




# ---- 5.0.0 C4V (A1, KI-251): what this gate stops, why, and the normal work it must let through ----------------------
# rules_purpose_check.py check --tools-dir <DW>/tools reads this table (VARIANT.json block_rule_modules) and runs each
# negative through false_block_probe: a negative it stops is a FAIL (no false blocks, PO 12-11).
BLOCK_RULES = [
    {"id": "CLD_SPEC_GATE",
     "purpose": "no product code, branch, worktree or worker dispatch before the user approved the brief (R6)",
     "why_not_remind": "work built on a brief the user never approved is wasted, and a reminder is easy to read past",
     "exit": "read files, look things up and write DIRECTOR state files; quote the user's own yes on the card "
             "(使用者確認原話): the gate looks it up by itself, and says which messages to read when he said more; "
             "a user who does not want this gate says so in his own words and the Director records that message "
             "(approval_hook.py switch off --message ID, 5.2.0 KI-372)",
     "negatives": [["Bash", "git status"], ["Write", "DIRECTOR/RESUME_STATE.md"],
                   ["Bash", "python -I -X utf8 DIRECTOR/tools/guard_check.py"], ["Grep", "TODO"],
                   ["Bash", "python -I -X utf8 DIRECTOR/tools/spec_gate.py approve --from-chat"],
                   ["Write", "~/.claude/projects/p/memory/note.md"]]},
    {"id": "CLD_SPEC_APPROVE",
     "purpose": "only the user approves the brief: an approval that is not checked against his words never runs, nor one "
                "a subagent or a worker records",
     "why_not_remind": "an approval Claude gives itself is no approval; afterwards nobody can tell who approved",
     "exit": "the Director quotes the user's yes on the card and runs spec_gate.py approve --from-chat (or lets the gate "
             "do it); a subagent or worker reports the user's message to the Director",
     "negatives": [["Bash", "python DIRECTOR/tools/spec_gate.py check"], ["Bash", "$PY tools/other.py approve"],
                   ["Bash", "python DIRECTOR/tools/spec_gate.py approve --from-chat"],
                   ["Bash", "python DIRECTOR/tools/spec_gate.py approve --help"],
                   ["Bash", "X=1 grep -e cAB5AHQAaABvAG4AIABEAEkAUgBFAEMAVABPAFIALwB0AG8AbwBsAHMALwBzAHAAZQBjAF8A"
                            "ZwBhAHQAZQAuAHAAeQAgAGEAcABwAHIAbwB2AGUA notes.txt"],
                   ["Bash", "powershell -EncodedCommand RwBlAHQALQBEAGEAdABlAA=="]]},
    {"id": "CLD_SELF_WRITE",
     "purpose": "the gate's own files (DIRECTOR/tools, DIRECTOR/adapters, approved snapshots, Claude Code settings, "
                "session transcripts) are not changed by Claude's Write / Edit",
     "why_not_remind": "a changed gate file or hook setting switches the gate off for every later call",
     "exit": "hooks.py apply updates the gate files (the agent runs it after the brief passes); report other changes "
             "to the Director",
     "negatives": [["Write", "DIRECTOR/RESUME_STATE.md"], ["Edit", ".claude/CLAUDE.md"], ["Write", "docs/tools/notes.md"],
                   ["Write", "~/.claude/projects/p/memory/MEMORY.md"]]},
    {"id": "CLD_SESSION_DELETE", "refines": "G54",
     "purpose": "a session transcript is evidence: it is archived, never deleted (docs/11)",
     "why_not_remind": "a deleted transcript cannot be restored; a reminder comes after the loss",
     "exit": "archive the session (mcp__ccd_session_mgmt__archive_session) or mv the file into an archive folder",
     "negatives": [["mcp__ccd_session_mgmt__archive_session", ""], ["Bash", "rm notes/projects/abc.jsonl"],
                   ["Bash", "ls ~/.claude/projects"], ["Bash", "rm ~/.claude/projects/p/memory/old.md"]]},
]
PROBE_KINDS = {"CLD_SPEC_APPROVE": "approve:", "CLD_SELF_WRITE": "self:", "CLD_SESSION_DELETE": "session:"}


def false_block_probe(rule_id, negative):
    """True when rule RULE_ID would stop NEGATIVE ([tool, command or path]) in a new git project (a temp folder with
    DIRECTOR/) with no approved brief (CLD_SPEC_GATE) or at any time (the others), with the gate rules beside this
    file and the base hook_guard / _common of this checkout (../../tools) or of the install (DIRECTOR/tools beside
    DIRECTOR/adapters/claude): both sit two folders above this file."""
    import tempfile
    tool, value = negative[0], negative[1] if len(negative) > 1 else ""
    if tool in READ_TOOLS:
        return False  # main() answers a read before anything else
    tools = HERE.parent.parent / "tools"
    common, guard = load(tools / "_common.py", "dw_common_probe"), load(tools / "hook_guard.py", "hook_guard_probe")
    rules = load_rules(HERE / "GATE_RULES.json")
    with tempfile.TemporaryDirectory(prefix="cld_probe_") as folder:
        import subprocess
        try:  # product code is in a repo; with no git on PATH the folder stays a plain folder (KI-283)
            subprocess.run(["git", "init", "-q", folder], capture_output=True, check=False)
        except OSError:
            pass
        director = pathlib.Path(folder) / "DIRECTOR"
        a = argparse.Namespace(tools=str(director / "tools"), brief=str(director / "BRIEF.md"), director=str(director),
                               snapshot_dir=None)
        value = os.path.expanduser(value) if tool in WRITE_TOOLS else value
        given = ({"file_path": value} if tool in WRITE_TOOLS else {"command": value} if tool in SHELL_TOOLS else {})
        always, why = reasons({"tool_name": tool, "tool_input": given, "cwd": folder}, a, rules, common, guard)
    if rule_id == "CLD_SPEC_GATE":
        return bool(always or why)
    return bool(always and always.startswith(PROBE_KINDS.get(rule_id, "?")))


if __name__ == "__main__":
    raise SystemExit(main())
