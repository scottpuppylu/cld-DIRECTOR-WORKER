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

Always blocked, also after the brief passes, with the gate off and in every conversation: a message to a `local_...`
conversation number that does not say it may wait (6.0.0 KI-424, sent_mail.py): it is read when that conversation's whole turn
is over, and the sender thinks the work has started. An approval nothing checks against the user's words: `spec_gate.py approve`
without --from-chat (approve anywhere in the arguments) or with a --reader or a --transcript outside the transcripts
folder, `gate_check.py --snapshot` (also --snap, --sn, --snaps=DIR; 5.0.0: also with a variable as the runner,
`$PY spec_gate.py approve`, and inside a powershell -EncodedCommand), and any approval, or approval_hook.py switch, by a
subagent or a worker (6.0.0 KI-352 / KI-372: the Director reads the user's words and records them). approval_hook.py switch
off is blocked too, unless the Director runs it alone on its line, for this conversation only, and the user's words for it are
in the transcript (approval_hook.consented_off): the gate off is less protection, so Claude never decides it.
`approve --from-chat`, its --help and approval_hook.py switch on / status from the main conversation run, also before the
brief passes. Also deleting a
session (a delete_session-type MCP tool, or rm / del / Remove-Item... of a path in the
session transcripts folder; 5.0.0 KI-166, GATE_RULES.json session_delete; archive instead), and Write / Edit into DIRECTOR/tools, DIRECTOR/adapters, the snapshot folder, a .claude/settings*.json or
the session transcripts (<CLAUDE_CONFIG_DIR or ~/.claude>/projects; 6.0.0 KI-353: a project's memory/ folder there holds
Claude's own notes and is written freely).

cld.4 / 6.0.0 (KI-372): the user approves in the chat, in his own words. On a gated call approval_hook.settle looks for the
words the card quotes (使用者確認原話) in a line a person sent in this conversation and writes the approval; when he said more than
that, the block shows it (READ_FIRST) and the one command that records it. A snapshot with no such record does not open the
gate. While the user has the gate switched off, the approval is still written when the facts are there (KI-352).

6.0.0 (KI-354): the gate is for the conversations of this project's Director and workers. One is known by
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
import ast
import fnmatch
import importlib.util
import json
import os
import pathlib
import re
import sys
import textwrap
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
SWITCH_OFF = "only the user switches the gate off"
ROLE_ENV = "DW_SESSION_ROLE"
SESSIONS, ACTIVE_HOURS = "gate_sessions.json", 24  # 6.0.0 KI-354
LATE_SECONDS = 600  # 6.0.0 KI-352: gate off: how often the approval is looked for again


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
APPROVE_ROUGH = re.compile(r"spec_gate(?:\.py)?\W[^\n]*\bapprove\b|approval_hook|"
                           r"gate_check(?:\.py)?\W[^\n]*--sn(?:a(?:p(?:s(?:h(?:o(?:t)?)?)?)?)?)?(?![\w-])", re.I)


APPROVE_SCRIPTS = ("spec_gate.py", "gate_check.py", "approval_hook.py")
# 5.0.0 (batch 2 ruling 6): a variable in command-name position (`$PY`, `"$X"`); the script after it is still visible
VAR_HEAD = re.compile(r'^"?\$\w')


# 6.0.0 KI-417: what starts a program from code. In a language this hook does not parse, code that has none of these runs none.
RUNS_ONE = re.compile(r"\b(?:exec\w*|spawn\w*|system|popen|run_path|run_module)\s*\(|`", re.I)
PY_RUNS = re.compile(r"subprocess\.(?:run|call|check_call|check_output|Popen|getoutput|getstatusoutput)"
                     r"|os\.(?:system|popen|startfile|exec\w+|spawn\w+|posix_spawnp?)|runpy\.run_(?:path|module)")


def really_run(command, shell_name, guard, depth=0):
    """6.0.0 KI-417: (name, args) of every command this line runs: beside VAR=x or env, in a wrapper (nohup, uv run), a nested
    shell, $(...), -EncodedCommand, a here-document or an echo that a shell or Python reads, and what Python code of the
    line starts. A name that only stands in text is not here: a report in a here-document, a search word, a comment, a
    commit message. Before, a line cld could not split was searched for the names, so each of those was "an approve"."""
    if depth > 8:
        return
    line = guard.FD_DUP.sub(" ", command)
    said = lambda w: next((str(a) for a in guard.word_alts(w) if a), str(w))  # noqa: E731 - $S set before on the line
    for name, rest in guard.simple_commands(line, shell_name):
        if name in ("start-process", "saps"):  # Start-Process python -ArgumentList 'a.py','approve'
            given = [w for a in rest if not str(a).startswith("-") for w in re.split(r"[,\s]+", str(a)) if w]
            name, rest = (guard.command_name(given[0]), given[1:]) if given else (name, rest)
        kind, words = guard.interpreter(name, rest)
        found = getattr(rest, "piped", ())  # find -name spec_gate.py -exec python {} approve
        if found and "{}" in words:
            words = [w for a in words for w in (found if a == "{}" else (a,))]
        yield ("python", [said(w) for w in words]) if kind == "py" else (name, [said(w) for w in rest])
        if kind:
            for code in guard.inline_code(kind, words)[1]:
                yield from code_runs(said(code), kind, guard, depth)
    for text in guard.encoded_commands(line, shell_name):
        yield from really_run(text, "powershell", guard, depth + 1)
    for text, bodies in guard.line_segments(command, shell_name):
        parts = list(guard.simple_commands(guard.strip_heredocs(text) if shell_name == "bash" else text, shell_name))
        for at, (name, rest) in enumerate(parts):
            kind, words = guard.interpreter(name, rest)
            to_shell = name in guard.SHELL_NAMES and all(
                w.startswith("<<") or w.startswith("-") and not re.fullmatch(r"-[a-z]*c[a-z]*", w) for w in rest)
            if not to_shell and not (kind and guard.inline_code(kind, words)[0] == "stdin"):
                continue
            for body in [*map(str, bodies), *(said(w) for _, before in parts[:at] for w in before)]:  # echo TEXT | bash
                yield from really_run(body, "bash", guard, depth + 1) if to_shell else code_runs(body, kind, guard, depth)


def code_runs(code, kind, guard, depth):
    """6.0.0 KI-417: (name, args) of every program that code written in the line starts. Python is read as Python: the literal
    words given to subprocess / os / runpy, and main() of a gate module it imports. Other languages, and Python this
    interpreter cannot read: the names count only beside a call that starts a program."""
    try:
        tree = ast.parse(textwrap.dedent(code)) if kind == "py" else None
    except (SyntaxError, ValueError):
        tree = None
    if tree is None:
        found = APPROVE_ROUGH.search(code) if RUNS_ONE.search(code) or kind == "py" and "subprocess" in code else None
        if found:
            yield "python", ["spec_gate.py", "approve", found.group(0)[:40]]
        return
    nodes = list(ast.walk(tree))
    names = {(a.asname or a.name.split(".")[0]): a.name for n in nodes if isinstance(n, ast.Import) for a in n.names}
    names.update({a.asname or a.name: f"{n.module}.{a.name}" for n in nodes if isinstance(n, ast.ImportFrom) for a in n.names})
    given = {}
    for n in sorted((n for n in nodes if isinstance(n, (ast.Assign, ast.AugAssign))), key=lambda n: (n.lineno, n.col_offset)):
        for target in n.targets if isinstance(n, ast.Assign) else (n.target,):
            known = given.setdefault(dotted(target, names), [])
            known[:] = [*(known if isinstance(n, ast.AugAssign) else ()), n.value]

    def words(node, deep=0):
        """The literal words of an expression; what is only known at run time is one word, "?"."""
        if deep > 12:
            return ["?"]
        if isinstance(node, ast.Constant):
            return [str(node.value)]
        if isinstance(node, (ast.List, ast.Tuple)):
            return [w for e in node.elts for w in words(e, deep + 1)]
        if isinstance(node, ast.Starred):
            return words(node.value, deep + 1)
        if isinstance(node, ast.BinOp):
            left, right = words(node.left, deep + 1), words(node.right, deep + 1)
            sep = "/" if isinstance(node.op, ast.Div) else ""
            both = isinstance(node.left, (ast.List, ast.Tuple)) or isinstance(node.right, (ast.List, ast.Tuple))
            return left + right if both else [sep.join([" ".join(left), " ".join(right)])]
        if isinstance(node, ast.JoinedStr):
            return ["".join(" ".join(words(v, deep + 1)) for v in node.values)]
        if isinstance(node, ast.FormattedValue):
            return words(node.value, deep + 1)
        name = dotted(node, names)
        if name in given:
            return [w for value in given[name] for w in words(value, deep + 1)]
        if isinstance(node, ast.Call):  # str(P), Path("a"), "python x.py".split()
            inner = [w for a in node.args for w in words(a, deep + 1)]
            if isinstance(node.func, ast.Attribute) and node.func.attr == "split":
                return " ".join(words(node.func.value, deep + 1)).split()
            return inner or ["?"]
        return ["?"]

    argv = [w for value in given.get("sys.argv", []) for w in words(value)][1:]
    for n in nodes:
        if not isinstance(n, ast.Call):
            continue
        name = dotted(n.func, names)
        name = dotted(given[name][-1], names) if name in given else name
        got = [w for a in n.args for w in words(a)] + [w for k in n.keywords if k.arg == "args" for w in words(k.value)]
        module, _, called = name.rpartition(".")
        if f"{module.rpartition('.')[2]}.py" in APPROVE_SCRIPTS and (called == "main" or any(k.arg == "approve" for k in n.keywords)):
            yield "python", [f"{module.rpartition('.')[2]}.py", *(got if called == "main" and got else argv),
                             *(["approve"] if called != "main" else [])]
        elif name in ("exec", "eval") and got:
            yield from code_runs(got[0], kind, guard, depth + 1) if depth < 8 else ()
        elif PY_RUNS.fullmatch(name) and got:
            if name.startswith("runpy."):
                yield "python", [got[0] if got[0].endswith(".py") else f"{got[0]}.py", *argv]
            elif len(got) == 1 or " " in got[0].strip():
                yield from really_run(got[0], "bash", guard, depth + 1)
            else:
                yield ("$python" if got[0] == "?" else guard.command_name(got[0])), got[1:]


def dotted(node, names):
    """subprocess.run for a name in code, with what the imports call it put back; "" for anything else."""
    if isinstance(node, ast.Name):
        return names.get(node.id, node.id)
    if isinstance(node, ast.Attribute):
        head = dotted(node.value, names)
        return f"{head}.{node.attr}" if head else ""
    return ""


# 6.0.0 KI-417: commands that only show, search or store the words they are given, so a name in their words is text. A
# command that is not here may run its words: the whole line is then searched for the names, as before 6.0.0.
TEXT_COMMANDS = frozenset("""cat ls echo printf grep egrep fgrep rg head tail wc cut tr uniq nl diff date pwd cd mkdir sleep true false tee
 for done fi select-string sls get-content gc write-output write-host get-date get-childitem out-null out-string set-content
 add-content out-file""".split())
GIT_TEXT = frozenset("log show diff status grep blame add commit rev-parse ls-files".split())
TEXT_FILES = (".md", ".txt", ".log", ".rst", ".csv")
PY_MODULES = frozenset("os sys re json pathlib io datetime collections textwrap subprocess csv hashlib time itertools math".split())
PY_NAMES = frozenset("""print open len str repr sorted range min max sum enumerate zip int float dict list set tuple isinstance any all
 Path""".split())
PY_ATTRS = frozenset("""write writelines read readline readlines read_text write_text read_bytes write_bytes open close mkdir exists is_file is_dir
 glob rglob iterdir relative_to resolve replace split rsplit join strip lstrip rstrip splitlines format encode decode append extend
 insert startswith endswith get items keys values count index find search match sub findall finditer group start end dumps loads
 dump load lower upper Path StringIO argv stdout stderr stdin path name stem suffix parent parents datetime now today isoformat
 strftime dirname basename abspath getcwd returncode DEVNULL PIPE STDOUT""".split())
PY_CALL_OPTIONS = {"capture_output", "text", "check", "encoding", "errors", "cwd", "stdout", "stderr", "timeout"}


def no_comments(command):
    """(the Bash line without its comments, {placeholder: text} of each "$(cat <<'WORD' ... WORD)" in it), or None when it
    cannot be told for sure. The base leaves a comment in the words, and a ' in one would hide the next lines."""
    held = {}

    def hold(found):
        held[f"HELD_{len(held)}_"] = found.group(2)
        return f'"HELD_{len(held) - 1}_"'
    command = re.sub(r"\"\$\(cat <<'(\w+)'\n(.*?)\n\1\n\)\"", hold, command, flags=re.S)
    out, quote, pending, i = [], None, [], 0
    while i < len(command):
        c = command[i]
        if quote:
            if quote == '"' and (c == "`" or command.startswith("$(", i)):
                return None
            step = 2 if quote == '"' and c == "\\" else 1
            quote = None if c == quote and step == 1 else quote
        elif c == "#" and (i == 0 or command[i - 1] in " \t\n;&|()"):
            i = command.find("\n", i)
            if i < 0:
                break
            continue
        elif command.startswith("<<", i) and not command.startswith("<<<", i):
            word = re.compile(r"<<(-?)[ \t]*(['\"]?)([\w.-]+)\2").match(command, i)
            if not word:
                return None
            pending.append(word.group(3))
            step = word.end() - i
        elif c == "\n" and pending:
            end = i
            for word in pending:
                close = re.compile(rf"\n[ \t]*{re.escape(word)}(?=\n|$)").search(command, end)
                if not close:
                    return None
                end = close.end()
            pending, step = [], end - i
        else:
            step = 3 if command.startswith("<<<", i) else 2 if c == "\\" else 1
            quote = c if c in "'\"" else None
        out.append(command[i:i + step])
        i += step
    return None if quote or pending else ("".join(out), held)


def only_text(name, args, line):
    """Whether this command only shows, searches or stores its words (`$GIT grep X` too, when the line does not set GIT)."""
    args = [str(a) for a in args]
    if name.startswith("$") and args[:1] and args[0] in GIT_TEXT and not re.search(rf"\b{re.escape(name[1:])}\W*=", line, re.I):
        name = "git"
    if name == "git":
        while args[:1] and args[0].startswith("-"):
            if args[0] == "--no-pager":
                args = args[1:]
            elif args[0] == "-C" or args[0] == "-c" and GIT_IDENTITY.match(args[1] if len(args) > 1 else ""):
                args = args[2:]
            else:
                return False
        return bool(args) and args[0] in GIT_TEXT and not first_hit(args, ("--open-files-in-pager", "--output", "--ext-diff")) \
            and not any(a.startswith("-O") for a in args)
    if name == "printf" and args[:1] and args[0].startswith("-") or name == "rg" and any(a.startswith("--") and a != "--" for a in args):
        return False
    return name in TEXT_COMMANDS


def harmless_python(code):
    """Whether Python code only reads, builds and stores text: every module, name and method in it is on the lists above, and
    a program it starts is an only_text one written out word by word. Second: whether all files it names are text files."""
    try:
        nodes = list(ast.walk(ast.parse(textwrap.dedent(code))))
    except (SyntaxError, ValueError):
        return False, False
    known, files, bound = set(), True, set()
    for n in nodes:
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            bound.add(n.id)
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            if isinstance(n, ast.Import) and any(a.name not in PY_MODULES or a.asname for a in n.names):
                return False, False
            if isinstance(n, ast.ImportFrom) and (n.module not in PY_MODULES or any(
                    a.asname or a.name not in PY_ATTRS for a in n.names)):
                return False, False
    for n in nodes:
        if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            return False, False
        if not isinstance(n, ast.Call):
            continue
        name = dotted(n.func, {})
        if name in ("open", "Path", "pathlib.Path"):
            files = files and bool(n.args) and isinstance(n.args[0], ast.Constant) and str(n.args[0].value).endswith(TEXT_FILES)
        if name in ("subprocess.run", "subprocess.check_output", "subprocess.call"):
            words = [e.value if isinstance(e, ast.Constant) else None for e in getattr(n.args[0], "elts", [])] if len(n.args) == 1 else []
            if not words or not all(isinstance(w, str) for w in words) or any(k.arg not in PY_CALL_OPTIONS for k in n.keywords) \
                    or not only_text(words[0], words[1:], ""):
                return False, False
            known.add(id(n.func))
        elif isinstance(n.func, ast.Name) and n.func.id not in PY_NAMES or not isinstance(n.func, (ast.Name, ast.Attribute)):
            return False, False
    for n in nodes:
        if isinstance(n, ast.Attribute) and id(n) not in known and n.attr not in PY_ATTRS:
            return False, False
        if isinstance(n, ast.Name) and n.id not in PY_NAMES | PY_MODULES | bound and not n.id == "__file__":
            return False, False
    return not bound & (PY_NAMES | PY_MODULES), files


def not_text(command, shell_name, guard, depth=0):
    """The part of a line in which a name may stand for something that is run: the line without what is proved to be text
    only. Not proved is the whole line, so nothing found before 6.0.0 is missed (KI-417: the first form of this looked for
    what runs, and 34 of 52 odd ways to run the approve passed it)."""
    try:
        line, held = no_comments(command) if shell_name == "bash" else (command, {})
        parts, scripts, written, unsure = [], [], [], False
        for text, bodies in guard.line_segments(line, shell_name):
            shown = text
            for body in bodies if shell_name == "powershell" else ():
                shown = shown.replace(str(body), "")
            commands = [(n, [str(a) for a in rest], rest) for n, rest in guard.simple_commands(text, shell_name)]
            whole = " ".join([text, *map(str, bodies), *(t for k, t in held.items() if k in text)])
            if re.search(r"[<>]\(|\(\s*\)", shown) or shell_name == "powershell" and re.search(r"[({]|::", shown):
                return command
            targets = [t for t in guard.redirect_targets(text, shell_name) if t.lower() not in ("/dev/null", "$null")]
            for name, args, _ in commands:
                if name in ("tee", "set-content", "add-content", "out-file"):
                    known = ("-a", "-path", "-literalpath", "-filepath", "-value", "-encoding", "-append", "-force", "-nonewline")
                    if any(a.startswith("-") and a.lower() not in known for a in args):
                        return command
                    named = [args[i + 1] for i, a in enumerate(args[:-1]) if a.lower() in ("-path", "-literalpath", "-filepath")]
                    words = [a for a in args if not a.startswith("-")]
                    targets += (words or [""]) if name == "tee" else named or words[:1] or [""]
            for i, target in enumerate(targets):
                given = re.findall(rf"(?<![\w$]){re.escape(target[1:])}=([^\s;&|'\"$]+)", line) if re.fullmatch(r"\$\w+", target) else ()
                targets[i] = given[0] if len(given) == 1 else target
            if any("$" in t or not t.endswith(TEXT_FILES) for t in targets):
                return command
            written += [re.split(r"[\\/]", t)[-1] for t in targets]
            if not commands:
                parts.append(whole)  # NAME=value: kept, and searched
                continue
            if all(only_text(n, a, line) for n, a, _ in commands):
                unsure = unsure or any("commit" in a for n, a, _ in commands)
                continue
            name, args, rest = commands[0]
            kind, words = guard.interpreter(name, rest)
            inner = guard.string_run(name, rest)
            code = [(k, guard.inline_code(k, w)) for k, w in (guard.interpreter(n, r) for n, _, r in commands) if k == "py"]
            if inner and depth < 4 and len(args) == 2 and inner[1] in ("bash", "powershell") \
                    and not re.search(r"[|<>]", shown.replace(inner[0], "")) and not not_text(*inner, guard, depth + 1).strip():
                continue
            if len(code) == 1 and code[0][1][0] and all(k == "python" or only_text(k, a, line) for k, a, _ in commands):
                how, given = code[0][1][:2]
                given = [str(g) for g in given] if how == "code" else [str(b) for b in bodies]
                fine, files = harmless_python(given[0]) if len(given) == 1 else (False, False)
                if not fine:
                    return command
                written.append(given[0])
                unsure = unsure or not files and "file"
                continue
            script = str(words[0]) if kind and words else args[0] if name in guard.SHELL_NAMES and args else ""
            if name in ("pwsh", "powershell") and len(args) == 2 and args[0].lower() == "-file":
                script = args[1]
            if len(commands) != 1 or bodies or not re.fullmatch(r"[\w./\\:$-]+\.(?:py|sh|ps1)", script) or re.search(r"[*?\[]|[<|]", shown):
                return command
            if re.split(r"[\\/]", script)[-1].lower() in APPROVE_SCRIPTS and "$" not in text and approves([(name, rest, name)], {}) is None:
                continue  # approval_hook.py status, spec_gate.py check: named, read and no approve
            parts.append(whole)
            scripts += [re.split(r"[\\/]", str(a))[-1] for a in words or args if re.search(r"\w", str(a)) and str(a)[0] != "-"]
        files = unsure == "file"
        if files and (scripts or "commit" in line) or any("$" in s or s and any(s in w for w in written) for s in scripts):
            return command
        return " ".join(parts)
    except Exception:  # noqa: BLE001 - what cannot be read is not proved
        return command


def line_approves(command, shell_name, guard, call, rough):
    """approves() for everything the line really runs. rough: a line cld cannot split is also searched for the names, but
    for what is proved to be text (not_text), so a report that names the gate is written and an approve in a form
    really_run does not know stays blocked. A line the base cannot read at all is searched too."""
    try:
        hit = approves([(name, rest, name) for name, rest in really_run(command, shell_name, guard)], call)
        texts = list(guard.encoded_commands(command, shell_name)) if rough else ()
    except Exception:  # noqa: BLE001 - see the docstring
        hit, rough, texts = None, True, ()
    if hit or not rough:
        return hit
    for text, shell in ((command, shell_name), *((t, "powershell") for t in texts)):
        found = APPROVE_ROUGH.search(not_text(text, shell, guard).replace("\\\n", " "))
        if found:
            return f"{found.group(0)[:60]} (this line cannot be read; run the approve on a line of its own)"
    return None


def not_director(call):
    """Why this call is not the Director's own (6.0.0 KI-372: who records the user's words), or None."""
    call = call if isinstance(call, dict) else {}
    if call.get("agent_id"):
        return "a subagent"
    role = os.environ.get(ROLE_ENV)
    return f"{ROLE_ENV}={role}" if role and role != "director" else None


def chat_approval(args, call):
    """None when `spec_gate.py approve ARGS` checks the user's words itself (6.0.0 KI-352), else why it may not run."""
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
    user's words, or None. 6.0.0 KI-352: approve --from-chat, --help and approval_hook.py
    switch on / status are no such command; switch off is (gate() then asks for the user's words: own_switch_off).
    cld fix L1: `approve` counts anywhere in the arguments (spec_gate.py --brief B approve), --snapshot also as a
    prefix (--snap, --snaps=DIR)."""
    for name, rest, word in commands:
        # 5.0.0 ruling 6: `$PY DIRECTOR/tools/spec_gate.py approve`; 6.0.0 KI-417: only where Python has its script, so
        # `$GIT grep approval_hook.py` is a search
        python = "python" if VAR_HEAD.match(word) else name
        if python != name and rest and PYTHON.fullmatch(re.split(r"[\\/]", rest[0].lower())[-1].replace(".exe", "")):
            rest = rest[1:]  # $RUN python spec_gate.py approve
        try:
            found = script_of(python, rest, word)
        except Unsplittable:
            at = rest.index("-m") + 1 if "-m" in rest else len(rest)
            found = (f"{rest[at]}.py", rest[at + 1:]) if at < len(rest) else None
        if not found:
            continue
        script, args = found
        base = re.split(r"[\\/]", script)[-1].lower()
        shown, why = f"{base} {' '.join(args[:3])}".strip(), None
        if base == "approval_hook.py":
            if any(a in ("-h", "--help") for a in args) or args[:1] and args[0] in ("status", "aside") or args[:2] == ["switch", "on"]:
                why = not_director(call) and f"by {not_director(call)}"
            else:
                why = SWITCH_OFF if args[:1] == ["switch"] else "in a form that is not switch on / status"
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


def alone_reason(commands, command, rules):
    """6.0.0 KI-352: consent.py and the others marked `alone` in GATE_RULES run before the brief only on a line of their own:
    no other command before, after or behind a pipe, and no variable set for them (GIT_DIR=... moves what they write)."""
    for name, rest, word in commands:
        try:
            found = script_of(name, rest, word)
        except Unsplittable:
            continue
        base = re.split(r"[\\/]", found[0])[-1].lower() if found else ""
        entry = rules["shell"]["dw_tools"].get(base)
        if isinstance(entry, dict) and entry.get("alone") and (
                len(commands) != 1 or re.match(r"\s*(?:env\b|\w+\+?=|\$env:)", command, re.I)):
            return f"{base} with something else on the line: before the brief it runs alone (no other command, pipe or variable)"
    return None


def writes_elsewhere(base, entry, args, cwd, director, common):
    """6.0.0 KI-352: why a DW tool that records would write outside this project's DIRECTOR/ (or, for consent.py, its own
    records), or None. An option left out counts with its default, seen from the folder the call runs in."""
    for kind in ("director", "project"):
        for option, default in (entry.get(kind) or {}).items():
            given = [a.split("=", 1)[1] if "=" in a else (args[k + 1] if k + 1 < len(args) else "")
                     for k, a in enumerate(args) if option_hit(a, option)] or [default]
            for value in given:
                if cwd is None and not os.path.isabs(value):
                    return f"{base} {option} {value} with no cwd"
                path, home = os.path.join(cwd or "", value), os.path.normpath(str(director))
                same = key(path) == key(home) if kind == "director" else inside(path, os.path.dirname(home))
                if not same and common is not None:  # another worktree of this project
                    there, here = common.find_repo(path), common.find_repo(home)
                    same = there and here and key(there.common_dir) == key(here.common_dir) and (
                        kind == "project" or os.path.relpath(key(path), key(there.root)) == os.path.relpath(key(home), key(here.root)))
                if not same:
                    return f"{base} {option} {value} writes outside this project's {'DIRECTOR/' if kind == 'director' else 'records'}"
    for option in entry.get("names") or []:
        for k, a in enumerate(args):
            if option_hit(a, option):
                value = a.split("=", 1)[1] if "=" in a else (args[k + 1] if k + 1 < len(args) else "")
                if not re.fullmatch(r"[\w-]+", value):
                    return f"{base} {option} {value} is no name"
    return None


def tool_reason(script, args, rules, cwd, homes, common=None):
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
    own = args[:args.index("--")] if "--" in args else args  # consent.py grant ... -- <the command the user agreed to>
    return writes_elsewhere(base, entry, own, cwd, pathlib.Path(homes[0]).parent, common)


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
        return tool_reason(*found, rules, cwd, homes, common)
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
        approve = line_approves(command, shell_name, guard, call, True)
        return (f"approve: {approve}" if approve else None), f"shell: {error}"
    approve = approves(commands, call) or line_approves(command, shell_name, guard, call, False)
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
    crowd = alone_reason(commands, command, rules)
    if crowd:
        return None, f"shell: {crowd}"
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
    """6.0.0 KI-353: a path in <projects>/<project>/memory: the notes Claude Code has Claude write, not a transcript."""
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


def stuck_mail(call):
    """6.0.0 KI-424: (why this message would wait for the recipient's whole turn, or None; the line that says it could not be
    looked at). sent_mail.py decides, from the recipient field alone."""
    if not re.match(r"SendMessage$|mcp__.*send_message$", str(call.get("tool_name") or "")):
        return None, []
    path = HERE / "sent_mail.py"
    try:
        return load(path, "dw_cld_sent_mail").stuck(call), []
    except Exception as error:  # noqa: BLE001 - a broken look is said, never a reason to stop a message
        return None, broken(call, path, type(error).__name__, "這次沒有查收件人是不是對話編號")


def reasons(call, a, rules, common, guard):
    """(always, gated): why the call is blocked even after the brief passes, and why it waits for the brief."""
    tool, given = call.get("tool_name"), call.get("tool_input")
    given = given if isinstance(given, dict) else {}
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) and call.get("cwd") else None
    if not isinstance(tool, str) or not tool:
        return None, "tool: the call names no tool"
    stuck = stuck_mail(call)[0]
    if stuck:
        return f"mail: {stuck}", None  # 6.0.0 KI-424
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
    """5.1.0 KI-286: True when the user's recorded decision has the gate off for this conversation (6.0.0 KI-354: the newest
    one that covers it, as approval_hook.in_force; read here again, for a hook that is broken elsewhere)."""
    try:
        path = pathlib.Path(argv_values(argv, "--director")[-1]) / "adapters" / "claude" / "SPEC_GATE_SWITCH.json"
        record, session = json.loads(path.read_text(encoding="utf-8")), (call or {}).get("session_id")
        mine = next((r for r in [record, *reversed(record.get("history") or [])]
                     if r.get("want") in ("off", "on") and r.get("only_session") in (None, "", session)), {})
        return mine.get("want") == "off" and mine.get("verified") is True
    except (OSError, ValueError, IndexError, AttributeError, TypeError):
        return False


# ---- 6.0.0 KI-354: whose conversation is this? -------------------------------------------------------------------

def read_state(director):
    try:
        data = json.loads((pathlib.Path(director) / ".dw_state" / SESSIONS).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = None
    data = data if isinstance(data, dict) else {}
    return {name: data[name] if isinstance(data.get(name), dict) else {} for name in ("sessions", "told", "late", "aside")}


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


GIT_CHANGES = ("add", "commit", "apply", "am", "checkout", "switch", "restore", "reset", "merge", "rebase", "cherry-pick",
               "revert", "stash", "pull", "rm", "mv", "clean")


def product_writes(call, a, rules, common, guard):
    """6.0.0 KI-354: the product files this call writes, as far as the call shows them: a Write / Edit target, what a shell
    line redirects to, writes with a write command or from code, and a git command that changes the work tree. A line
    that cannot be read counts. Reading, scanning and files elsewhere give nothing."""
    tool, given = call.get("tool_name"), call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) and call.get("cwd") else None

    def product(words):
        for word in words:
            found = isinstance(word, str) and word and word not in ("-", "/dev/null") and write_reasons(
                "Write", {"file_path": word}, cwd, a, rules, common, guard)[1]
            if found and "(product code in " in found:
                return str(word)
        return None

    if tool in WRITE_TOOLS:
        return product([given.get("file_path") or given.get("notebook_path") or given.get("path")])
    command = given.get("command")
    if tool not in SHELL_TOOLS or not isinstance(command, str):
        return None
    shell = SHELL_TOOLS[tool]
    try:
        commands = [(n, list(r)) for n, r in guard.simple_commands(guard.FD_DUP.sub(" ", command), shell)]
        words = guard.put_in_targets(guard.redirect_targets(command, shell), commands)
        words += [w for n, r in commands if guard.writes_file(n, r) for w in guard.written_words(n, r, cwd)]
        words += [w for found in guard.inline_writes(command, shell, commands, cwd) for w in found]
    except Exception:  # noqa: BLE001 - see the docstring
        return "這行指令讀不懂"
    git = next((r for n, r in commands if n == "git" and any(w in GIT_CHANGES for w in r)), None)
    return product(words) or git and "git " + " ".join(map(str, git[:4]))


def aside_news(call, a, common, tools):
    """For a known conversation: what another one said about its own work in the product folder, once."""
    state = read_state(a.director)
    if call.get("session_id") not in state["sessions"] or call.get("agent_id"):
        return []
    return [line for other, row in state["aside"].items() if isinstance(row, dict) for line in say_once(
        call, a.director, common, tools, f"aside-{other}-{row.get('at')}",
        f"SPEC_GATE_ASIDE: 對話 {other[:8]} 在產品資料夾改檔，它說：「{row.get('why')}」（{row.get('at')}）。不對就去那個對話處理。")]


def late_approval(call, a, common, tools, approval):
    """6.0.0 KI-352: the gate is off, and the brief is still approved when the user's words are there, so that the base tools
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


def switch_note(call):
    """How the gate is switched off, once the user wants that."""
    session = call.get("session_id") if isinstance(call, dict) else None
    return ("使用者不要這道閘門時：要有他的話才能關，Claude 不能自己決定。他還沒說清楚，就用選項卡問一次，題目寫明「關閉規格閘門」；"
            "他打字或點選都算，不用他跑指令。用 consent.py messages 查那則的編號，由主對話單獨跑這一行（只關這個對話、只算這一次）："
            f'python -I -X utf8 "{(HERE / "approval_hook.py").as_posix()}" switch off --message <編號> --session {session or "<對話編號>"}'
            " --only-session 。整個專案都要關，由使用者自己在終端機跑同一行、拿掉 --only-session。"
            "不想關，就把規格談完、請他同意，閘門就會放行。")


def own_switch_off(call, a, guard, tools):
    """None when this call is the one form of `approval_hook.py switch off` the Director may run and the user's words for it
    are on record, else why it is blocked. The form: nothing else on the line, this project's own file, this conversation."""
    who = not_director(call)
    if who:
        return f"by {who}：使用者的話由總監讀、總監記"
    tool, command = call.get("tool_name"), (call.get("tool_input") or {}).get("command")
    form = "只能單獨一行，照下面那個寫法跑"
    if not isinstance(command, str) or re.search(r"[\n\r;&|<>`$()]", command.strip()):
        return form
    try:
        commands = simple(command.strip(), SHELL_TOOLS[tool], guard)
        script, args = script_of(*commands[0]) if len(commands) == 1 else (None, [])
    except (Unsplittable, TypeError, KeyError):
        return form
    own = pathlib.Path(a.director) / "adapters" / "claude" / "approval_hook.py"
    if script is None or key(os.path.join(str(call.get("cwd") or ""), script)) != key(own):
        return f"要跑的是這個專案自己的 {own.as_posix()}"
    given, i, only = {}, 2, False
    while i < len(args):
        name, _, value = args[i].partition("=")
        if args[i] == "--only-session":
            only = True
        elif name in ("--message", "--session", "--read") and name not in given:
            if not value:
                i += 1
                value = args[i] if i < len(args) else ""
            given[name] = value
        else:
            return form
        i += 1
    if args[:2] != ["switch", "off"] or not given.get("--message"):
        return form
    if given.get("--session") != call.get("session_id"):
        return "--session 要是這個對話自己的編號"
    if not only:
        return "Claude 代跑只能關這個對話，要加 --only-session"
    return load(HERE / "approval_hook.py", "dw_cld_approval").consented_off(call, a.director, tools, given["--message"])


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
    refused = own_switch_off(call, a, guard, tools) if always and SWITCH_OFF in always else None
    if always and SWITCH_OFF in always and refused is None:
        return remind(call, tools, a.director, ["SPEC_GATE_OFF: 使用者的原話已記在同意紀錄裡，只關這個對話、只算這一次；回報時寫出來"])
    if always:
        return blocked(always, [] if always.startswith("mail:") else [f"  - {refused}", switch_note(call)] if refused else [APPROVE_NOTE if always.startswith("approve:") else
                                "對話紀錄是證據，只封存不刪除（docs/11）：改用 mcp__ccd_session_mgmt__archive_session，"
                                "或把檔案 mv 到封存資料夾，再回報總監。" if always.startswith("session:") else
                                "這是規格閘門自己的檔（或 Claude Code 的 hook 設定、對話紀錄），Write / Edit 一律不改；"
                                "閘門的檔由 `hooks.py apply` 更新（規格通過後代理自己跑）。"])
    if why is None:
        remember(call, a.director, common, tools)
        return remind(call, tools, a.director, [*stuck_mail(call)[1], *aside_news(call, a, common, tools)])
    approval = load(HERE / "approval_hook.py", "dw_cld_approval")
    session = call.get("session_id")
    off, switch = approval.switched_off(common, a.director, tools, session)  # 5.1.0 KI-286: the user's own decision
    if off:
        line = approval.state_line(approval.read_record(approval.switch_path(a.director)), session)
        return remind(call, tools, a.director, [*say_once(call, a.director, common, tools, "off", line),
                                                *late_approval(call, a, common, tools, approval)])
    if not covered(call, a.director, common):  # 6.0.0 KI-354: another conversation in the same folder
        spec = load(tools / "spec_gate.py", "spec_gate")
        folder = a.snapshot_dir or spec.default_folder(a.brief)
        status, lines = spec.check(a.brief, folder)
        written = product_writes(call, a, rules, common, guard)
        if written and call.get("session_id") not in read_state(a.director)["aside"] and not (
                waits_for_yes(status, lines) and approval.settle(spec, common, a.brief, folder, status, call)[0]):
            return blocked(f"other: {call.get('tool_name')} {written} (product code, from a conversation the project does not know)",
                           ["規格還沒核准，這個對話又不是登記過的總監或工作者，所以先停一次（讀檔、查資料、改別處的檔不受影響）。二選一：",
                            "這件事不在初衷卡上：由你寫明是什麼、和卡有什麼關係，再重做這一步，之後不再停："
                            f'python -I -X utf8 "{(HERE / "approval_hook.py").as_posix()}" aside --why "<這件事是什麼、和卡的關係>"',
                            "這件事就是卡上的功能：交給管卡的那個對話，等使用者同意規格再做。"])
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
                   switch_note(call)])




