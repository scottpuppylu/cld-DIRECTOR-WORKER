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
while a known one was active in the last 24 hours; with none, every conversation counts as the Director's, as before. So does
one whose transcript cannot be read or is not its own. While the card is not approved its first product write and the first
worker it starts stop once, until approval_hook.py aside is recorded, which takes a message the user typed in that conversation.

6.0.0: a small fix (spec_gate.small_fix of the base: a few lines in a file git has, or the commit of nothing else) runs before
the brief passes too, and is named once. Not for a subagent or a worker.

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
LIMIT = 90  # KI-432: "timeout" of this hook in the settings (setup_project_settings.py)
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

LOOP_WORD = re.compile(r"(?!-)[\w./*?~+@%,:=\[\]-]+")
LOOP_CAREFUL = ("find", "sort", "rg", "tree", "date", "git", "less", "more", "bat", "xxd", "sed", "unzip", "py")


def unloop(parts):
    """6.0.0: `for f in a.md *.csv; do echo $f; cat $f; done` as the commands it runs, so a loop that only reads runs like its
    lines. Stays whole (and waits) when a value is no plain name, or the variable reaches an option, a program that can also
    write, or the place of a program name."""
    parts, names, out, ends = list(parts), [], [], 0
    if not any(w[:1] == ["for"] for w in parts):
        return parts
    for words in parts:
        if words[:1] == ["for"]:
            if len(words) < 4 or words[2] != "in" or not re.fullmatch(r"[A-Za-z_]\w*", words[1]) or not all(
                    LOOP_WORD.fullmatch(w) for w in words[3:]):
                return parts
            names.append(words[1])
            continue
        if words == ["done"]:
            ends += 1
            continue
        words = words[1:] if words[:1] == ["do"] else words
        if words:
            out.append(words)
    used = re.compile(r"\$\{?(?:" + "|".join(names) + r")\b")
    for words in out:
        name = re.split(r"[\\/]", words[0])[-1].lower()
        if used.search(words[0]) or any(used.search(w) and (w.startswith("-") or name in LOOP_CAREFUL or name.startswith("python"))
                                        for w in words[1:]):
            return parts
    return out if ends == len(names) else parts


def simple(command, shell, guard, depth=0, inner=None):
    """[(name, args, first word)] of every simple command, with bash -c / cmd /c / powershell -Command / eval / env
    opened; Unsplittable when a part cannot be read that way. inner (a list) gets (string, shell) of every command
    string a wrapper runs, for the redirect check (cld fix L3)."""
    if depth > 8:
        raise Unsplittable("nested too deep")
    out = []
    line = literal_reflog(command, shell)
    parts = guard.parse(read_blocks(line) if shell == "powershell" else line, shell)
    for words in unloop(parts) if shell == "bash" else parts:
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


# 6.0.0: calls that only read or only cut a text, inside such a block: they count as one variable. No .Replace( here: on a
# file it writes. Only for a block whose quoted texts are first emptied, so nothing between two texts can hide in one.
BLOCK_READS = re.compile(
    r"@?\((?:Get-Location|gl|pwd|Get-Date|(?:Get-FileHash|Get-Item|Get-ChildItem|gci|Get-Content|gc)"
    r"(?:\s+(?:-(?:LiteralPath|Path|Algorithm|ErrorAction|Force|File|Directory|Recurse|Raw|TotalCount)\b|\$\w+(?:\.\w+)*|\w+|'s'))+)\)"
    r"|\$\w+(?:\.\w+)*\.(?:Substring|ToString|Trim|TrimStart|TrimEnd|PadLeft|PadRight|ToLower|ToUpper|StartsWith|EndsWith|IndexOf|Split)"
    r"\((?:[ ,+*/-]|\$\w+(?:\.\w+)*(?![\w.(:\[])|\d+|'s')*\)", re.I)


def reads_only(command, start):
    """Where the script block that begins at START ends, when it only prints what it reads; None when that is not certain."""
    end, bare = start, []
    while end < len(command):
        c = command[end]
        if c in "'\"":
            close = command.find(c, end + 1)
            if close < 0 or c == '"' and "$" in command[end:close]:
                return None
            bare.append("'s'")
            end = close
        else:
            if c == "{" and end > start:
                return None
            bare.append(c)
            if c == "}":
                break
        end += 1
    else:
        return None
    text, before = "".join(bare), None
    while text != before:
        before, text = text, BLOCK_READS.sub("$r", text)
    return end + 1 if re.fullmatch(READ_BLOCK, text, re.I) else None


