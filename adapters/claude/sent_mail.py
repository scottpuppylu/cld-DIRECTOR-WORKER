#!/usr/bin/env python3
"""Claude Code adapter, 6.0.0 KI-424: sent is not received. A message to another conversation can sit in a queue until that
conversation ends its whole turn; the sender was told "queued" and went on as if the work had started.

This file is the only one here that knows how Claude Code keeps conversations. It is a library of the hooks, and a command:
  python -I -X utf8 <D>/adapters/claude/sent_mail.py list                         every message kept, with its state
  python -I -X utf8 <D>/adapters/claude/sent_mail.py drop ID --why TEXT           this one needs no sending again

  stuck(call)      before sending (spec_gate_hook.py): the recipient is a `local_...` conversation number, and the message does
                   not say 等整輪結束再讀 -> why it stops and the name to use. Only the recipient field is looked at, and that
                   one agreed sentence; nothing here reads what a message means, and no other sentence may be added.
  note(call)       after sending (post_tool_hook.py): one row in the book.
  look(state)      find out which rows arrived.
  report(...)      the lines for the sender.

The book: <DIRECTOR>/.dw_state/sent_messages.json, {"schema", "rows": [...], ...}. A row has the fingerprint of the text (never
the text), the recipient, the time and the state; tools/status_gen.py of the base may read it:
  已寄      sent, nothing found yet, less than DUE seconds ago
  已送達    the text stands in the recipient's transcript as something it was given (attachment or user line)
  沒送達    DUE seconds passed, the transcript was read from the time of sending on, and it is not there. Looked at again later
  沒查      cannot be told: no transcript found, or one this file does not understand, or it does not reach back to the time
            of sending (a conversation that goes on in a new file starts with a summary), or the recipient was compacted
            right after the sending and a moment ago. Never counted as arrived, never as lost
A line `queue-operation` (enqueue) only says that the message waits: it is no arrival.

Who the recipient is comes from <CLAUDE_CONFIG_DIR or ~/.claude>/sessions/*.json (the running conversations: name, number, pipe,
transcript id), for a subagent from the answer of the tool. A message the tool itself refused is not kept: the sender was told.
Everything outside the book is only read. Standard library only.
"""
import argparse
import contextlib
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
BOOK, SCHEMA = "sent_messages.json", "dw-sent-messages/1"
SENT, ARRIVED, LOST, UNKNOWN = "已寄", "已送達", "沒送達", "沒查"
SEND_TOOLS = re.compile(r"^(?:SendMessage|mcp__.*send_message)$")  # as rule_hints.SEND_TOOLS of the base
WAITS = "等整輪結束再讀"
DUE = 600          # seconds: after this a message that is not there is called lost
LOOK_EVERY = 600   # seconds between two looks during the work; a row that has just become due is looked at once
KEEP_SECONDS = 7 * 86400
MOST_ROWS = 400
MOST_BYTES = 256 * 1024 * 1024  # of transcripts, in one look
NUMBER = re.compile(r"local_[0-9a-f-]{8,}")  # a conversation number of Claude Desktop, not a name or a mail address
AGENT = re.compile(r"a[0-9a-f]{12,}")
# 6.0.0 KI-402: what the Director does about a row that cannot be told
NEXT_UNKNOWN = ("下一步：跑 ListAgents 找到對方，用「名字 [ref]」問一句「<那件事> 收到了嗎」；對方說沒有就把原文再寄一次；"
                "已經看到對方的回覆或成果，或不重要，跑 sent_mail.py drop <編號> --why <原因>")
OTHER_PROOF = "換工具或換做法的派工：完成條件寫一個只有新做法才做得出的檔案，不然對方照舊做法也交得了件（由你判斷，這裡不檢查；每個對話只說一次）。"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def config_dir():
    return pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude")


def clean(text):
    return str(text or "").replace("\r\n", "\n").strip()


def digest(text):
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


def seconds(stamp):
    """An ISO time as seconds, or None."""
    try:
        return datetime.datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def iso(when):
    return datetime.datetime.fromtimestamp(when).astimezone().isoformat(timespec="seconds")


# ---- who is who --------------------------------------------------------------------------------------------------