# ---- 5.0.0 C4V (A1, KI-251): what this gate stops, why, and the normal work it must let through ----------------------
# rules_purpose_check.py check --tools-dir <DW>/tools reads this table (VARIANT.json block_rule_modules) and runs each
# negative through false_block_probe: a negative it stops is a FAIL (no false blocks, PO 12-11).
BLOCK_RULES = [
    {"id": "CLD_SPEC_GATE",
     "purpose": "no product code, branch, worktree or worker dispatch before the user approved the brief (R6)",
     "why_not_remind": "work built on a brief the user never approved is wasted, and a reminder is easy to read past",
     "exit": "read files, look things up and write DIRECTOR state files; quote the user's own yes on the card "
             "(使用者確認原話): the gate looks it up by itself, and says which messages to read when he said more; "
             "for a user who does not want this gate the Director runs the line the block shows with the id of his answer "
             "(approval_hook.py switch off --message ID --only-session); a conversation of another matter writes down once "
             "how its work stands to the brief (approval_hook.py aside --why, 6.0.0 KI-354)",
     "negatives": [["Bash", "git status"], ["Write", "DIRECTOR/RESUME_STATE.md"],
                   ["Bash", "python -I -X utf8 DIRECTOR/tools/guard_check.py"], ["Grep", "TODO"],
                   ["Bash", "python -I -X utf8 DIRECTOR/tools/spec_gate.py approve --from-chat"],
                   ["Bash", "python -I -X utf8 DIRECTOR/tools/consent.py status"],
                   ["Write", "~/.claude/projects/p/memory/note.md"]]},
    {"id": "CLD_SPEC_APPROVE",
     "purpose": "only the user approves the brief: an approval that is not checked against his words never runs, nor one "
                "a subagent or a worker records; nor does the gate go off (approval_hook.py switch off) without his words",
     "why_not_remind": "an approval Claude gives itself is no approval; afterwards nobody can tell who approved",
     "exit": "the Director quotes the user's yes on the card and runs spec_gate.py approve --from-chat (or lets the gate "
             "do it); a subagent or worker reports the user's message to the Director; for switch off the Director asks once "
             "(a card or the chat) and runs the line the block shows, which looks the answer up",
     "negatives": [["Bash", "python DIRECTOR/tools/spec_gate.py check"], ["Bash", "$PY tools/other.py approve"],
                   ["Bash", "python DIRECTOR/tools/spec_gate.py approve --from-chat"],
                   ["Bash", "python DIRECTOR/tools/spec_gate.py approve --help"],
                   ["Bash", "python DIRECTOR/adapters/claude/approval_hook.py switch on --message message-1"],
                   ["Bash", "python DIRECTOR/adapters/claude/approval_hook.py status"],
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
    {"id": "CLD_STUCK_MAIL",
     "purpose": "a job handed over reaches the one who is to do it at once: a message to a local_ conversation number is only read "
                "when the recipient's whole turn is over, while the sender counts the job as started (KI-424)",
     "why_not_remind": "a reminder arrives after the message is in the queue; it cannot be taken back, and the job stands still",
     "exit": "send it to the name (the block gives it, or ListAgents); a message that may wait says 等整輪結束再讀 and goes",
     "negatives": [["SendMessage", "a0123456789abcdef", "再補一個測試"], ["SendMessage", "worker-two [ab12cd]", "開始做"],
                   ["SendMessage", "local_00000000-0000-4000-8000-000000000001", "不急，等整輪結束再讀：清單更新了"],
                   ["SendMessage", "uds:\\\\.\\pipe\\LOCAL\\cc-msg-00", "收到"], ["mcp__mail__send_message", "local_club@example.invalid", "開始做"]]},
]
PROBE_KINDS = {"CLD_STUCK_MAIL": "mail:", "CLD_SPEC_APPROVE": "approve:", "CLD_SELF_WRITE": "self:", "CLD_SESSION_DELETE": "session:"}


def false_block_probe(rule_id, negative):
    """True when rule RULE_ID would stop NEGATIVE ([tool, command or path]) in a new git project (a temp folder with
    DIRECTOR/) with no approved brief (CLD_SPEC_GATE) or at any time (the others), with the gate rules beside this
    file and the base hook_guard / _common of this checkout (../../tools) or of the install (DIRECTOR/tools beside
    DIRECTOR/adapters/claude): both sit two folders above this file."""
    import tempfile
    tool, value, text = (list(negative) + ["", ""])[:3]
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
        given = ({"file_path": value} if tool in WRITE_TOOLS else {"command": value} if tool in SHELL_TOOLS else
                 {"to": value, "message": text} if text else {})
        always, why = reasons({"tool_name": tool, "tool_input": given, "cwd": folder}, a, rules, common, guard)
    if rule_id == "CLD_SPEC_GATE":
        return bool(always or why)
    return bool(always and always.startswith(PROBE_KINDS.get(rule_id, "?")))


if __name__ == "__main__":
    raise SystemExit(main())
