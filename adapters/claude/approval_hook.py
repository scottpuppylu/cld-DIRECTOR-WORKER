#!/usr/bin/env python3
"""Claude Code adapter (4.0.1+cld.4): the user approves the brief with one line in the chat, no terminal.

  "UserPromptSubmit": [{"hooks": [{"type": "command", "command":
      "<PY> -I -X utf8 <D>/adapters/claude/approval_hook.py --tools <D>/tools --brief <D>/BRIEF.md --director <D>"}]}]

Only the user's own words count. The flow has two halves, so that nothing Claude writes or reads can approve:
  1. this hook (UserPromptSubmit, run by Claude Code with the prompt the user sent) does nothing unless the prompt
     is exactly an approval line:
       核准規格 / 我核准規格 / 同意並核准這份規格 / 核准規格 版次 3 (。! allowed at the end)
       approve spec / I approve the spec / approve spec rev 3 (any case)
     A 版次 given must be the brief's. The brief must pass spec_gate's content check (LOCKED, the user's confirm time
     and words, ...) and must not wash a CHANGED away (reapprove_problem). Then it writes a PENDING record
     <snapshot dir>/<版次>-<sha256>.approval.json (kind, prompt and its sha256, recorded_at, session_id,
     transcript_path, brief sha256 and 版次, verified false) and prints `CLD_SPEC_APPROVAL: PENDING ...` for Claude.
     It never writes a snapshot and always exits 0 (a prompt is never blocked).
  2. the spec gate (spec_gate_hook.py, the next gated call) accepts the record only when the session transcript it
     names (under <CLAUDE_CONFIG_DIR or ~/.claude>/projects/) holds a message typed by the user: type user,
     origin.kind human (Claude Code writes it for prompts typed in the app or the CLI; messages from other sessions,
     scheduled tasks, tool results, Claude's own text and compact summaries have another or no origin), not meta,
     not a sidechain, no tool result, text equal to the prompt, time within WINDOW seconds of recorded_at, and not
     used by another verified record. Only then does the gate write the snapshot (spec_gate.check approve) and mark
     the record verified.
     5.0.0 KI-018: a Claude Code build that writes no `origin` on any user line of that transcript (the field is
     seen in claude-desktop 2.1.309-2.1.334; other builds are not verified) would leave the user no way to approve.
     There the record is accepted on the rest of the rules (this hook's pending record is the host's own evidence:
     UserPromptSubmit runs only for a prompt the user sends): a plain user line (not meta, sidechain, compact summary
     or tool result), the SAME session id, within WINDOW, the same words, not used before. The gate then prints
     `CHAT_APPROVAL: DEGRADED reason=no_origin_kind` and the record keeps verified_mode degraded. As soon as any
     user line of the transcript carries `origin`, the strict rule holds (a line without it is refused).
     5.1.0 KI-284: a project folder under projects/ may be a link or junction to another drive; its target counts as
     part of projects/ (transcript_roots).
     5.1.0 KI-285: when the transcript is not there or cannot be read (moved away, cleaned, locked, not written yet)
     there is nothing to check the record against, and typing the line again would not help. The record then counts
     when this hook wrote it: its hash is in brief-history/HASHES/ (only DW's own tools write there) and it names the
     session, whose id is the transcript's file name. The gate prints `CHAT_APPROVAL: DEGRADED reason=no_transcript`.
     A transcript that can be read and holds no such line is evidence against the record, and one outside projects/
     is not Claude Code's: both stay refused.
5.1.0 KI-310: the fixed line is a shortcut, not a duty. With no record, the gate takes the words the card quotes as the
user's yes (使用者確認原話) when the base spec_gate.chat_evidence finds them in a line the user typed in this session
(origin human; or the option the user picked) after the spec part of the card was last written, and the user's last
mention is not a no or a question (card_words). The record keeps via "card-words" and the line's uuid. No transcript,
a host without origin, words from Claude, another session or a scheduled task: the gate asks for 「核准規格」 as before.
5.1.0 KI-286: the user may also decide to work without the gate, with one line in the chat and nothing to run:
  關閉規格閘門 / 我要關閉規格關卡 / turn off the spec gate      and back:  開啟規格閘門 / turn on the spec gate
This hook keeps it in <director>/adapters/claude/SPEC_GATE_SWITCH.json; the gate takes an "off" only when the same
transcript check finds the line the user typed (switched_off). From then on nothing waits for the brief, in every
worktree and after every hooks.py apply; approving by shell, changing the gate's own files and deleting session
transcripts stay blocked, and hooks.py prints R6_OFF with the user's words on every run.
Claude cannot run this hook from a shell (always blocked), cannot Write / Edit the snapshot folder or the
transcripts (always blocked), and before the brief passes cannot write files from a shell at all.
Standard library only.
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import sys

KIND = "dw-cld-spec-approval"
WINDOW = 180  # seconds between the hook's record and the transcript line of the same prompt
APPROVE_ZH = re.compile(r"(?:我)?(?:同意並)?核准(?:這份)?規格(?:\s*[(（]?\s*版次\s*(\d+)\s*[)）]?)?\s*[。.!！]?")
SWITCH_KIND, SWITCH = "dw-cld-spec-gate-switch", "SPEC_GATE_SWITCH.json"  # 5.1.0 KI-286
SWITCH_ZH = re.compile(r"(?:我要|我想|請|幫我)?(?:(關閉|關掉|停用)|開啟|打開|恢復|啟用)(?:這個|這道)?規格(?:閘門|關卡)\s*[。.!！]?")
SWITCH_EN = re.compile(r"(?:please )?turn (?:(off)|on) the spec gate\s*[.!]?", re.I)
APPROVE_EN = re.compile(r"(?:i )?approve (?:the )?spec(?:\s+rev\s*(\d+))?\s*[.!]?", re.I)


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def approval_line(prompt):
    """(True, 版次 or None) when the prompt is exactly an approval line, else (False, None)."""
    if not isinstance(prompt, str):
        return False, None
    text = prompt.strip()
    found = APPROVE_ZH.fullmatch(text) or APPROVE_EN.fullmatch(text)
    if not found:
        return False, None
    return True, (int(found.group(1)) if found.group(1) else None)


def config_dir():
    return pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude")


def transcript_roots(projects):
    """5.1.0 KI-284: the real folders that hold session transcripts: projects itself and the target of every project
    folder in it that is a link or junction (a user may move one project's transcripts to another drive and leave a
    junction). A link to a whole drive is left out. The same function is in spec_gate_hook.py (each hook runs alone)."""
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


def switch_line(prompt):
    """"off" / "on" when the prompt is exactly a line that switches the spec gate (KI-286), else None."""
    text = prompt.strip() if isinstance(prompt, str) else ""
    found = SWITCH_ZH.fullmatch(text) or SWITCH_EN.fullmatch(text)
    return None if not found else "off" if found.group(1) else "on"


def record_path(folder, rev, sha):
    return pathlib.Path(folder) / f"{rev}-{sha}.approval.json"


def now():
    return datetime.datetime.now(datetime.timezone.utc)


PARSE_ISO = None  # 5.0.0 KI-100: the installed base _runtime.parse_iso, set by settle() / record()


def iso_parser(tools):
    """5.0.0 KI-100: parse_iso of the installed base tools (DIRECTOR/tools/_runtime.py), or None when that install
    has no _runtime.py (older than 5.0.0) or it does not load."""
    path = pathlib.Path(tools) / "_runtime.py"
    if not path.is_file():
        return None
    try:
        return getattr(load(path, "dw_runtime"), "parse_iso", None)
    except Exception:  # noqa: BLE001 - a broken copy falls back to the rule below, never stops the hook
        return None


def stamp(text):
    """An ISO time (Z or +00:00) as an aware datetime, or None.

    5.0.0 KI-100: Python before 3.11 reads only 3 or 6 fraction digits; a transcript time with 1-9 digits gave None
    on Python 3.9 and the approval never matched. The base _runtime.parse_iso reads all of them; without it (older
    install) the same rule runs here: the fraction is padded or cut to 6 digits."""
    if PARSE_ISO is not None:
        return PARSE_ISO(text)
    if not isinstance(text, str) or not text.strip():
        return None
    value = re.sub(r"([T ]\d{2}:\d{2}:\d{2})[.,](\d+)", lambda m: f"{m.group(1)}.{(m.group(2) + '000000')[:6]}",
                   text.strip().replace("Z", "+00:00"), count=1)
    try:
        value = datetime.datetime.fromisoformat(value)
    except ValueError:
        return None
    return value if value.tzinfo else value.replace(tzinfo=datetime.timezone.utc)


def prompt_sha(prompt):
    return hashlib.sha256(prompt.strip().encode("utf-8")).hexdigest()


def write_record(common, path, data, spec=None):
    """Write a record. 5.0.0 C2W (base KI-219): the base spec_gate keeps brief-history/HASHES.json and reads any file
    there it did not list, or whose content changed since, as APPROVAL_BROKEN; this hook is the one other writer of
    the record, so it puts the record's new hash in that list too (spec_gate.record_hashes, when the base has it)."""
    common.write_bytes_atomic(path, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    if spec is not None and hasattr(spec, "record_hashes") and not spec.record_hashes(path.parent, [path.name]):
        print(f"approval_hook: brief-history/HASHES.json 讀不出來，{path.name} 沒有記進去；check 會判 APPROVAL_BROKEN",
              file=sys.stderr)


def read_record(path):
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


# ---- the gate's half: is the record backed by a line the user typed? ---------------------------------------------

def texts(content):
    """The texts a user message shows: the whole string, each text block, all text blocks joined; None when the
    message holds a tool result (that is a tool's output, never the user's words)."""
    if isinstance(content, str):
        return [content.strip()]
    if not isinstance(content, list):
        return []
    parts = []
    for block in content:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "tool_result":
            return None
        if block.get("type") == "text" and isinstance(block.get("text"), str):
            parts.append(block["text"])
    return [p.strip() for p in parts] + (["".join(parts).strip(), "\n".join(parts).strip()] if parts else [])


def human_line(entry, prompt, degraded=False):
    """True when one transcript entry is the user's own message with this text. degraded (KI-018): the entry has no
    `origin` key at all and passes on the other checks (the caller makes sure no line of the transcript has one)."""
    if not isinstance(entry, dict) or entry.get("type") != "user":
        return False
    origin = entry.get("origin")
    if degraded:
        if "origin" in entry:
            return False
    elif not isinstance(origin, dict) or origin.get("kind") != "human":
        return False
    if any(entry.get(k) for k in ("isMeta", "isSidechain", "isCompactSummary", "toolUseResult")):
        return False
    message = entry.get("message")
    if not isinstance(message, dict) or message.get("role", "user") != "user":
        return False
    found = texts(message.get("content"))
    return bool(found) and prompt.strip() in found


def used_entries(folder, skip):
    """uuids already used by another verified record in folder."""
    out = set()
    for path in pathlib.Path(folder).glob("*.approval.json"):
        if path.name == skip:
            continue
        data = read_record(path)
        if data and data.get("verified") and data.get("entry_uuid"):
            out.add(data["entry_uuid"])
    return out


NO_NAME, NOT_THERE, NOT_READABLE = ("the record names no transcript", "the transcript is not there",
                                    "the transcript cannot be read")


def readable(path):
    try:
        with open(path, "rb") as handle:
            handle.read(1)
        return True
    except OSError:
        return False


def same_session(record):
    """The record names a session, and the transcript it names (if any) is that session's file."""
    session, transcript = record.get("session_id"), record.get("transcript_path")
    if not isinstance(session, str) or not session:
        return False
    return not transcript or pathlib.PureWindowsPath(str(transcript)).stem == session


def hook_wrote(spec, record, path):
    """5.1.0 KI-285: True when this record is the one approval_hook.py wrote: its content is listed in
    brief-history/HASHES/ and it names a session, the one the transcript's file name carries."""
    listed, sha_of = getattr(spec, "read_hash_list", None), getattr(spec, "file_sha", None)
    if listed is None or sha_of is None or not same_session(record):
        return False
    try:
        return (listed(pathlib.Path(path).parent) or {}).get(pathlib.Path(path).name) == sha_of(path)
    except OSError:
        return False


def verify(record, path, sha, rev):
    """(entry dict, None) when the record is backed by a line the user typed, else (None, why)."""
    if record.get("kind") != KIND:
        return None, "the record is not a DW approval record"
    if record.get("brief_sha256") != sha or record.get("rev") != rev:
        return None, "the record is for another brief"
    prompt = record.get("prompt")
    if not isinstance(prompt, str) or record.get("prompt_sha256") != prompt_sha(prompt) or not approval_line(prompt)[0]:
        return None, "the record's prompt is not an approval line"
    return typed_line(record, used_entries(pathlib.Path(path).parent, pathlib.Path(path).name))


def typed_line(record, used=()):
    """(entry dict, None) when the transcript the record names holds its prompt as a line the user typed then, else
    (None, why). used: entry uuids that already back another record."""
    prompt = record["prompt"]
    at = stamp(record.get("recorded_at"))
    if at is None:
        return None, "the record has no recorded_at"
    transcript = record.get("transcript_path")
    if not isinstance(transcript, str) or not transcript:
        return None, NO_NAME
    real = in_projects(transcript)
    if real is None:
        return None, f"the transcript is not under {config_dir().as_posix()}/projects"
    if not os.path.isfile(real):
        return None, NOT_THERE
    if not readable(real):
        return None, NOT_READABLE
    needle = json.dumps(prompt.strip(), ensure_ascii=False)[1:-1].encode("utf-8")
    ascii_needle = json.dumps(prompt.strip())[1:-1].encode("utf-8")
    has_origin, fallback = False, None
    with open(real, "rb") as handle:
        for raw in handle:
            if b'"origin":' in raw and not has_origin:  # KI-018: does this host write origin on user lines?
                try:
                    line = json.loads(raw.decode("utf-8", errors="replace"))
                except ValueError:
                    line = None
                has_origin = isinstance(line, dict) and line.get("type") == "user" and "origin" in line
            if needle not in raw and ascii_needle not in raw:
                continue
            strict = b'"human"' in raw
            try:
                entry = json.loads(raw.decode("utf-8", errors="replace"))
            except ValueError:
                continue
            degraded = not (strict and human_line(entry, prompt))
            if degraded and not human_line(entry, prompt, degraded=True):
                continue
            when = stamp(entry.get("timestamp"))
            if when is None or abs((when - at).total_seconds()) > WINDOW:
                continue
            if record.get("session_id") and entry.get("sessionId") not in (None, record.get("session_id")):
                continue
            if degraded and entry.get("sessionId") != record.get("session_id"):
                continue  # KI-018: the degraded path needs the same session on both sides, never a missing one
            if entry.get("uuid") and entry["uuid"] in used:
                continue
            if not degraded:
                return entry, None
            fallback = fallback or entry
    if degraded_ok(fallback, has_origin):
        return dict(fallback, dw_mode="degraded"), None
    return None, ("the transcript has no message the user typed with these words at that time "
                  "(origin human, not a tool result, not from another session or a scheduled task)")


def degraded_ok(entry, has_origin):
    """KI-018: a line without origin counts only where no user line of the transcript has origin."""
    degraded = entry is not None
    if degraded and not has_origin:
        return True
    return False


def mark_verified(common, path, record, entry, spec=None):
    record = dict(record, verified=True, entry_uuid=entry.get("uuid"), entry_timestamp=entry.get("timestamp"),
                  verified_at=now().isoformat(timespec="seconds"), verified_mode=entry.get("dw_mode") or "origin")
    write_record(common, path, record, spec)


class HumanLines:
    """A transcript reader for spec_gate.chat_evidence: the base Claude reader without the user lines that no person
    typed (no origin human: another session, a scheduled task, a host that writes no origin). A picked option stays."""
    def __init__(self, base):
        self.base, self.TOOL_MAP, self.PATH_FIELDS = base, base.TOOL_MAP, base.PATH_FIELDS
        self.tool_calls, self.is_user = base.CLAUDE.tool_calls, base.base_is_user

    def read_messages(self, source):
        typed = set()
        for seq, entry in enumerate(self.base.lines_of(source)):
            origin = entry.get("origin") if isinstance(entry, dict) else None
            if isinstance(origin, dict) and origin.get("kind") == "human":
                typed.add(seq)
        return [m for m in self.base.CLAUDE.read_messages(source) if m.get("role") != "user"
                or m.get("kind") == "option_pick" or (m.get("meta") or {}).get("seq") in typed]


def in_projects(transcript):
    """The real path of a transcript under projects/ (KI-284: or where a project folder there links to), else None."""
    real = os.path.normcase(os.path.realpath(transcript))
    roots = [os.path.normcase(root).rstrip("\\/") + os.sep for root in transcript_roots(config_dir() / "projects")]
    return real if any(real.startswith(root) for root in roots) else None


SHORT = 4  # KI-310: fewer characters than this (好、可以) sit inside many sentences: they count only as a whole message


def typed_at(transcript, when, words, squash):
    """The entry the user typed at that time with these words in it, or None. Short words must be the whole message."""
    def bare(text):
        return re.sub(r"[\W_]+", "", squash(text))

    with open(transcript, "rb") as handle:
        for raw in handle:
            if b'"human"' not in raw:
                continue
            try:
                entry = json.loads(raw.decode("utf-8", errors="replace"))
            except ValueError:
                continue
            if not isinstance(entry, dict) or entry.get("timestamp") != when:
                continue
            content = (entry.get("message") or {}).get("content") if isinstance(entry.get("message"), dict) else None
            for text in texts(content) or []:
                fits = bare(words) == bare(text) if len(bare(words)) < SHORT else squash(words) in squash(text)
                if fits and human_line(entry, text):
                    return entry
    return None


def card_words(spec, call, brief, folder, data, rev, sha):
    """5.1.0 KI-310: (record, entry, None) when the words the card quotes are a yes the user typed in this session,
    else (None, None, why). why None: nothing to check with (an older base, or no transcript)."""
    transcript = call.get("transcript_path") if isinstance(call, dict) else None
    parts = ("chat_evidence", "approved_since", "load_transcript_reader", "field", "squash", "strip_comments")
    if not isinstance(transcript, str) or not transcript or not all(hasattr(spec, p) for p in parts):
        return None, None, None
    real = in_projects(transcript)
    if real is None or not os.path.isfile(real) or not readable(real):
        return None, None, None
    text = data.decode("utf-8-sig", errors="replace")
    words = spec.field(spec.strip_comments(text), "使用者確認原話") or ""
    words = words.strip("「」『』\"“”' ")
    if not spec.squash(words):
        return None, None, None
    reader = HumanLines(spec.load_transcript_reader())
    evidence, why = spec.chat_evidence(words, real, brief, spec.approved_since(folder, rev, sha), reader)
    if evidence is None:
        return None, None, None if str(why).startswith("NO_TRANSCRIPT") else why
    when = evidence.get("message_time")
    if evidence.get("kind") == "option_pick":
        entry = {"uuid": None, "timestamp": when}
    else:
        entry = typed_at(real, when, words, spec.squash)
        if entry is None or entry.get("uuid") in used_entries(folder, record_path(folder, rev, sha).name):
            return None, None, ("NO_USER_WORDS: 這句話已經核准過別的版次，或對不到使用者打的那一則"
                                "（太短的話，例如「好」，要整則訊息就是它）")
    record = dict({"kind": KIND}, **base_fields(spec, text))
    record.update({"source": "cld-card-words", "via": "card-words", "prompt": words, "prompt_sha256": prompt_sha(words),
                   "recorded_at": now().isoformat(timespec="seconds"), "session_id": call.get("session_id"),
                   "transcript_path": transcript, "brief_sha256": sha, "rev": rev, "verified": False})
    return record, entry, None


def settle(spec, common, brief, folder, status, call=None):
    """The gate's answer once spec_gate.check gave status: (True, lines) to let the call run, (False, lines) to block.
    PASS needs a verified record of this brief (a snapshot alone, e.g. `spec_gate.py approve` run by hand, is not
    enough); NOT_APPROVED / CHANGED with a pending record that verifies writes the snapshot here. call: the gate's hook input;
    with no record, the user's own yes quoted on the card counts (card_words, KI-310)."""
    global PARSE_ISO
    PARSE_ISO = iso_parser(pathlib.Path(spec.__file__).parent)
    try:
        data = pathlib.Path(brief).read_bytes()
    except OSError as error:
        return False, [f"  - NO_BRIEF: {type(error).__name__}"]
    sha, rev = spec.brief_hash(data), spec.revision(spec.strip_comments(data.decode("utf-8-sig", errors="replace")))
    path = record_path(folder, rev, sha)
    record = read_record(path) if path.is_file() else None
    quoted = None
    if record is None:
        record, quoted, why = card_words(spec, call, brief, folder, data, rev, sha)
        if record is None:
            return False, [f"  - NO_CHAT_APPROVAL: {path.name} 不在；請使用者在對話裡打一句「核准規格」"] + (
                [f"    卡上的確認原話不算數：{why}"] if why else [])
    if record.get("verified") and record.get("brief_sha256") == sha and record.get("rev") == rev and status == "PASS":
        return True, []
    entry, why = quoted, None
    if not quoted:
        entry, why = verify(record, path, sha, rev)
    if entry is None and why in (NO_NAME, NOT_THERE, NOT_READABLE) and hook_wrote(spec, record, path):  # KI-285
        entry = {"uuid": None, "timestamp": record["recorded_at"], "dw_mode": "degraded", "dw_why": why}
    if entry is None:
        return False, [f"  - CHAT_APPROVAL_REJECTED: {why}",
                       "    怎麼過：請使用者在這個對話再打一句「核准規格」（會重新記錄、重新核對）；說不在 projects 裡時，"
                       "先看 CLAUDE_CONFIG_DIR 是不是這個 Claude Code 用的那個。"
                       "使用者自己決定不要這道閘門時：請使用者在對話打一句「關閉規格閘門」（KI-286）"]
    if status != "PASS":
        status, lines = spec.check(brief, folder, approve=True)
        if status != "PASS":
            return False, lines
    mark_verified(common, path, record, entry, spec)
    lines = [f"  CHAT_APPROVAL verified {path.name} entry={entry.get('uuid')}"]
    if quoted:
        lines.append(f"CHAT_APPROVAL: CARD_WORDS 使用者說的「{record['prompt'][:60]}」算核准（初衷卡版次 {rev}）")
    keep_in_approvals(spec, folder, brief, data, rev, sha, entry, lines)  # C4V A6 / CLD3
    if entry.get("dw_why"):
        lines.append(f"CHAT_APPROVAL: DEGRADED reason=no_transcript ({entry['dw_why']}; approved on the record this "
                     "project's UserPromptSubmit hook wrote when the user sent the line)")
    elif entry.get("dw_mode") == "degraded":
        lines.append("CHAT_APPROVAL: DEGRADED reason=no_origin_kind (this Claude Code writes no origin on transcript "
                     "lines; approved on the UserPromptSubmit record: same session, same words, within "
                     f"{WINDOW} s)")
    return True, lines


def switch_path(director):
    return pathlib.Path(director) / "adapters" / "claude" / SWITCH


def switched_off(common, director, tools):
    """5.1.0 KI-286: (True, lines) when the user switched the spec gate off with a line typed in the chat. The first
    gated call checks it against the transcript (typed_line, as an approval; KI-285: with no transcript to read, the
    hook's own record of that session counts) and marks it verified. (False, lines) else; lines say why a switch
    that was asked for does not count."""
    path = switch_path(director)
    record = read_record(path) if path.is_file() else None
    if not record or record.get("kind") != SWITCH_KIND or record.get("want") != "off":
        return False, []
    prompt = record.get("prompt")
    if switch_line(prompt) != "off" or record.get("prompt_sha256") != prompt_sha(prompt):
        return False, [f"  - SPEC_GATE_OFF_REJECTED: {SWITCH} 的內容對不上"]
    if record.get("verified"):
        return True, []
    global PARSE_ISO
    PARSE_ISO = iso_parser(tools)
    entry, why = typed_line(record)
    if entry is None and why in (NO_NAME, NOT_THERE, NOT_READABLE) and same_session(record):
        entry = {"timestamp": record["recorded_at"], "dw_mode": "degraded"}
    if entry is None:
        return False, [f"  - SPEC_GATE_OFF_REJECTED: {why}",
                       "    怎麼過：請使用者在這個對話再打一句「關閉規格閘門」"]
    mark_verified(common, path, record, entry)
    return True, [f"SPEC_GATE: OFF 使用者已關閉規格閘門（原話：{prompt}）；要裝回來，請使用者打「開啟規格閘門」"]


def keep_in_approvals(spec, folder, brief, data, rev, sha, entry, lines):
    """5.0.0 C4V A6 / CLD3 (base KI-185, R-4): a verified chat approval is also kept where the base keeps every
    approval, <repo>/.dw_state/approvals.json, through the base spec_gate.keep_approval (rule_hints.record_approval
    with items=[<brief>@rev<n>]), so an H-185 reminder cites the user's words and names what the approval settles.
    An older base without keep_approval: nothing (the chat record above is what counts)."""
    keep = getattr(spec, "keep_approval", None)
    if keep is None:
        return
    text = data.decode("utf-8-sig", errors="replace")
    evidence = {"kind": "chat", "message_time": entry.get("timestamp") or ""}
    keep(pathlib.Path(folder), pathlib.Path(brief), text, rev, sha, evidence, lines)


def base_fields(spec, text):
    """5.0.0: the base spec_gate.py check reads the same <rev>-<sha>.approval.json (KI-031, schema dw-approval/1) and
    wants words_sha256 = sha256 of the card's 使用者確認原話 (squashed); without it every approved brief failed with
    APPROVAL_MISMATCH. An older base without approval_record gets nothing extra."""
    if not all(hasattr(spec, n) for n in ("approval_record", "field", "squash", "strip_comments")):
        return {}
    body = spec.strip_comments(text)
    words = spec.field(body, "使用者確認原話") or ""
    return {"schema": "dw-approval/1", "source": "cld-chat-hook",
            "words_sha256": hashlib.sha256(spec.squash(words).encode("utf-8")).hexdigest(),
            "confirm_time": spec.field(body, "使用者確認時間")}


# ---- the hook's half: write a pending record for an approval line --------------------------------------------------

def switch(call, want, a):
    """KI-286: keep the user's line that switches the gate off or on; the earlier ones stay in its history list."""
    common, path = load(pathlib.Path(a.tools) / "_common.py", "dw_common"), switch_path(a.director)
    old = read_record(path) if path.is_file() else None
    if old and old.get("want") == want and (old.get("verified") or want == "on"):
        return f"SPEC_GATE: 已經是{'關閉' if want == 'off' else '開啟'}"
    if want == "on" and old is None:
        return "SPEC_GATE: 已經是開啟"
    prompt, past = call["prompt"].strip(), (old or {}).get("history")
    past = [*(past if isinstance(past, list) else []), {k: v for k, v in (old or {}).items() if k != "history"}]
    path.parent.mkdir(parents=True, exist_ok=True)
    write_record(common, path, {
        "kind": SWITCH_KIND, "want": want, "prompt": prompt, "prompt_sha256": prompt_sha(prompt),
        "recorded_at": now().isoformat(timespec="seconds"), "session_id": call.get("session_id"),
        "transcript_path": call.get("transcript_path"), "verified": False, "history": [p for p in past if p]})
    if want == "on":
        return "SPEC_GATE: ON 使用者開啟規格閘門：寫產品碼、開分支、派工要等規格核准"
    return (f"SPEC_GATE: OFF_PENDING {path.as_posix()}（閘門在下一個要等規格的動作核對是使用者打的，之後不再等規格核准；"
            "直接照使用者的要求做，不用跑指令）")


def hook(call, argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tools", required=True)
    ap.add_argument("--brief", required=True)
    ap.add_argument("--director", required=True)
    ap.add_argument("--snapshot-dir")
    a = ap.parse_args(argv)
    if not isinstance(call, dict) or call.get("hook_event_name") != "UserPromptSubmit":
        return None
    want = switch_line(call.get("prompt"))
    if want:
        return switch(call, want, a)
    ok, asked_rev = approval_line(call.get("prompt"))
    if not ok:
        return None
    tools = pathlib.Path(a.tools)
    spec, common = load(tools / "spec_gate.py", "spec_gate"), load(tools / "_common.py", "dw_common")
    global PARSE_ISO
    PARSE_ISO = iso_parser(tools)
    folder = pathlib.Path(a.snapshot_dir) if a.snapshot_dir else spec.default_folder(a.brief)
    try:
        data = pathlib.Path(a.brief).read_bytes()
        text = data.decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        return f"CLD_SPEC_APPROVAL: NOT_RECORDED 讀不到初衷卡 {a.brief}（{type(error).__name__}）"
    sha, rev = spec.brief_hash(data), spec.revision(spec.strip_comments(text))
    why = [f"{code}: {w}" for code, w in spec.content_problems(text)]
    if asked_rev is not None and asked_rev != rev:
        why.append(f"使用者說的版次 {asked_rev} 不是初衷卡的版次 {rev}")
    stale = None if why else spec.reapprove_problem(data, folder)
    if stale:
        why.append(stale)
    if why:
        return ("CLD_SPEC_APPROVAL: NOT_RECORDED 初衷卡還不能核准；先補齊（LOCKED、版次、使用者確認時間和原話），"
                "再請使用者打一次「核准規格」：\n" + "\n".join(f"  - {w}" for w in why[:6]))
    path = record_path(folder, rev, sha)
    old = read_record(path) if path.is_file() else None
    if old and old.get("verified"):
        return f"CLD_SPEC_APPROVAL: ALREADY_VERIFIED {path.name}"
    prompt = call["prompt"].strip()
    folder.mkdir(parents=True, exist_ok=True)
    write_record(common, path, dict({
        "kind": KIND, "prompt": prompt, "prompt_sha256": prompt_sha(prompt),
        "recorded_at": now().isoformat(timespec="seconds"), "session_id": call.get("session_id"),
        "transcript_path": call.get("transcript_path"), "brief_sha256": sha, "rev": rev, "verified": False},
        **base_fields(spec, text)), spec)
    return (f"CLD_SPEC_APPROVAL: PENDING rev={rev} sha={sha[:12]} record={path.as_posix()} "
            "(規格閘門在下一個要等規格的動作時核對對話紀錄，通過就寫快照)")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        raw = sys.stdin.buffer.read().decode("utf-8", errors="replace") if sys.stdin is not None else ""
        try:
            call = json.loads(raw)
        except ValueError:
            call = None
        out = hook(call, argv)
    except Exception as error:  # noqa: BLE001 - never block the user's prompt
        out = f"CLD_SPEC_APPROVAL: ERROR {type(error).__name__}: {str(error)[:200]}"
    if out:
        print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