def people():
    """[{"session", "host", "name", "pipe"}] of the running conversations. A file that cannot be read is left out."""
    out = []
    try:
        files = sorted((config_dir() / "sessions").glob("*.json"))
    except OSError:
        return out
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and isinstance(data.get("sessionId"), str):
            out.append({"session": data["sessionId"], "host": str(data.get("hostSessionId") or ""),
                        "name": str(data.get("name") or ""), "pipe": str(data.get("messagingSocketPath") or "")})
    return out


def found_as(to, known):
    """The running conversations an address means: a number, a uds pipe, or a name with or without its [ref]."""
    to = str(to or "").strip()
    if NUMBER.fullmatch(to):
        return [p for p in known if p["host"] == to]
    if to.startswith("uds:"):
        return [p for p in known if p["pipe"] and p["pipe"].lower() == to[4:].lower()]
    bare = re.sub(r"\s*\[[^\[\]]*\]$", "", to)
    return [p for p in known if p["name"] and p["name"] in (to, bare)] if to else []


def address(given):
    """The recipient field of a send tool."""
    return str(given.get("to") or given.get("session_id") or "") if isinstance(given, dict) else ""


def stuck(call):
    """Why this message must not be sent as it is, or None (see the top of this file)."""
    given = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    if not SEND_TOOLS.match(str(call.get("tool_name") or "")) or not NUMBER.fullmatch(address(given)) \
            or WAITS in str(given.get("message") or ""):
        return None
    known = people()
    names = {p["name"] for p in found_as(address(given), known) if p["name"]}
    name = names.pop() if len(names) == 1 else ""
    use = (f"這個對話現在叫「{name}」，SendMessage 改寄給這個名字" if name and len(found_as(name, known)) == 1
           else "先跑 ListAgents，SendMessage 改寄給「名字 [ref]」")
    return ("收件人用的是 local_ 對話編號：對方正在忙時，這種寄法要等它整輪做完才會收到，派出去的事其實沒有人在做。"
            f"{use}，它下一步就會收到。對方不在名單上，或真的可以等，就在訊息裡加一句「{WAITS}」再寄。")


# ---- the book ----------------------------------------------------------------------------------------------------

def state_folder(call):
    """The project's .dw_state: of the DIRECTOR this file is installed in, at any depth, else of the folder the call runs in; or None."""
    director = HERE.parent.parent
    if HERE.parent.name == "adapters" and not (HERE / "selftest_claude.py").is_file() and (director / "tools").is_dir():
        try:  # KI-637: installed as <DIRECTOR>/dw_tools/<version>, the book was kept in the folder of the version and the next one did not see it
            state = tool("notices").home(director)
        except Exception:  # noqa: BLE001 - the tools there do not load: the folder above them, as before
            state = None
        return state if state is not None and state.parent in (director, *director.parents) else director / ".dw_state"
    cwd = call.get("cwd")
    return tool("notices").home(cwd) if isinstance(cwd, str) and cwd else None


def tool(name):
    """A module of the base tools beside this adapter."""
    return load(HERE.parent.parent / "tools" / f"{name}.py", f"dw_cld_mail_{name}")


def read_book(state):
    """The book; {} when there is none. One that is there and cannot be read is an error, not an empty book."""
    path = pathlib.Path(state) / BOOK
    if not path.is_file():
        return {"schema": SCHEMA, "rows": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("rows"), list):
        raise ValueError(f"{BOOK} is not a book of sent messages")
    return data


@contextlib.contextmanager
def locked(state):
    """Two hooks may write at the same time (parallel calls, several conversations): one after the other."""
    folder = tool("_runtime").ready_state_dir(pathlib.Path(state))
    path, began = folder / (BOOK + ".lock"), time.time()
    while True:
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except (FileExistsError, PermissionError):  # Windows: PermissionError while the other one is taking it away
            try:
                old = time.time() - path.stat().st_mtime > 15
            except OSError:
                old = False
            if old:  # its hook was ended half way
                with contextlib.suppress(OSError):
                    path.unlink()
            elif time.time() - began > 5:
                raise TimeoutError(f"{path.name} is held by another hook")
            time.sleep(0.02)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            path.unlink()