def read_blocks(command):
    """5.1.0 KI-311: the PowerShell line with every script block that only reads ({ $_.Length -gt 5 }, and the calculated
    column @{n='MB';e={$_.Length/1MB}}) as one word, so a filter does not look like a command named $_.Length. A block
    with anything else in it (a command, a method call, an assignment, | ; &) stays and is judged part by part. A line
    this cannot follow for certain (comments, here-strings, backticks, curly quotes) comes back as it was.
    The same function is in the cld and agy spec gates."""
    if "{" not in command or re.search("[`\u2018-\u201f#]|@['\"]|\\$'|--%|\\\\[\"{}]", command):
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
            end = hit.end() if hit else reads_only(command, i) if c == "{" else None
            if end:
                out.append(READ_WORD)
                i = end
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


def named_only(name, args):
    """For the base's hook_guard.not_text: a command read word by word that names a script of the approval and does not approve
    (approval_hook.py status, spec_gate.py check). A variable in it is not read, so then it is not known."""
    try:
        found = script_of(name, args, name)
    except Unsplittable:
        return False
    return bool(found) and re.split(r"[\\/]", found[0])[-1].lower() in APPROVE_SCRIPTS and not any("$" in w for w in (name, *args)) \
        and approves([(name, args, name)], {}) is None


def line_approves(command, shell_name, guard, call, rough):
    """approves() for everything the line really runs. rough: a line cld cannot split is also searched for the names, but
    for what is proved to be text (the base's hook_guard.not_text), so a report that names the gate is written and an approve in a form
    really_run does not know stays blocked. A line the base cannot read at all is searched too."""
    try:
        hit = approves([(name, rest, name) for name, rest in really_run(command, shell_name, guard)], call)
        texts = list(guard.encoded_commands(command, shell_name)) if rough else ()
    except Exception:  # noqa: BLE001 - see the docstring
        hit, rough, texts = None, True, ()
    if hit or not rough:
        return hit
    for text, shell in ((command, shell_name), *((t, "powershell") for t in texts)):
        runs = guard.not_text(text, shell, named_only) if hasattr(guard, "not_text") else text  # tools of 5.1.0: all of it is searched
        found = APPROVE_ROUGH.search(runs.replace("\\\n", " "))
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


GIT_SHOWS = re.compile(r"(?:core\.quotepath|color\.\w+|i18n\.logoutputencoding)=[\w-]+", re.I)  # 6.0.0: only how git prints
REMOTE_LOOK = ("--heads", "--branches", "-h", "-b", "--tags", "-t", "--refs", "-q", "--quiet", "--symref", "--get-url", "--exit-code")
LISTS_ZIP = re.compile(r"-[qv12smhzCTM]*[lvtZ][lvtZqv12smhzCTM]*")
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
        if opt == "-c" and i + 1 < len(rest) and (GIT_IDENTITY.fullmatch(rest[i + 1]) or GIT_SHOWS.fullmatch(rest[i + 1])):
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
    if sub == "ls-remote":  # 6.0.0: a remote by its name; an address or --upload-pack can start a program
        odd = next((a for a in args if a not in REMOTE_LOOK and not re.fullmatch(r"\w[\w./-]*", a)), None)
        return f"git ls-remote {odd.split('=', 1)[0]}" if odd else None
    if sub == "hash-object":  # 6.0.0: without -w it only counts
        odd = next((a for a in args if a.startswith("-") and a not in ("--", "--no-filters", "--stdin")), None)
        return f"git hash-object {odd.split('=', 1)[0]}" if odd else None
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
            if args[j].startswith("-") and opt not in BRANCH_LIST and not re.fullmatch(r"-[arv]+", opt):  # -avv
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


def given_to(args, option):
    """The values a DW tool's words give OPTION: `--opt VALUE`, `--opt=VALUE`, shortened too."""
    return [a.split("=", 1)[1] if "=" in a else (args[k + 1] if k + 1 < len(args) else "") for k, a in enumerate(args) if option_hit(a, option)]


