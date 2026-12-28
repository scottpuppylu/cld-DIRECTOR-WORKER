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
  exit 0 with text       {"systemMessage": T} for the user,     {"hookSpecificOutput": {"hookEventName": "PreToolUse",
  (remind)               as before 6.0.0, and what is new also  "additionalContext": T}} (Claude sees it, the tool
                         as additionalContext (below)           call goes on)
  exit 0, nothing left   nothing                                nothing
  any other exit code,   additionalContext: NOT_CHECKED, what   the same; the call goes on, said each time. While the
  no tool file, cannot   was not checked and the repair         pause flag of the command is there: deny, reads go on
  start

Always exit 0 for those. R is the tool's stderr plus its stdout notes; T is its stdout without the `NAME: PASS ...` lines
(a pass prints nothing). Stdout that is already one JSON object is passed on as it is; one that has only a systemMessage
under Stop is a reminder too.

A Stop reminder (6.0.0 KI-405): systemMessage shows the user every line at every stop, as it always did; only he sees it.
additionalContext reaches the model at once and the turn goes on (Claude Code >= 2.1.163), so it is given with care:
  - never when stop_hook_active is true: the turn already goes on because of a Stop hook;
  - a line wakes one conversation once. The same line with other numbers is the same line;
  - at most MOST_LINES lines, what is broken first, `~ ` notes last.
A line that begins with FOR_USER is never given to the model, here or later (6.1.1 KI-638).
A line that begins with FOR_MODEL is the other way round (6.1.1 KI-645): it waits in the box and wakes nobody, and the user does not see it. Only
where no box keeps it is it given like any other.
What is not given that way, when its text is new, waits in the project's box
(tools/notices.py) for the next tool call. A box that cannot be written: every new line is given at once; when
stop_hook_active forbids that too, the user is told that only he sees it (NOT_KEPT), once
in a conversation: with an open item it stood under every answer (6.1.0).

What was sent and did not arrive (6.0.0 KI-424, sent_mail.py) is added when stop_gate.py ran: the user sees the list now, and it
waits in the box for the model's next tool call. It only lists: it neither blocks nor wakes the model.

A check that is broken (6.0.0 KI-411): before, exit 1. Under Stop only the user's screen said so; before a tool call
"onFailure": "block" stopped every call, reads too. Now the model hears it in the field it gets, with the repair the
first time, and work goes on. The danger guard does not run through this file: broken, it still blocks. Nor does broken
quota checking (usage_line.py) open the way for big work: a line that runtime.usage.heavy_patterns names is stopped,
reading and saving (what may run under a pause too) is not.

A check that is slow (6.0.0 KI-432): the settings give each hook a limit (90 seconds the guards, 60 the others). At the limit
Claude Code ends the hook and says only "timed out", so the programs of this folder stop by themselves GIVE_UP seconds earlier and say
what to do: the computer is busy, run it again (in_time). As at the platform's limit the call does not go through (reading does); a Stop
that was not checked is sent back once, and goes the next time.
"""
import contextlib
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import threading

HERE = pathlib.Path(__file__).resolve().parent
EVENTS = ("Stop", "PreToolUse")
PASS = re.compile(r"^[A-Z][A-Z_]*: PASS\b")
FOR_USER = "STOP_GATE: RUNNING "  # KI-638: his alone; the model is not woken to say it again
FOR_MODEL = "HINT H-386: "  # KI-645: programs still running, often on purpose; the user got the line and one more answer to it under each report
MOST_LINES = 3
LIMIT, GIVE_UP = 60, 10  # KI-432: "timeout" of these hooks in the settings (setup_project_settings.py), and how much earlier they end
TOLD, KEEP_SESSIONS, KEEP_LINES = "told_cld.json", 20, 60
READS = ("Read", "Glob", "Grep", "LS", "NotebookRead", "WebSearch", "WebFetch")  # go on under a pause nobody can check
STOP_HEAD = "停下時的提醒（不是擋下；該處理就處理，不適用就直接結束，不用重寫剛才的回覆）：\n"
BOX_HEAD = "上一次停下時的提醒（使用者看得到，你當時收不到）："


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---- what a conversation has been told ---------------------------------------------------------------------------

def tools_beside(tool):
    """The installed tools folder: the tool's own, or DIRECTOR/tools two folders above this file."""
    return next((d for d in (pathlib.Path(tool).parent, HERE.parent.parent / "tools") if (d / "notices.py").is_file()), None)