def change(state, edit):
    """Read the book, edit(book), write it; one hook at a time."""
    with locked(state):
        book = read_book(state)
        out = edit(book)
        rows = book["rows"]
        while len(rows) > MOST_ROWS:  # what arrived goes first
            rows.remove(next((r for r in rows if r.get("state") == ARRIVED), rows[0]))
        tool("_common").write_json_atomic(pathlib.Path(state) / BOOK, book)
        return out


def answer_of(call):
    """The answer of the send tool as one object: SendMessage gives it as it is, an MCP tool as text."""
    given = call.get("tool_response")
    if isinstance(given, dict) and "content" not in given:
        return given
    parts = given.get("content") if isinstance(given, dict) else given
    text = parts if isinstance(parts, str) else "\n".join(
        str(p.get("text") or "") for p in parts if isinstance(p, dict)) if isinstance(parts, list) else ""
    try:
        inner = json.loads(text)
    except ValueError:
        inner = None
    out = dict(inner) if isinstance(inner, dict) else {"message": text}
    if isinstance(given, dict) and given.get("isError"):
        out["success"] = False
    return out


def note(call, state, now=None):
    """Keep one row for a message that was sent. The row, or None: nothing was sent, or it went to the sender's own Director."""
    given, answer = call.get("tool_input"), answer_of(call)
    to, text = address(given), clean((given or {}).get("message") if isinstance(given, dict) else "")
    if not to or not text or answer.get("success") is False or call.get("hook_event_name") == "PostToolUseFailure":
        return None
    if call.get("tool_name") != "SendMessage" and not NUMBER.fullmatch(to):
        return None  # a mail or chat service that has a send_message of its own
    now = time.time() if now is None else now
    pin = answer.get("pin") if isinstance(answer.get("pin"), dict) else {}
    agent = str(answer.get("resumedAgentId") or pin.get("id") or (to if AGENT.fullmatch(to) else ""))
    if to == "main" and call.get("agent_id"):
        return None  # a subagent to the conversation that started it: the same program hands it over
    took = call.get("duration_ms")
    who = [] if agent else found_as(to, people())
    row = {"id": "", "fp": digest(text), "size": len(text), "to": to, "at": iso(now), "state": SENT,
           "name": who[0]["name"] if who else to, "session": str(call.get("session_id") or "-"),
           "since": iso(now - 5 - (took / 1000 if isinstance(took, (int, float)) and took >= 0 else 60)),
           "readers": [p["session"] for p in who], "host": who[0]["host"] if len(who) == 1 else ""}
    row.update({k: v for k, v in (("agent", agent), ("msg_id", answer.get("msg_id"))) if isinstance(v, str) and v})
    if WAITS in text:
        row["waits"] = True

    def add(book):
        book["last"] = int(book.get("last") or 0) + 1
        row["id"] = f"M-{book['last']}"
        book["rows"].append(row)
        first = bool(row["readers"] or row.get("agent")) and row["session"] not in (book.get("told") or [])  # to a known worker
        book["told"] = [*(book.get("told") or []), *([row["session"]] if first else [])][-40:]
        return first
    row = dict(row, first=change(state, add))
    return row


# ---- did it arrive? ----------------------------------------------------------------------------------------------

def file_of(row, reader):
    """The transcript of one recipient, or None: the newest one with its id (a project folder may have been moved)."""
    projects, found = config_dir() / "projects", []
    try:
        folders = os.listdir(projects)
    except OSError:
        return None
    for folder in folders:  # a project folder that is a link is followed (KI-284)
        path = (projects / folder / row["session"] / "subagents" / f"agent-{reader}.jsonl" if row.get("agent")
                else projects / folder / f"{reader}.jsonl")
        with contextlib.suppress(OSError):
            found.append((path.stat().st_mtime, str(path)))
    return pathlib.Path(max(found)[1]) if found else None


def whole_lines(handle):
    for raw in handle:
        if raw.endswith(b"\n"):
            yield raw


def start_before(path, when):
    """(byte offset, reaches back): a place in the file that lies before the time WHEN. False: its first line is younger."""
    size, step = os.path.getsize(path), 1024 * 1024
    with open(path, "rb") as handle:
        while True:
            at = max(0, size - step)
            handle.seek(at)
            if at:
                handle.readline()
            begin = handle.tell()
            for raw in whole_lines(handle):
                stamp = seconds((entry_of(raw) or {}).get("timestamp")) if b'"timestamp"' in raw else None
                if stamp is not None:
                    if stamp <= when:
                        return begin, True
                    break
            if at == 0:
                return 0, False
            step *= 4