def this_repo(path, home, common):
    """Is PATH in the folder that holds this project's DIRECTOR/, or in another worktree of its repository?"""
    if inside(path, home):
        return True
    there, here = (common.find_repo(p) for p in (path, home)) if common is not None else (None, None)
    return bool(there and here and key(there.common_dir) == key(here.common_dir))


def own_config(base, entry, args, cwd, tools, rules, common, guard):
    """6.0.0 KI-449: why a DW tool that acts by the project's config (which file to write, what to stop, what to open) waits, or None. Only the
    project's own director_work.json counts, and only while it names no product file to write and nothing to open when the wake goes off."""
    director = pathlib.Path(os.path.normpath(tools.parent))
    home, given = director.parent, given_to(args, "--config")
    if cwd is None and not all(os.path.isabs(v) for v in given or [""]):
        return f"{base}：看不出在哪個資料夾跑，不要先 cd，直接在專案資料夾單獨跑這一行"
    runtime = load(pathlib.Path(guard.__file__).with_name("_runtime.py"), "dw_cld_runtime_config")
    if given:
        repo = common.find_repo(cwd) if common is not None and cwd else None
        roots = [home, *([pathlib.Path(repo.root)] if repo and this_repo(repo.root, home, common) else [])]
        own = {key(p) for r in roots for p in (r / runtime.CONFIG_NAME, r / director.name / runtime.CONFIG_NAME)}
        paths = [os.path.join(cwd or "", v) for v in given]
        if not all(key(p) in own for p in paths):
            return f"{base} --config 只認這個專案自己的 {(director / runtime.CONFIG_NAME).as_posix()}"
    else:
        if not this_repo(cwd, home, common):
            return f"{base}：要在這個專案的資料夾裡跑，或加 --config {(director / runtime.CONFIG_NAME).as_posix()}"
        try:
            paths = [p for p in [runtime.config_for(cwd)] if p]
        except ValueError:
            return None  # the tool says so itself and does nothing
    a = argparse.Namespace(director=str(director), brief=str(director / "BRIEF.md"), snapshot_dir=None)
    for path in paths:
        try:
            block = json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig")).get("runtime") or {}
        except (OSError, ValueError, AttributeError):
            continue  # nor with a config that cannot be read

        def named(where, dotted):
            for part in dotted.split("."):
                where = where.get(part) if isinstance(where, dict) else None
            return where
        for dotted in entry["config"]:
            value = named(block, dotted)
            if not isinstance(value, str) or not value or value == named(runtime.DEFAULTS, dotted):
                continue
            target = runtime.at(pathlib.Path(path).resolve().parent, value)
            always, why = write_reasons("Write", {"file_path": str(target)}, None, a, rules, common, guard)
            state = any(fnmatch.fnmatch(fold(target.name), fold(g)) for g in rules["director_allow"]["globs"] if "/" not in g)
            if always or why and "(product code in " in why and not state:
                return f"{base}：設定檔的 runtime.{dotted} 指到 {value}，會寫進產品檔"
        arms, off = entry.get("opens") or (None, None)
        if arms and first_hit(args, [arms]) and not first_hit(args, [off]) and named(block, "stop_gate.wake_os.open"):
            return f"{base}：設定檔寫了喚醒時間到要開的東西（runtime.stop_gate.wake_os.open），初衷卡核准前先加 {off} 再跑"
    return None


def result_file(base, args, cwd, director, rules, common, guard, option, globs):
    """6.0.0 KI-449: why the file a DW tool is told to write its result to (OPTION) waits, or None: a file the Write tool may write now, or one of
    GLOBS in DIRECTOR/."""
    a = argparse.Namespace(director=str(director), brief=str(director / "BRIEF.md"), snapshot_dir=None)
    for value in given_to(args, option):
        always, why = write_reasons("Write", {"file_path": value}, cwd, a, rules, common, guard)
        rel = os.path.relpath(key(os.path.join(cwd or "", value)), key(director)).replace("\\", "/")
        if always or why and not any(guard.glob_regex(fold(g), "").fullmatch(rel) for g in globs):
            return f"{base} {option} {value}：初衷卡核准前，結果寫到 DIRECTOR/evidence/ 裡，或專案外面"
    return None