def own_project(box):
    """KI-637: the state folder of the project whose settings started this hook (--config), for a conversation that stands in a folder of no project
    at the moment; None without --config."""
    config = next((pathlib.Path(b) for a, b in zip(sys.argv, sys.argv[1:]) if a == "--config"), None)
    return box.home(config.parent) if config is not None and config.is_file() else None


def mailbox(call, tool):
    """(notices module, the project's state folder), or (None, None): no project here, or a sample run of the install."""
    try:
        folder = tools_beside(tool)
        if folder is None or os.environ.get("DW_HOOK_SAMPLE"):
            return None, None
        box = load(folder / "notices.py", "dw_cld_notices")
        state = box.home(call.get("cwd") or ".") or own_project(box)
        return (box, state) if state is not None else (None, None)
    except Exception:  # noqa: BLE001 - no memory: the answer says more, never less
        return None, None


def keys(line):
    """(the line itself, the line without its numbers), as digests."""
    return [hashlib.sha256(text.encode("utf-8")).hexdigest()[:12] for text in (line, re.sub(r"\d+", "#", line))]


def told(state, session):
    try:
        data = json.loads((pathlib.Path(state) / TOLD).read_text(encoding="utf-8"))
        return [x for x in data.get(session) or [] if isinstance(x, str)]
    except (OSError, ValueError, AttributeError, TypeError):
        return []