def entry_of(raw):
    try:
        data = json.loads(raw.decode("utf-8", "surrogatepass"))
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def plain(content):
    if isinstance(content, str):
        return content
    return "\n".join(str(p.get("text") or "") for p in content if isinstance(p, dict)) if isinstance(content, list) else ""


def given_to(entry):
    """What a transcript line shows the conversation was given by another one: {"when", "texts", "ids"}; {"when", "odd": True}
    for a line that carries such a message in a form this file does not know; None for any other line."""
    kind, when = entry.get("type"), seconds(entry.get("timestamp"))
    attached = entry.get("attachment") if isinstance(entry.get("attachment"), dict) else {}
    if kind == "attachment" and attached.get("type") == "queued_command":
        origin, body = attached.get("origin"), plain(attached.get("prompt"))
    elif kind == "user" and entry.get("toolUseResult") is None:
        origin, body = entry.get("origin"), plain((entry.get("message") or {}).get("content")
                                                  if isinstance(entry.get("message"), dict) else "")
    else:
        return None
    origin = origin if isinstance(origin, dict) else {}
    if origin.get("kind") == "coordinator":  # a subagent gets the bare text, or one between two sentences of the host
        inner = body.split("\n", 1)[-1].rsplit("\n\n", 1)[0]
        return {"when": when, "texts": [body] if kind == "attachment" else [body, inner], "ids": []}
    if origin.get("kind") != "peer":
        return {"when": when, "odd": True} if body.lstrip().startswith("<cross-session-message") else None
    members = [m for m in origin.get("members") or [] if isinstance(m, dict)] if isinstance(origin.get("members"), list) else []
    texts = [b for b in [origin.get("body"), *(m.get("body") for m in members)] if isinstance(b, str)]
    if not texts or when is None:
        return {"when": when, "odd": True}
    return {"when": when, "texts": texts, "ids": [str(m.get("msg_id")) for m in [origin, *members] if m.get("msg_id")]}


def same(row, seen):
    """Is this the message of the row? Its number, or its text; the host may add a tagged note of its own under the text."""
    if row.get("msg_id") and row["msg_id"] in seen["ids"]:
        return True
    for text in seen["texts"]:
        text = clean(text)
        rest = text[row["size"]:]
        if digest(text[:row["size"]]) == row["fp"] and (not rest or rest[0] == "\n" and rest.lstrip().startswith("<")):
            return True
    return False


def events(path, start, most):
    """([what the conversation was given, and when it was compacted], the byte after the last line read, all read)."""
    out, at = [], start
    with open(path, "rb") as handle:
        handle.seek(start)
        for raw in whole_lines(handle):
            at += len(raw)
            if b'"api-request' in raw[:400]:  # a copy of what was sent to the model
                pass
            elif any(word in raw for word in (b'"peer"', b'"coordinator"', b"cross-session-message", b'"compact_boundary"')):
                entry = entry_of(raw)
                if entry is None:
                    out.append({"when": None, "odd": True})
                elif entry.get("subtype") == "compact_boundary":
                    out.append({"when": seconds(entry.get("timestamp")), "compact": True})
                else:
                    seen = given_to(entry)
                    out += [seen] if seen else []
            if at - start > most:
                return out, at, False
    return out, at, True