def writes_elsewhere(base, entry, args, cwd, director, common):
    """6.0.0 KI-352: why a DW tool that records would write outside this project's DIRECTOR/ (or, for consent.py, its own
    records), or None. An option left out counts with its default, seen from the folder the call runs in."""
    for kind in ("director", "project"):
        for option, default in (entry.get(kind) or {}).items():
            given = given_to(args, option) or [default]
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
        for value in given_to(args, option):
            if not re.fullmatch(r"[\w-]+", value):
                return f"{base} {option} {value} is no name"
    return None


def tool_reason(script, args, rules, cwd, homes, common=None, guard=None):
    base = re.split(r"[\\/]", script)[-1].lower()
    entry = rules["shell"]["dw_tools"].get(base)
    if not isinstance(entry, dict) or base == "about":
        return f"{base} is not a read-only DW tool"
    if os.name == "nt" and re.match(r"/[A-Za-z]/", script):  # 6.0.0: Git Bash writes a drive as /c/...
        script = script[1] + ":" + script[2:]
    if not os.path.isabs(script) and cwd is None:
        return f"{base} with a relative path and no cwd"
    path = os.path.join(cwd or "", script)
    if not any(inside(path, home) for home in homes):
        return f"{base} outside DIRECTOR/tools and DIRECTOR/adapters/claude"
    if args in (["-h"], ["--help"]):
        return None  # argparse prints the help and stops
    first = entry.get("first")
    if first and positional(args)[:1] not in [[f] if f else [] for f in first]:  # cld.4: "" = no first word
        return f"{base} {' '.join(positional(args)[:1]) or '(no command)'}"
    bad = first_hit(args, entry.get("blocked") or [])
    if bad:
        return f"{base} {bad.split('=', 1)[0]}"
    barred = next((w for w in args if w in (entry.get("never") or [])), None)  # KI-449: wherever it stands, argparse may take it for the action
    if barred:
        return f"{base} {barred}"
    for option, allowed in (entry.get("values") or {}).items():  # cld fix L2: an option that takes only these values
        for value in given_to(args, option):
            if value not in allowed:
                return f"{base} {option} {value} (only {', '.join(allowed)} before the brief)"
    own = args[:args.index("--")] if "--" in args else args  # consent.py grant ... -- <the command the user agreed to>
    tools = pathlib.Path(homes[0])
    for option, globs in (entry.get("result") or {}).items():
        why = result_file(base, args, cwd, tools.parent, rules, common, guard, option, globs)
        if why:
            return why
    return writes_elsewhere(base, entry, own, cwd, tools.parent, common) or (
        own_config(base, entry, args, cwd, tools, rules, common, guard) if "config" in entry else None)


PRINTS = re.compile(r"(?:(?:\d+|\$)(?:,(?:\d+|\$))?p)(?:;(?:\d+|\$)(?:,(?:\d+|\$))?p)*")  # sed -n '1,90p'


def only_shows(name, rest):
    """6.0.0: a program that can also write or run something, in a form that only shows: python --version, sed -n 'A,Bp' FILE,
    xxd [-l N] FILE (a second name would be the file it writes), unzip -l FILE."""
    options = [w for w in rest if w.startswith(("-", "/")) and w != "-"]
    if PYTHON.fullmatch(name):
        return rest in (["--version"], ["-V"])
    if name == "sed":
        return len(rest) > 1 and rest[0] == "-n" and bool(PRINTS.fullmatch(rest[1])) and not any(w.startswith("-") for w in rest[2:])
    if name == "xxd":
        names = [w for k, w in enumerate(rest) if not w.startswith("-") and not (k and re.fullmatch(r"-[lscgno]", rest[k - 1]))]
        return len(names) < 2 and all(re.fullmatch(r"-(?:[lscgno]\d*|[abpuieE])", w) for w in options)
    return name == "unzip" and bool(options) and all(LISTS_ZIP.fullmatch(w) for w in options)