def tell(box, state, session, lines):
    """Remember that SESSION got LINES. Not written: it is told again, never less."""
    if state is None or not lines:
        return
    try:
        try:
            data = json.loads((pathlib.Path(state) / TOLD).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        data = data if isinstance(data, dict) else {}
        old = data.pop(session, None)
        have = [x for x in old if isinstance(x, str)] if isinstance(old, list) else []
        data[session] = list(dict.fromkeys([*have, *(k for line in lines for k in keys(line))]))[-2 * KEEP_LINES:]
        folder = pathlib.Path(box.__file__).parent
        load(folder / "_runtime.py", "dw_cld_runtime").ready_state_dir(pathlib.Path(state))
        load(folder / "_common.py", "dw_cld_common").write_json_atomic(
            pathlib.Path(state) / TOLD, dict(list(data.items())[-KEEP_SESSIONS:]))
    except Exception:  # noqa: BLE001 - see the docstring
        pass


# ---- a check that is broken --------------------------------------------------------------------------------------

def not_checked(call, tool, why, effect):
    """One NOT_CHECKED line for the model: with the reason and the repair the first time in this conversation, short after."""
    name, call = pathlib.Path(tool).name, call if isinstance(call, dict) else {}
    session, (box, state) = str(call.get("session_id") or "-"), mailbox(call, tool)
    mark, short = f"NOT_CHECKED {name} {why}", f"NOT_CHECKED {name} 還是壞的：{effect}。"
    if state is not None and keys(mark)[1] in told(state, session):
        return short
    tell(box, state, session, [mark, short])
    director = HERE.parent.parent if HERE.parent.name == "adapters" else pathlib.Path(tool).parent.parent
    repo = str(call.get("cwd") or director.parent).replace("\\", "/")
    return (f"NOT_CHECKED {name}（{why}）：{effect}。壞的是檢查工具，不是你的指令。修法（由你執行）："
            f'python -I -X utf8 "<DW rules checkout>/tools/install.py" install --to "{director.as_posix()}/tools" --execute，再跑 '
            f'python -I -X utf8 "<DW rules checkout>/adapters/claude/hooks.py" apply --repo "{repo}" '
            f'--tools "{director.as_posix()}/tools"；回報時寫明這項沒查。')


def big_work(call, argv):
    """What runtime.usage.heavy_patterns of the project (else the default of the base) names in this call, or None. Reading
    and saving are never it. A list that cannot be read stops every command but reading, saving and the repair."""
    given = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    command = next((given[k] for k in ("command", "cmd", "script") if isinstance(given.get(k), str)), None)
    if call.get("tool_name") in (*READS, "Write", "Edit", "MultiEdit", "NotebookEdit"):
        return None
    folder, text = tools_beside(argv[0]), command if command is not None else json.dumps(given, ensure_ascii=False)
    try:
        if load(folder / "pause_ctl.py", "dw_cld_pause").shared_pause_verdict(call):
            return None  # what goes on under a pause: reading, git add / commit
        guard = load(folder / "hook_guard.py", "dw_cld_guard")
        shell = "powershell" if call.get("tool_name") == "PowerShell" else "bash"
        commands = list(guard.simple_commands(guard.FD_DUP.sub(" ", text), shell)) if command else []
        if commands and not guard.has_redirect(command, shell) and all(guard.only_text(n, r, command) for n, r in commands):
            return None  # cat, grep, git log: reading
    except Exception:  # noqa: BLE001 - not known to be reading or saving
        pass
    given_config = next((pathlib.Path(b) for a, b in zip(argv, argv[1:]) if a == "--config"), None)
    base = pathlib.Path(call.get("cwd") or ".")
    config = next((p for p in (given_config, base / "director_work.json", base / "DIRECTOR" / "director_work.json",
                               HERE.parent.parent / "director_work.json") if p is not None and p.is_file()), None)
    patterns = None
    try:
        patterns = json.loads(config.read_text(encoding="utf-8-sig"))["runtime"]["usage"]["heavy_patterns"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        try:
            patterns = load(folder / "_runtime.py", "dw_cld_runtime").DEFAULTS["usage"]["heavy_patterns"]
        except Exception:  # noqa: BLE001 - see the docstring
            pass
    if patterns is None:
        fix = re.search(r"tools[\\/]install\.py\"? install\b|adapters[\\/]claude[\\/]hooks\.py\"? apply\b", text)
        return None if fix or command is None else "讀不到大工作清單"
    return next((p for p in patterns if isinstance(p, str) and re.search(p, text, re.I)), None)


def broken(event, call, argv, why):
    """The answer for a tool that did not check anything."""
    tool = argv[0]
    if event == "Stop":
        return stop_answer(call, tool, [not_checked(call, tool, why, "這次停下沒有查")])
    flag = next((pathlib.Path(b) for a, b in zip(argv, argv[1:]) if a == "--flag"), None)
    paused = flag is not None and flag.exists()
    if paused and call.get("tool_name") not in READS:
        line = not_checked(call, tool, why, f"專案暫停中（{flag.as_posix()} 還在），分不出這個動作能不能放行，所以先擋；讀檔照常")
        return pre_answer(permissionDecision="deny", permissionDecisionReason=line + " 要解除暫停由使用者決定。")
    big = big_work(call, argv) if pathlib.Path(tool).name == "usage_line.py" else None
    if big:
        line = not_checked(call, tool, why, f"查不到額度，登記過的大工作先停（{big}）；讀檔、存檔、git add／commit 和其他工作照常")
        return pre_answer(permissionDecision="deny", permissionDecisionReason=line)
    return pre_answer(additionalContext=not_checked(call, tool, why, "這個動作沒有查就放行，工作可以繼續"))


def in_time(seconds, answer):
    """6.0.0 KI-432: after SECONDS this process says ANSWER() -> (stdout, stderr, exit code) and ends. The timer: cancel() it when the work is done.
    6.1.0 (KI-556): the seconds count from the start of the process, as in the base's guard: on a busy PC the first line of Python comes late."""
    with contextlib.suppress(Exception):  # the tools of an older version have no under_way(): counted from now, as before
        seconds = max(1, seconds - load(HERE.parent.parent / "tools" / "safe_hook_guard.py", "dw_cld_under_way").under_way())
    def end():
        out, err, code = answer()
        for stream, text in ((1, out), (2, err)):
            if text:
                os.write(stream, (text + "\n").encode("utf-8"))
        os._exit(code)
    timer = threading.Timer(seconds, end)
    timer.daemon = True
    timer.start()
    return timer


def busy(name, seconds, effect):
    """The sentence for a check that was not ready in time."""
    return f"BUSY {name} 在 {seconds} 秒內沒有查完，多半是電腦忙，不是你的指令有錯：{effect}"


def late(event, call, tool):
    """The answer when TOOL is not ready in time."""
    name, seconds = pathlib.Path(tool).name, LIMIT - GIVE_UP
    if event == "Stop":
        line = busy(name, seconds, "收工檢查沒有做完。")
        return {"systemMessage": line} if call.get("stop_hook_active") else {"decision": "block", "reason": line + "再結束一次，就會重查。"}
    if call.get("tool_name") in READS:
        return pre_answer(additionalContext=busy(name, seconds, "讀取照常，這次沒有查。"))
    return pre_answer(permissionDecision="deny", permissionDecisionReason=busy(name, seconds, "這個動作先沒有做。同一個動作再跑一次就好。"))


# ---- the answers -------------------------------------------------------------------------------------------------

def pre_answer(**fields):
    return {"hookSpecificOutput": dict({"hookEventName": "PreToolUse"}, **fields)}


def rank(line):
    return 0 if line.startswith("NOT_CHECKED") else 2 if line.startswith("~ ") else 1


def parts(line):
    """6.0.0 (KI-486): what of a stop_gate.py line is for the model, one thing each, as stop_gate.py puts it in the box itself: without the reason
    why the turn may end, which is for the user only. Another line is one thing."""
    found = re.match(r"STOP_GATE: (?:BLOCK|REMIND) (\(already blocked once\) )?(.+)", line)
    if not found:
        return [line]
    rows = [row.strip() for row in found[2].split(" | ") if row.strip()]
    return rows if found[1] or line.startswith("STOP_GATE: BLOCK") or len(rows) < 2 else rows[1:]


def first_time(call):
    """True once for each conversation, whatever folder it stands in (KI-637). The box cannot be written here, so the mark is a file in the temporary folder; no mark can be left: True."""
    name = hashlib.sha256(str(call.get("session_id") or "-").encode("utf-8")).hexdigest()[:20]
    try:
        with open(pathlib.Path(tempfile.gettempdir()) / f"dw-not-kept-{name}", "x", encoding="utf-8"):
            return True
    except FileExistsError:
        return False
    except OSError:
        return True


def stop_answer(call, tool, lines):
    """The answer of a Stop with reminder LINES (see the top of this file); with none, the box forgets the old ones."""
    session, (box, state) = str(call.get("session_id") or "-"), mailbox(call, tool)
    his = [line for line in lines if line.startswith(FOR_USER)]
    lines, stem = sorted((line for line in lines if line not in his), key=rank), pathlib.Path(tool).stem
    mine, base = f"stop:{stem}:{session}", f"stop:{session}" if stem == "stop_gate" else None  # stop_gate posts its own text
    entries = box.read_box(state) if box else {}
    handed = "\n".join(e.get("text", "") for e in (entries.get(mine) or {}, entries.get(base) or {})
                       if session in (e.get("given") or []))
    tell(box, state, session, [line for line in lines if line in handed or all(row in handed for row in parts(line))])
    known = told(state, session) if state is not None else []
    fresh = [line for line in lines if keys(line)[1] not in known]
    now = [] if call.get("stop_hook_active") is True else [line for line in fresh if not line.startswith(FOR_MODEL)][:MOST_LINES]
    wait = [line for line in lines if line not in now and keys(line)[0] not in known]
    kept = keep(box, state, session, mine, base, wait, bool(now), known)
    if wait and not kept and call.get("stop_hook_active") is not True:
        now, wait = fresh, []
    tell(box, state, session, now)
    value = {}
    if now:
        more = f"\n（還有 {len(wait)} 則，下一次呼叫工具時給你）" if wait else ""
        value["hookSpecificOutput"] = {"hookEventName": "Stop", "additionalContext": STOP_HEAD + "\n".join(now) + more}
    seen = his + [line for line in lines if not line.startswith(FOR_MODEL) or wait and not kept]
    if seen:  # the user sees all of it, whatever the model gets (5.1.0), but what is for the model alone
        value["systemMessage"] = "\n".join(seen) + (
            f"\nNOT_KEPT 這段只有使用者看得到：{'信箱寫不進去' if box else '現在的資料夾不屬於裝了 DIRECTOR-WORK 的專案，沒有信箱'}，沒辦法轉給 Claude（這個對話只說這一次）" if wait and not kept and first_time(call) else "")
    return value


def keep(box, state, session, mine, base, wait, now_given, known=()):
    """Put WAIT in the box for the next tool call, without what is there already or was in the reason of a block (KNOWN). True when it is
    there (or there is nothing to put)."""
    if box is None:
        return not wait
    try:
        there = (box.read_box(state).get(base) or {}).get("text", "") if base else ""
        if now_given and base:
            box.given(state, session, [base])  # told now, or in WAIT below
            there = ""
        left = "\n".join(line for line in wait if any(row not in there and keys(row)[0] not in known for row in parts(line)))
        box.post(state, mine, BOX_HEAD + left if left else "", session=session)
        return not left or left[:200] in (box.read_box(state).get(mine) or {}).get("text", "")
    except Exception:  # noqa: BLE001 - the caller says that it is not kept
        return not wait


def with_sent_mail(value, call, tool):
    """VALUE with the messages of this conversation that did not arrive (sent_mail.py), for the user."""
    path = HERE / "sent_mail.py"
    try:
        lines = load(path, "dw_cld_sent_mail").at_stop(call)
    except Exception as error:  # noqa: BLE001 - said, and the stop goes on
        lines = [not_checked(call, path, type(error).__name__, "寄出的訊息有沒有送達，這次沒有查")]
        box, state = mailbox(call, tool)
        with contextlib.suppress(Exception):  # the user is told below, whatever the box does
            box.post(state, f"sent_mail:{call.get('session_id') or '-'}", lines[0], session=str(call.get("session_id") or "-"))
    if not lines:
        return value
    value = dict(value or {})
    value["systemMessage"] = "\n".join(x for x in (value.get("systemMessage"), *lines) if x)
    return value


def answer(event, code, out, err, call, argv):
    """The JSON value for Claude Code from the base tool's (exit code, stdout, stderr), or None for nothing."""
    try:
        own = json.loads(out) if out.strip() else None
    except ValueError:
        own = None
    if code not in (0, 2):
        last = next((line.strip() for line in reversed((err or out).splitlines()) if line.strip()), "沒有說原因")
        return broken(event, call, argv, f"結束碼 {code}：{last[:160]}")
    said = code == 0 and event == "Stop" and isinstance(own, dict) and set(own) == {"systemMessage"}
    if code == 0 and isinstance(own, dict) and not said:
        return own
    text = str(own["systemMessage"]) if said else out
    notes = [line.rstrip() for line in text.splitlines() if line.strip() and not PASS.match(line)]
    if code == 2:
        reason = "\n".join(part for part in (err.strip(), "\n".join(notes)) if part) or "blocked (the tool gave no reason)"
        if event == "Stop":
            session, (box, state) = str(call.get("session_id") or "-"), mailbox(call, argv[0])
            tell(box, state, session, [row for line in reason.splitlines() for row in parts(line)])  # the model reads this now
            return {"decision": "block", "reason": reason}
        return pre_answer(permissionDecision="deny", permissionDecisionReason=reason)
    if event == "Stop":
        return stop_answer(call, argv[0], notes)
    return pre_answer(additionalContext="\n".join(notes)) if notes else None


def main(argv):
    if len(argv) < 3 or argv[0] != "--event" or argv[1] not in EVENTS:
        sys.stderr.write("usage: hook_json.py --event Stop|PreToolUse <base tool .py> [arguments ...]\n")
        return 1
    event, tool = argv[1], argv[2:]
    raw = sys.stdin.buffer.read()
    try:
        pairing = load(HERE / "pairing.py", "dw_cld_pairing")
        raw = pairing.hook_input(raw, pathlib.Path(tool[0]).parent)
        done = pairing.hand_over(  # KI-422: the tools of the version before are back
            pathlib.Path(__file__).name, pathlib.Path(tool[0]).parent, argv, raw)
    except Exception:  # noqa: BLE001 - it only looks for a kept version; without it this one works
        done = None
    if done is not None:
        return done
    try:
        call = json.loads(raw)  # bytes: json knows a byte order mark and UTF-16
    except ValueError:
        call = None
    call, err = call if isinstance(call, dict) else {}, ""
    if not pathlib.Path(tool[0]).is_file():
        value = broken(event, call, tool, "找不到檔案")
    else:
        try:
            quick = [str(p) for p in [pathlib.Path(tool[0]).with_name("fast_start.py")] if p.is_file()]  # 6.1.0 KI-517: the same tool, sooner
            child = subprocess.Popen([sys.executable, "-I", "-X", "utf8", *quick, *tool], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError as error:
            value = broken(event, call, tool, f"啟動不了：{type(error).__name__}")
        else:
            def stopped():
                child.kill()
                return json.dumps(late(event, call, tool[0])), "", 0
            timer = in_time(LIMIT - GIVE_UP, stopped)
            out, said = child.communicate(raw)
            timer.cancel()
            err = said.decode("utf-8", "replace")
            value = answer(event, child.returncode, out.decode("utf-8", "replace"), err, call, tool)
            err = "" if child.returncode == 2 else err
    # 6.1.0 (KI-628): a block is said at once; the messages that did not arrive are looked up at the stop after it
    if event == "Stop" and pathlib.Path(tool[0]).stem == "stop_gate" and not os.environ.get("DW_HOOK_SAMPLE") and (value or {}).get("decision") != "block":
        value = with_sent_mail(value, call, tool[0])
    if value:
        sys.stdout.write(json.dumps(value) + "\n")
    sys.stderr.write(err)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