def look(state, now=None, force=False):
    """Bring the states up to date. Without force only when the last look is old, or a row has just become due."""
    now = time.time() if now is None else now
    book = read_book(state)

    def age(row):
        return now - (seconds(row.get("at")) or 0)
    old = [r for r in book["rows"] if age(r) > KEEP_SECONDS]
    open_rows = [r for r in book["rows"] if r.get("state") in (SENT, LOST, UNKNOWN) and r not in old]
    due = any(r["state"] == SENT and age(r) >= DUE for r in open_rows)
    if not open_rows or not (force or due or now - float(book.get("looked") or 0) >= LOOK_EVERY):
        return book
    known, wanted, files = people(), {}, {}
    for row in open_rows:
        ids = [row["agent"]] if row.get("agent") else [*row.get("readers", ()), *(
            p["session"] for p in found_as(row.get("host") or ("" if row.get("readers") else row["to"]), known))]
        row["readers"] = list(dict.fromkeys(ids))
        row["why"] = "" if ids else "這台電腦上找不到收件人的對話紀錄"
        for reader in row["readers"]:
            path = None
            try:
                if (row["session"], reader) not in files:
                    files[row["session"], reader] = file_of(row, reader)
                path = files[row["session"], reader]
                if path is not None and reader not in row.setdefault("read", {}):
                    row["read"][reader], reaches = start_before(path, seconds(row["since"]))
                    if not reaches:
                        row["odd"] = "對方的紀錄從寄出之後才開始（換了檔或壓縮過，前面只剩摘要）"
            except OSError:
                path = None
            if path is None:
                row["why"] = "找不到或打不開收件人的對話紀錄"
            else:
                wanted.setdefault(path, []).append((row, reader))
    left, sizes = MOST_BYTES, {path: os.path.getsize(path) for path in wanted}
    for path, rows in sorted(wanted.items(), key=lambda x: sizes[x[0]] - min(row["read"][reader] for row, reader in x[1])):
        size = sizes[path]
        for row, reader in rows:
            if row["read"][reader] > size:  # shorter than it was: not the file that was read
                row["read"][reader], row["odd"] = 0, "對方的紀錄變短了，不是原來那一份"
        start = min(row["read"][reader] for row, reader in rows)
        try:
            seen, end, done = events(path, start, max(left, 1))
        except OSError:
            for row, _ in rows:
                row["why"] = "找不到或打不開收件人的對話紀錄"
            continue
        left -= end - start
        for row, reader in rows:
            since = seconds(row["since"])
            row["read"][reader] = max(row["read"][reader], end)
            for one in seen:
                if one["when"] is not None and one["when"] < since:
                    continue
                if one.get("odd"):
                    row["odd"] = "對方的紀錄裡有看不懂的來信格式"
                elif one.get("compact"):
                    row.setdefault("compacted", iso(one["when"] or now))
                elif row["state"] != ARRIVED and same(row, one):
                    row.update(state=ARRIVED, got=iso(one["when"]))
            if not done:
                row["why"] = "對方的紀錄太長，這次還沒讀完"
    for row in open_rows:
        if row["state"] != ARRIVED and age(row) >= DUE:
            packed = seconds(row.get("compacted")) or 0  # the first time after the sending; later ones cannot hide it
            just = now - packed < DUE and packed - now + age(row) < DUE
            row["why"] = row["why"] or row.get("odd") or ("對方剛壓縮，內容可能在摘要裡" if just else "")
            row["state"] = UNKNOWN if row["why"] else LOST
        if not row.get("why") or row["state"] in (ARRIVED, SENT):
            row.pop("why", None)
    judged, gone = {r["id"]: r for r in open_rows}, {r["id"] for r in old}

    def put(newer):
        newer["rows"] = [r if r.get("state") == ARRIVED or r.get("dropped") else judged.get(r["id"], r)
                         for r in newer["rows"] if r["id"] not in gone]
        newer["looked"] = now
        return newer
    return change(state, put)


# ---- what the sender is told -------------------------------------------------------------------------------------

def by_name(rows, most=6):
    groups = {}
    for row in rows:
        groups.setdefault(row.get("name") or row["to"], []).append(f"{row['id']} {row['at'][11:16]}")
    return "；".join(f"{name[:24]} {len(at)} 則（{'、'.join(at[:most])}{'…' if len(at) > most else ''}）" for name, at in groups.items())