def command_reason(name, rest, word, rules, cwd, homes, common=None, guard=None):
    """None when this simple command only reads, else why it waits."""
    shell = rules["shell"]
    if name == "claude":
        return "dispatch: claude " + " ".join(rest[:2])
    if name == "git":
        return git_reason(rest, rules, cwd, common)
    if only_shows(name, rest):
        return None
    try:
        found = script_of(name, rest, word)
    except Unsplittable as error:
        return str(error)
    if found:
        return tool_reason(*found, rules, cwd, homes, common, guard)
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
        why = command_reason(name, rest, word, rules, cwd, homes, common, guard)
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
    junction). A link to a whole drive is left out. approval_hook.py asks here."""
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


def stop_in_time():
    """6.0.0 KI-432: just before Claude Code's own limit (LIMIT) blocks the call with a bare "timed out", this hook blocks it and says to run it again."""
    try:
        say = load(HERE / "hook_json.py", "dw_cld_hook_json")
    except Exception:  # noqa: BLE001 - Claude Code's own limit still blocks
        return None
    seconds = LIMIT - say.GIVE_UP
    text = say.busy("spec_gate_hook.py", seconds, "這個動作先沒有做。同一個動作再跑一次就好。")
    return say.in_time(seconds, lambda: ("", f"spec_gate_hook: BLOCKED (busy). {text}", 2))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    raw = sys.stdin.buffer.read() if sys.stdin is not None else b""
    raw = raw.decode(json.detect_encoding(raw), "replace").lstrip("\ufeff")  # as the base's _runtime.hook_text; nothing of the base is loaded yet
    try:
        call = json.loads(raw)
    except ValueError:
        call = None
    if isinstance(call, dict) and read_call(call, argv):
        return 0  # a read: answered before anything that can fail is loaded
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
        try:  # KI-422: the tools of the version before are back
            done = load(HERE / "pairing.py", "dw_cld_pairing").hand_over(
                pathlib.Path(__file__).name, (argv_values(argv, "--tools") or [HERE.parent.parent / "tools"])[-1], argv, raw.encode("utf-8"))
        except Exception:  # noqa: BLE001 - it only looks for a kept version; without it this one judges
            done = None
        if done is not None:
            return done
        timer = stop_in_time()
        try:
            return gate(call, argv)
        finally:
            if timer:
                timer.cancel()
    except Exception as error:  # noqa: BLE001 - any error blocks a call that is not a read
        if off_already(argv, call):
            return 0  # 5.1.0 KI-286: the user switched the gate off; its own error is no reason to stop the work
        if mends(call, argv):
            return 0
        folder, tools = HERE.as_posix(), pathlib.Path((argv_values(argv, "--tools") or [HERE.parent.parent / "tools"])[-1]).as_posix()
        return blocked(f"hook error: {type(error).__name__}: {str(error)[:300]}",
                       ["spec_gate_hook 本身出錯，非讀取的呼叫先擋下。這三件照樣能做，指令要單獨一行：",
                        f'找原因：python -I -X utf8 "{folder}/hooks.py" check',
                        f'換回好的檔：python -I -X utf8 "{tools}/safe_hook_guard.py" --restore',
                        "存進度：改 DIRECTOR 裡的 RESUME_STATE.md"])


MEND = re.compile(r"""\s*python(?:3|\.exe)?(?: -[IBu]| -X utf8)*\s+(?:"([^"$`\n]+)"|'([^'\n]+)'|([\w./:~-]+)) ([\w -]+?)\s*""")