def report(book, session):
    """The lines about what SESSION sent and is not known to have arrived; [] when there is nothing to say."""
    mine = [r for r in book["rows"] if r.get("session") == session and not r.get("dropped")]
    lost = [r for r in mine if r["state"] == LOST and not r.get("waits")]
    waits = [r for r in mine if r["state"] == LOST and r.get("waits")]
    unknown = [r for r in mine if r["state"] == UNKNOWN]
    out = []
    if lost:
        out.append(f"SENT_MAIL: {len(lost)} 則沒送達：{by_name(lost)}。寄出不等於收到，這些不能寫「正在做」。改寄：先跑 ListAgents，"
                   "用「名字 [ref]」把同一段話再寄一次；不用再寄的，跑 sent_mail.py drop <編號> --why <原因>")
    if waits:
        out.append(f"~ SENT_MAIL: {len(waits)} 則說好等對方整輪結束，現在還沒送達：{by_name(waits)}")
    if unknown:
        why = "、".join(dict.fromkeys(str(r.get("why") or "") for r in unknown if r.get("why")))
        out.append(f"~ SENT_MAIL: {len(unknown)} 則沒查：{by_name(unknown)}。{why}；不算送到，也不算沒送到，狀態只能寫「已寄，沒查」。{NEXT_UNKNOWN}")
    return out


def tell(state, session, lines):
    """Put the lines in the project's box (tools/notices.py), for the next hook whose text reaches the model; "" takes them away."""
    tool("notices").post(state, f"sent_mail:{session}", "\n".join(lines), session=session)


def after_tool(call, now=None):
    """post_tool_hook.py asks at every tool call, so a project without a Stop hook hears it too: the text for the model or ""."""
    if os.environ.get("DW_HOOK_SAMPLE") or not isinstance(call.get("session_id"), str):
        return ""
    state = state_folder(call)
    sends = bool(SEND_TOOLS.match(str(call.get("tool_name") or "")))
    if state is None or not sends and not (state / BOOK).is_file():
        return ""
    row = note(call, state, now) if sends else None
    first = OTHER_PROOF if row and row["first"] else ""
    session, box = call["session_id"], tool("notices")
    if (state / BOOK).is_file():
        tell(state, session, report(look(state, now), session))
    if call.get("agent_id"):
        return ""  # it is about the conversation, not about the subagent's task
    source = f"sent_mail:{session}"
    text = next((t for s, t in box.waiting(state, session, most=box.KEEP_SOURCES) if s == source), "")
    if text:
        box.given(state, session, [source])
    return "\n".join(x for x in (text, first) if x)


def at_stop(call, now=None):
    """hook_json.py asks when a turn ends: the lines for the user. The model gets the same text with its next tool call."""
    if os.environ.get("DW_HOOK_SAMPLE") or not isinstance(call.get("session_id"), str):
        return []
    state = state_folder(call)
    if state is None or not (state / BOOK).is_file():
        return []
    lines = report(look(state, now, force=True), call["session_id"])
    tell(state, call["session_id"], lines)
    return lines


# ---- the command -------------------------------------------------------------------------------------------------

def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="action", required=True)
    sub.add_parser("list")
    drop = sub.add_parser("drop")
    drop.add_argument("id")
    drop.add_argument("--why", required=True)
    a = ap.parse_args(argv)
    state = state_folder({"cwd": os.getcwd()})
    if state is None or not (state / BOOK).is_file():
        print("SENT_MAIL: 沒有送件帳")
        return 0
    if a.action == "drop":
        def close(book):
            row = next((r for r in book["rows"] if r["id"] == a.id), None)
            if row is not None and a.why.strip():
                row["dropped"] = " ".join(a.why.split())[:200]
            return row
        row = change(state, close)
        if row is None or not row.get("dropped"):
            print(f"SENT_MAIL: NOT_FOUND {a.id}" if row is None else "SENT_MAIL: --why 要寫原因")
            return 2
        print(f"SENT_MAIL: DROPPED {a.id}（{row['state']}）{row['dropped']}")
        return 0
    book = look(state, force=True)
    count = {s: sum(r["state"] == s and not r.get("dropped") for r in book["rows"]) for s in (ARRIVED, SENT, LOST, UNKNOWN)}
    for r in book["rows"]:
        more = f" 不用再寄：{r['dropped']}" if r.get("dropped") else f" {r['why']}" if r.get("why") else ""
        print(f"{r['id']} {r['at']} {r['state']} -> {r.get('name') or r['to']}{more}")
    if count[LOST]:
        print("  沒送達：先跑 ListAgents，用「名字 [ref]」把同一段話再寄一次；不用再寄的，跑 sent_mail.py drop <編號> --why <原因>")
    if count[UNKNOWN]:
        print("  沒查：" + NEXT_UNKNOWN)
    print("SENT_MAIL: " + "、".join(f"{k} {v}" for k, v in count.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