def mends(call, argv):
    """6.2.0 (KI-683): a gate that is broken stopped the command its own message named, the repair, and the saving of where the work is. They go on, as they do
    while it works: this kit's own two programs, alone on the line, and RESUME_STATE*.md of this project. Only the standard library is used here."""
    try:
        tool, given = call.get("tool_name"), call.get("tool_input")
        tools = pathlib.Path((argv_values(argv, "--tools") or [HERE.parent.parent / "tools"])[-1])
        if tool in ("Write", "Edit"):
            path, home = pathlib.Path(given["file_path"]), argv_values(argv, "--director")
            return bool(home) and path.is_absolute() and re.fullmatch(r"RESUME_STATE[\w-]*\.md", path.name) is not None and key(path.parent) == key(home[-1]) and not path.is_symlink()
        found = MEND.fullmatch(given["command"]) if tool in ("Bash", "PowerShell") else None
        if not found:
            return False
        where = pathlib.Path(call.get("cwd") or ".") / (found[1] or found[2] or found[3])
        return (key(where), found[4]) in ((key(HERE / "hooks.py"), "check"), (key(tools / "safe_hook_guard.py"), "--restore"))
    except Exception:  # noqa: BLE001 - not known is not allowed
        return False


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
    conversation wrote DIRECTOR's files. Not told apart (no session id, no transcript of its own that can be read, nobody known): it is."""
    session, source = call.get("session_id"), call.get("transcript_path")
    if not isinstance(session, str) or not session or not isinstance(source, str) or pathlib.PureWindowsPath(source).stem != session:
        return True
    try:
        with open(source, "rb") as handle:
            handle.read(1)
    except OSError:
        return True  # nobody can look up later what the user said there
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


NO_WORKER = ("mcp", "config", "doctor", "update", "install", "auth", "plugin", "--version", "-v", "--help", "-h")  # claude <word>


def worker_name(name, rest):
    """What this one command starts: claude with a job, codex exec, either of them through npx and its like or `start`; None for anything else."""
    words = [str(w) for w in rest]
    if name in ("npx", "bunx", "pnpm", "npm", "yarn"):
        at = next((i for i, w in enumerate(words) if re.match(r"(?:@anthropic-ai/)?claude(?:-code)?(?:@|$)|@openai/codex(?:@|$)", w)), None)
        if at is None or words[0] in ("install", "i", "add", "update", "view", "ls", "uninstall", "remove", "outdated"):
            return None
        name, words = "codex" if "codex" in words[at] else "claude", [w for w in words[at + 1:] if w != "--"]
    elif name == "start":  # cmd: start "title" /b claude -p ...
        at = next((i for i, w in enumerate(words) if re.fullmatch(r"(?:.*[/\\])?(?:claude|codex)(?:\.exe|\.cmd)?", w, re.I)), None)
        if at is None:
            return None
        name, words = "codex" if "codex" in words[at].lower() else "claude", words[at + 1:]
    if name == "claude" and not (words and words[0] in NO_WORKER) or name == "codex" and words[:1] in (["exec"], ["e"]):
        return " ".join([name, *words[:2]])
    return None


def starts_worker(call, rules, guard):
    """The worker this call starts, as far as the call shows it, or None: an Agent / Task (a read-only type never gets here), a tool that
    opens a conversation, or `claude` with a job anywhere on a shell line. A line that cannot be read and names claude counts."""
    tool, given = call.get("tool_name"), call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    if tool in AGENT_TOOLS:
        return str(given.get("subagent_type") or "general-purpose")
    if tool in rules["mcp"]["dispatch"]:
        return tool
    command = given.get("command")
    if tool not in SHELL_TOOLS or not isinstance(command, str) or not re.search("claude|codex", command, re.I):
        return None
    try:
        commands = simple(guard.FD_DUP.sub(" ", command), SHELL_TOOLS[tool], guard)
    except Unsplittable:
        return "claude" if re.search(r"(?<![\w./\\~-])claude(?:\.exe|\.cmd)?[\s\"']", command, re.I) else None
    commands = [(name, rest) for name, rest, _ in commands] + list(really_run(command, SHELL_TOOLS[tool], guard))  # nohup, Start-Process
    return next((found for found in (worker_name(name, rest) for name, rest in commands) if found), None)


def said_aside(director, session):
    """Did this conversation say how its work stands to the brief, with a message of the user on record (approval_hook.aside)?"""
    row = read_state(director)["aside"].get(session)
    return isinstance(row, dict) and bool(row.get("said"))


def uses_counted(call, director):
    """Does another guard of this project take the use of a recorded yes (hook_guard.py in the settings, not the beginner's `--only` entry)?"""
    top = pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude")
    folders = [pathlib.Path(p) / ".claude" for p in (os.environ.get("CLAUDE_PROJECT_DIR"), pathlib.Path(director).parent, call.get("cwd")) if p]

    def lines(node):
        if isinstance(node, dict):
            if isinstance(node.get("command"), str):
                yield " ".join([node["command"], *map(str, node.get("args") or [])])
            node = list(node.values())
        for value in node if isinstance(node, list) else []:
            yield from lines(value)
    for path in (f / n for f in [*folders, top] for n in ("settings.json", "settings.local.json")):
        try:
            hooks = json.loads(path.read_text(encoding="utf-8-sig"))["hooks"]["PreToolUse"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if any("hook_guard.py" in line and "--only" not in line for line in lines(hooks)):
            return True
    return False


def agreed(call, a, rules, common, guard, tools):
    """6.0.0 KI-448: is all that waits on this line an action the user agreed to? His recorded yes (consent.py) is for exactly that push, delete
    or publishing. The same code hook_guard.py takes it out of the line with is asked here, so the two never differ; what is left of the line is
    judged as ever. Only a shell line, only the user's own conversation; what cannot be looked up is no yes. It only looks and writes nothing: both
    hooks run at the same time and hook_guard.py takes the use. Where no other guard does, it is taken here, after the look."""
    role, given = os.environ.get(str(roles_of(a.director).get("identity_env") or ROLE_ENV)), call.get("tool_input")
    if call.get("tool_name") not in SHELL_TOOLS or not_director(call) or role and role != "director":
        return False
    try:
        books = pathlib.Path(a.director) / ".sessions.json"
        sessions = guard.load_sessions(books) if books.is_file() else None
        if sessions and call.get("session_id") in (sessions.get("sessions") or {}) and guard.session_profile(sessions, call, "worker") != "director":
            return False
        ask, own = (dict(call, look=True), given["command"], SHELL_TOOLS[call["tool_name"]]), guard.load_consent

        def silent():
            module = own()
            module.save = lambda book: None
            return module
        data = guard.load_rules(tools / "guard_rules.json")
        guard.load_consent = silent
        try:
            left, done, _ = guard.released(*ask, data=data)
        finally:
            guard.load_consent = own
        if not done or reasons(dict(call, tool_input=dict(given, command=left)), a, rules, common, guard) != (None, None):
            return False
        return uses_counted(call, a.director) or guard.released(call, *ask[1:], data=data)[:2] == (left, done)
    except Exception:  # noqa: BLE001 - not known is not agreed: the gate stops it as before
        return False


def small_fix(call, a, common, guard, tools):
    """(True, lines to say) when the base calls this a small fix that needs no card, else (False, [why not]). Not for a worker."""
    role = os.environ.get(str(roles_of(a.director).get("identity_env") or ROLE_ENV))
    repo = common.find_repo(call["cwd"]) if isinstance(call.get("cwd"), str) and call["cwd"] else None
    if not_director(call) or role and role != "director" or repo is not None and repo.linked:
        return False, []
    return load(tools / "spec_gate.py", "spec_gate").small_fix(call, a.director, guard)


def aside_news(call, a, common, tools):
    """For a known conversation: what another one said about its own work in the product folder, once."""
    state = read_state(a.director)
    if call.get("session_id") not in state["sessions"] or call.get("agent_id"):
        return []
    return [line for other, row in state["aside"].items() if isinstance(row, dict) for line in say_once(
        call, a.director, common, tools, f"aside-{other}-{row.get('at')}",
        f"SPEC_GATE_ASIDE: 對話 {other[:8]} 在產品資料夾做事，它說：「{row.get('why')}」；使用者在那裡最近打的是：「{str(row.get('said'))[:200]}」"
        f"（{row.get('at')}）。不對就去那個對話處理。")]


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
        ok, more = approval.settle(spec, common, a.brief, folder, status, call, a.director)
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
    <repo>/../DIRECTOR/...), placed by the base's _runtime.at. A config that cannot be read gives <repo>/.dw_state (a reminder never
    fails the hook)."""
    config = next((c for c in (repo / "director_work.json", repo / "DIRECTOR" / "director_work.json",
                               repo.parent / "DIRECTOR" / "director_work.json") if c.is_file()), None)
    try:
        runtime = load(tools / "_runtime.py", "dw_cld_runtime")
        settings, base = runtime.load_runtime(config) if config else ({}, repo)
        return runtime.at(base, (settings.get("stop_gate") or {}).get("state_dir") or ".dw_state")  # 6.0.0 (KI-371): one state folder a project
    except Exception:  # noqa: BLE001 - see the docstring
        return repo / ".dw_state"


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
        written, worker = product_writes(call, a, rules, common, guard), starts_worker(call, rules, guard)
        if (written or worker) and not said_aside(a.director, session) and not (
                waits_for_yes(status, lines) and approval.settle(spec, common, a.brief, folder, status, call, a.director)[0]) and not (
                agreed(call, a, rules, common, guard, tools)):
            small, note = small_fix(call, a, common, guard, tools)
            if small:
                return remind(call, tools, a.director, note)
            return blocked(f"other: {call.get('tool_name')} {written or worker} ({'product code' if written else 'a worker'}, "
                           "from a conversation the project does not know)",
                           ["規格還沒核准，這個對話又不是登記過的總監或工作者，所以改產品檔和派工作者先停一次（讀檔、查資料、改別處的檔不受影響）。二選一：",
                            "這件事不在初衷卡上，是使用者在這個對話要你做的：由你寫明是什麼、和卡有什麼關係，再重做這一步，之後不再停"
                            "（程式會核對這個對話裡有他自己打的話，最近那句一起給總監看）："
                            f'python -I -X utf8 "{(HERE / "approval_hook.py").as_posix()}" aside --why "<這件事是什麼、和卡的關係>"',
                            "這件事就是卡上的功能：交給管卡的那個對話，等使用者同意規格再做。", *note])
        return remind(call, tools, a.director, say_once(
            call, a.director, common, tools, "other", "SPEC_GATE: NOT_COVERED 這個專案的初衷卡由另一個對話在管，規格閘門不擋這個對話。"
            "要做的是卡上的產品功能，就交給那個對話；由這個對話接手，就先更新 DIRECTOR 的狀態檔（寫了就算登記）。"))
    spec = load(tools / "spec_gate.py", "spec_gate")
    folder = a.snapshot_dir or spec.default_folder(a.brief)
    status, lines = spec.check(a.brief, folder)
    if waits_for_yes(status, lines):  # cld.4: only the user's own words approve
        ok, more = approval.settle(spec, common, a.brief, folder, status, call, a.director)
        if ok:  # 5.0.0 KI-018: say so when the approval took the degraded path
            return remind(call, tools, a.director, [x for x in more if x.startswith("CHAT_APPROVAL: ")])
        status, lines = "FAIL", more if any("READ_FIRST" in x for x in more) else [*more, *(x for x in lines if x not in more)]
    if agreed(call, a, rules, common, guard, tools):
        return remind(call, tools, a.director)
    small, note = small_fix(call, a, common, guard, tools)
    if small:
        return remind(call, tools, a.director, note)
    return blocked(why, tail=f" SPEC_GATE: {status} brief={a.brief}", extra=[*switch, *lines[:8], *note,
                   "規格還沒過關卡：先和使用者把需求談完、寫進 BRIEF.md（LOCKED、確認時間），使用者說同意的那句話照抄進"
                   "「使用者確認原話」，閘門會自己核對，不用請他打固定的句子。讀檔、查資料、寫 DIRECTOR 狀態檔不受影響；"
                   "草圖和小樣現在就能寫在 DIRECTOR/sketch/（標「示意」），不用等核准。",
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
             "how its work stands to the brief (approval_hook.py aside --why, 6.0.0 KI-354), when the user typed something there; "
             "a small fix of a few lines in a file git has, and its commit, run at once; so does the one push, delete or publishing "
             "the user's recorded yes covers (consent.py grant, 6.0.0 KI-448)",
     "negatives": [["Bash", "git status"], ["Write", "DIRECTOR/RESUME_STATE.md"],
                   ["Bash", "python -I -X utf8 DIRECTOR/tools/guard_check.py"], ["Grep", "TODO"],
                   ["Bash", "python -I -X utf8 DIRECTOR/tools/spec_gate.py approve --from-chat"],
                   ["Bash", "python -I -X utf8 DIRECTOR/tools/consent.py status"],
                   ["Bash", "python -I -X utf8 DIRECTOR/tools/stop_gate.py wake --window 5h --reset 2099-01-01T00:00:00+08:00 --write"],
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
