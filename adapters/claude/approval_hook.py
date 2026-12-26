#!/usr/bin/env python3
"""Claude Code adapter (6.0.0+cld.7): the user approves the brief in his own words, or switches the spec gate off himself.

What a sentence means is read by the model (the Director). This file only looks up facts, and holds no list of words
that mean yes, no, on or off; none may be added (6.0.0 KI-372, the same rule as the base consent.py). The user types
nothing special and runs nothing.

Approving the brief (the spec gate asks settle() when a call waits for the brief):
  1. The Director reads the user's yes, copies it into 使用者確認原話 and locks the card. When that is all the user said in
     his last message, the next gated call approves by itself.
  2. When his message says more than the card quotes, or he said something after it, the gate stops with READ_FIRST and
     shows those messages whole. The Director reads them and, when they do confirm the card, runs the command it prints:
       spec_gate.py approve --brief <card> --from-chat --read N
     The gate lets that command through (main conversation only) and checks the record it wrote once more.
  Checked, never judged: the words are in a message a person sent (consent.spoken: typed, sent in the middle of the work,
  or an option he picked; never Claude, another session, a scheduled task, a tool result), after the card was last
  written and after the last approval, in the transcript Claude Code names for the call; one a command names must lie
  under <CLAUDE_CONFIG_DIR or ~/.claude>/projects (KI-284: a project folder there may be a link to another drive).
  No transcript can be read (KI-285: moved, cleaned, locked): the same command records the words UNVERIFIED. The gate takes
  that record, saying CHAT_APPROVAL: DEGRADED reason=no_transcript, when the UserPromptSubmit hook below kept a message of
  this conversation that is these words, sent while the card asked for the same (its status and confirmation lines aside);
  the Director's own record alone is worth nothing. While the transcript can be read, an unverified record is worth nothing.
  A host that writes no origin on any user line (KI-018): a line of another session looks like the user's there, so a typed
  line counts when the same hook kept it, and the gate says DEGRADED reason=no_origin_kind (an option he picked counts by
  itself); as soon as one user line has an origin, a line without it is not the user's.

Switching the gate off or on (5.1.0 KI-286; 6.0.0 KI-354). Off is less protection, so it rests on the user's words: the spec
gate lets the Director run it for this conversation only (--only-session) when consented_off() finds the facts, and keeps
them in the consent records of the base (tools/consent.py), where the final report shows them. The facts: a person said
it in this conversation; what he answered (a question card, or what the Director wrote right before it) or he himself names
this gate; the Director has read everything he said since; that message switched nothing off before. What he meant is
the Director's to read. Without them Claude is blocked, as in 5.1.0; the user can always run the line himself in a terminal.
On may be run by the Director:
  <PY> -I -X utf8 <D>/adapters/claude/approval_hook.py switch off|on --message ID [--only-session] [--read ID]
  <PY> -I -X utf8 <D>/adapters/claude/approval_hook.py status
  ID      the user's message (`consent.py messages` lists them). It must be his, in the conversation --session names.
  --read  when he said more after it: the id of the last message read (the command shows them and gives the line).
  --only-session   he meant this conversation only: the gate stays on for every other one.
It is kept in <D>/adapters/claude/SPEC_GATE_SWITCH.json with the whole message, and older decisions in its history; the
newest one that covers a conversation counts. Then nothing waits for the brief there; what the gate always blocks
(its own files, deleting transcripts, an approval without the user's words) stays blocked.
A subagent or a worker can do neither, nor approve (the gate stops it). Records of 5.0.0 - 5.1.0 stay valid.

As a UserPromptSubmit hook (hooks.py apply writes the entry; the one of 5.0.0 - 5.1.0 is the same) this file looks at no
sentence. It hands Claude what the base kept for this moment (lang_check.prompt_lines: the reminders in the box, and the yeses he gave in
other conversations that still let something through, KI-496): every install has this entry, the one of --lang-hook only some. Where that one
runs with the same tools it says it, and this one is silent; a project that wants neither writes tools_not_used {"heard": "why"}. And while Claude Code names a transcript that cannot be read or that marks no user line, it keeps what the user typed, when, and what the card
asked for, in <D>/adapters/claude/typed/<session>.jsonl (the gate lets no tool write there). Once the transcript says who sent what
that file is taken away. It never blocks a prompt; what it cannot keep it says. Limits: a Director who misreads the user is not caught here; the whole message is on record.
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

HERE = pathlib.Path(__file__).resolve().parent
NO_ORIGIN = "這個對話的紀錄沒有寫每一則是誰送的（別的對話送來的也長一樣）"
SWITCH_KIND, SWITCH = "dw-cld-spec-gate-switch", "SPEC_GATE_SWITCH.json"  # 5.1.0 KI-286
ROLE_ENV = "DW_SESSION_ROLE"
GATE_NAME = "規格閘門"  # what a question about switching it off has to name, as a branch to delete is named by its name


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def config_dir():
    return pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude")


def in_projects(transcript):
    """The real path of a transcript under projects/ (KI-284: or where a project folder there links to), else None."""
    real = os.path.normcase(os.path.realpath(transcript))
    found = load(HERE / "spec_gate_hook.py", "dw_cld_gate").transcript_roots(config_dir() / "projects")
    roots = [os.path.normcase(root).rstrip("\\/") + os.sep for root in found]
    return real if any(real.startswith(root) for root in roots) else None


def readable(path):
    try:
        with open(path, "rb") as handle:
            handle.read(1)
        return True
    except OSError:
        return False


def record_path(folder, rev, sha):
    return pathlib.Path(folder) / f"{rev}-{sha}.approval.json"


def now():
    return datetime.datetime.now(datetime.timezone.utc)


def read_record(path):
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def write_record(common, path, data, spec=None):
    """Write a record. 5.0.0 C2W (base KI-219): the base spec_gate keeps the hashes of brief-history and reads any file
    there it did not list, or whose content changed since, as APPROVAL_BROKEN; the record's new hash goes in that list."""
    common.write_bytes_atomic(path, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    if spec is not None and hasattr(spec, "record_hashes") and not spec.record_hashes(path.parent, [path.name]):
        print(f"approval_hook: brief-history/HASHES 讀不出來，{path.name} 沒有記進去；check 會判 APPROVAL_BROKEN",
              file=sys.stderr)


# ---- the user's lines of a transcript ----------------------------------------------------------------------------

class HumanLines:
    """A transcript reader for spec_gate.chat_evidence: the base Claude reader, its user messages limited to the lines a
    person sent (consent.spoken). no_origin: this host writes no origin on any user line (KI-018).
    6.0.0 KI-427: a conversation can be over 2 GB. It is read line by line; what a tool answered is not parsed, and only what
    chat_evidence looks at is kept: his messages, those of Claude that hold WORDS, and the writes of the card BRIEF."""
    def __init__(self, spec, consent, words="", brief=None):
        self.base = spec.load_transcript_reader()
        self.spec, self.consent, self.want, self.brief, self.no_origin = spec, consent, spec.squash(words), brief, False
        self.bare = set()  # lines nobody vouches for: typed, no origin, on a host that writes none
        self.TOOL_MAP, self.PATH_FIELDS, self.is_user = self.base.TOOL_MAP, self.base.PATH_FIELDS, self.base.base_is_user

    def __str__(self):
        return "cld human lines"

    def worth(self, raw):
        """Can this line be the user's, or say that this host marks who sent a line?"""
        return self.base.BLOB not in raw[:400] and (
            b'"origin"' in raw or any(word in raw for word in self.consent.WORTH) and not self.consent.tool_said(raw))

    def messages(self, source):
        typed, bare, marked = set(), set(), False
        for seq, entry in self.base.numbered(source, self.worth):
            marked = marked or entry.get("type") == "user" and isinstance(entry.get("origin"), dict)
            said = self.consent.spoken(entry)
            if said and said["sure"]:
                typed.add(seq)
                if entry.get("type") != "attachment" and not said.get("card") and not isinstance(entry.get("origin"), dict):
                    bare.add(seq)
        self.no_origin = not marked and bool(bare)
        typed, self.bare = (typed - bare, set()) if marked else (typed, bare)
        for m in self.base.claude_stream(source, results=False):
            if m.get("role") == "user":
                if m.get("kind") == "option_pick" or (m.get("meta") or {}).get("seq") in typed:
                    yield m
            elif m.get("role") == "assistant" and self.want and self.want in self.spec.squash(str(m.get("content") or "")):
                yield m

    def read_messages(self, source):
        return list(self.messages(source))

    def tool_calls(self, source):
        return [c for c in self.base.claude_tool_stream(source, ("Write", "Edit", "MultiEdit"))
                if self.brief is not None and any(self.spec.same_file(c["input"].get(k), self.brief) for k in self.PATH_FIELDS)]


def human_reader(spec, words="", brief=None):
    return HumanLines(spec, load(pathlib.Path(spec.__file__).parent / "consent.py", "dw_cld_consent"), words, brief)


def rests_on(spec, transcript, words):
    """How a message a person sent in this transcript holds these words (spaces and quote marks ignored): "origin" (the host
    marked it, or he picked it), "no_origin_kind" (only a line without a mark, on a host that writes none), None (nobody did)."""
    reader, found = human_reader(spec, words), None
    for m in reader.messages(transcript) if reader.want else ():
        if reader.is_user(m) and reader.want in spec.squash(str(m.get("content") or "")):
            if m.get("kind") == "option_pick" or (m.get("meta") or {}).get("seq") not in reader.bare:
                return "origin"
            found = "no_origin_kind"
    return found


def said_by_user(spec, transcript, words):
    return rests_on(spec, transcript, words) is not None


def unmarked(transcript):
    """Is there a user line in this transcript and none of them says who sent it (KI-018)? It ends at the first that does."""
    bare = False
    with open(transcript, "rb") as handle:
        for raw in handle:
            if b'"origin"' in raw or not bare and b'"user"' in raw:
                try:
                    entry = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(entry, dict) and entry.get("type") == "user":
                    if isinstance(entry.get("origin"), dict):
                        return False
                    bare = bare or not (entry.get("isMeta") or entry.get("isSidechain") or "toolUseResult" in entry)
    return bare


# ---- the gate's question: did the user approve this brief? ---------------------------------------------------------

def approve_command(spec, brief, folder, more=""):
    """The one command that records the user's yes, as the Director runs it."""
    where = "" if pathlib.Path(folder) == pathlib.Path(spec.default_folder(brief)) else (
        f' --snapshot-dir "{pathlib.Path(folder).as_posix()}"')
    return (f'python -I -X utf8 "{pathlib.Path(spec.__file__).as_posix()}" approve --brief "{pathlib.Path(brief).as_posix()}"'
            f"{where} --from-chat{more}")


def typed_path(director, session):
    return pathlib.Path(director) / "adapters" / "claude" / "typed" / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', str(session))}.jsonl"


def asked_for(spec, brief):
    """What the card asks for, as one hash: its status and confirmation lines are not part of it. "" when there is no card."""
    try:
        text = pathlib.Path(brief).read_bytes().decode("utf-8-sig", errors="replace")
    except OSError:
        return ""
    return hashlib.sha256(json.dumps(spec.spec_core(text), ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def gone_from(call):
    """The transcript Claude Code names for this conversation when it cannot be read, else None."""
    given = call.get("transcript_path") if isinstance(call, dict) else None
    if isinstance(given, str) and given and pathlib.PureWindowsPath(given).stem == call.get("session_id") and not (
            os.path.isfile(given) and readable(given)):
        return given
    return None


def keep_typed(call, a):
    """The UserPromptSubmit hook: see the top of this file. -> a line to show, or None."""
    if not isinstance(call, dict) or call.get("hook_event_name") != "UserPromptSubmit" or os.environ.get("DW_HOOK_SAMPLE") or not isinstance(call.get("session_id"), str):
        return None
    path, source = typed_path(a.director, call["session_id"]), call.get("transcript_path")
    if gone_from(call) is None and not (isinstance(source, str) and os.path.isfile(source) and unmarked(source)):
        if path.is_file():
            path.unlink()
        return None
    if in_projects(call["transcript_path"]) is None:
        return None
    consent = load(a.tools / "consent.py", "dw_cld_consent")
    said = consent.spoken({"type": "user", "uuid": "typed", "message": {"role": "user", "content": call.get("prompt")}})
    if not said or not said["sure"]:
        return None  # a line of the host, not the user's
    path.parent.mkdir(parents=True, exist_ok=True)
    (path.parent / ".gitignore").write_text("*\n", encoding="utf-8")
    row = {"at": now().isoformat(timespec="seconds"), "text": said["text"],
           "card": asked_for(load(a.tools / "spec_gate.py", "dw_cld_spec"), a.brief)}
    with open(path, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return None


def lang_hook_says_it(lang, tools, call):
    """Does the entry of --lang-hook (project or user settings) run these same tools, with a config it can use? Then it says prompt_lines."""
    at = pathlib.Path(call["cwd"]) if isinstance(call.get("cwd"), str) else pathlib.Path.cwd()
    tops = [pathlib.Path(p) for p in (os.environ.get("CLAUDE_PROJECT_DIR"),) if p] + [at, *at.parents]
    files = [top / ".claude" / name for top in tops for name in ("settings.local.json", "settings.json")] + [config_dir() / "settings.json"]
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            commands = [str(h.get("command")) for e in data["hooks"]["UserPromptSubmit"] for h in e["hooks"] if "lang_check.py" in str(h.get("command"))]
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue  # no such file, or no such entry in it
        reader = load(HERE / "hooks.py", "dw_cld_hooks") if commands else None
        for argv in filter(None, map(reader.words, commands) if commands else ()):
            own, config = reader.script(argv, "lang_check.py"), reader.option(argv, "--config")
            if own and reader.option(argv, "--hook") == "prompt" and os.path.realpath(own) == os.path.realpath(tools / "lang_check.py") \
                    and (config is None or lang.load_config(config)[0] and not lang.load_config(config)[1]):
                return True
    return False


def for_this_moment(call, a):
    """KI-496: what the base has to say when the user sends a message; [] where it is not wanted, or the entry of --lang-hook says it."""
    if not isinstance(call, dict) or call.get("hook_event_name") != "UserPromptSubmit" or os.environ.get("DW_HOOK_SAMPLE") \
            or "heard" in load(a.tools / "tool_use.py", "dw_cld_tool_use").decided(a.director / "director_work.json"):
        return []
    lang, notices = load(a.tools / "lang_check.py", "dw_cld_lang"), load(a.tools / "notices.py", "dw_cld_notices")
    if not isinstance(call.get("cwd"), str) or call.get("agent_id"):
        return []
    if notices.home(call["cwd"]) is not None:
        return [] if lang_hook_says_it(lang, a.tools, call) else lang.prompt_lines(call)
    # no director_work.json yet (a fresh install), or a worktree without a DIRECTOR of its own: the base finds no project from there, this entry names it
    state, session = load(a.tools / "_runtime.py", "dw_cld_runtime").state_home(a.director), str(call.get("session_id") or "-")
    load(a.tools / "heard.py", "dw_cld_heard").hear(a.director, call, skip=call.get("prompt"))
    rows = [row for row in notices.waiting(state, session) if row[0].startswith("heard:")]
    notices.given(state, session, [source for source, _ in rows])
    return [text for _, text in rows]


def kept(director, session):
    """What the hook kept of this conversation."""
    try:
        return [json.loads(line) for line in typed_path(director, session).read_text(encoding="utf-8").splitlines()]
    except (OSError, ValueError):
        return []


def heard(director, session, text):
    """Did the hook keep this whole message of this conversation?"""
    return " ".join(str(text).split()) in [" ".join(str(row.get("text")).split()) for row in kept(director, session)]


def was_typed(spec, director, brief, session, words):
    """Did the hook keep these words as a whole message of this conversation, sent for the card as it asks now?"""
    want, card = spec.plain(words), asked_for(spec, brief)
    return bool(want and card) and any(spec.plain(row.get("text")) == want and row.get("card") == card
                                       for row in kept(director, session))


def type_again(why, again):
    return (f"{why}，掛鉤也沒有收到使用者打過這句話，所以還不算。下一步：\n"
            "    1. 把卡貼給使用者看，請他再打一次同意的話（卡寫好之後打的才算；他不用跑指令）\n"
            f"    2. 把他那則訊息整句抄進「使用者確認原話」，再跑 {again}\n"
            "    3. 他是在別的、讀得到的對話說的：同一行後面加 --transcript <projects 裡那個對話的 .jsonl>")


def backed(spec, record, path, call, again, brief=None, director=None):
    """(True, mode) when a record that `spec_gate.py approve --from-chat` wrote is good for the gate, else (False, why).
    The facts are looked at again: the command may have been given any file. again: the line that records the yes once more."""
    listed = getattr(spec, "read_hash_list", lambda folder: None)(pathlib.Path(path).parent) or {}
    if listed.get(pathlib.Path(path).name) != spec.file_sha(path):
        return False, "核准紀錄不是 DW 工具寫的（HASHES 沒有它）"
    no_sender = record.get("why") == "NO_SENDER"  # the base found the line, and that nobody wrote who sent it (KI-018)
    if record.get("verified") is True or no_sender:
        source = record.get("transcript")
        real = in_projects(source) if isinstance(source, str) and source else None
        if real is None:
            return False, "核准引用的對話紀錄不在 Claude Code 的 projects 資料夾裡"
        there = os.path.isfile(real) and readable(real)
        if not there and not no_sender:
            return True, "no_transcript"  # it was read when the record was made
        how = rests_on(spec, real, record["words"]) if there else "no_origin_kind"
        if how is None:
            return False, "對話紀錄裡沒有使用者說過這句話（只有助理、別的對話或工具輸出有）"
        if how == "no_origin_kind" and not was_typed(spec, director, brief, pathlib.Path(real).stem, record["words"]):
            return False, type_again(NO_ORIGIN, again)
        return True, how
    if gone_from(call):  # KI-285: Claude Code itself names a file that cannot be read
        if was_typed(spec, director, brief, call["session_id"], record["words"]):
            return True, "no_transcript"
        return False, type_again("讀不到這個對話的紀錄", again)
    return False, (f"這筆核准沒有對過對話紀錄（UNVERIFIED），所以還不算。下一步由你做，使用者不用動手：\n"
                   f"    1. 使用者說過同意：跑 {again}\n"
                   "    2. 是在別的對話說的：同一行後面加 --transcript <projects 裡那個對話的 .jsonl>\n"
                   "    3. 找不到他說過：把卡貼給他看，再問一次；不要自己補他的話")  # KI-402


def settle(spec, common, brief, folder, status, call=None, director=None):
    """The gate's answer once spec_gate.check gave status: (True, lines) to let the call run, (False, lines) to block.
    PASS needs a record of this brief that rests on the user's words (a snapshot alone is not enough); with none, the words
    the card quotes are looked up in this conversation (KI-310) and the approval is written here."""
    try:
        data = pathlib.Path(brief).read_bytes()
    except OSError as error:
        return False, [f"  - NO_BRIEF: {type(error).__name__}"]
    text = data.decode("utf-8-sig", errors="replace")
    sha, rev = spec.brief_hash(data), spec.revision(spec.strip_comments(text))
    path = record_path(folder, rev, sha)
    record = read_record(path) if path.is_file() else None
    words = (spec.field(spec.strip_comments(text), "使用者確認原話") or "").strip("「」『』\"“”' ")
    refused = []
    if record and status == "PASS" and record.get("brief_sha256") == sha and record.get("rev") == rev:
        if record.get("checked_by_gate") or record.get("verified") is True and "read_upto" not in record:
            return True, []  # looked at before, here or by 5.0.0 - 5.1.0
        ok, how = backed(spec, dict(record, words=words), path, call, approve_command(spec, brief, folder), brief,
                         director or pathlib.Path(brief).parent)
        if ok:
            write_record(common, path, dict(record, checked_by_gate=how, checked_at=now().isoformat(timespec="seconds")), spec)
            return True, [f"  CHAT_APPROVAL checked {path.name}", *degraded(how)]
        refused = [f"  - CHAT_APPROVAL_REJECTED: {how}"]
    transcript = call.get("transcript_path") if isinstance(call, dict) else None
    if not isinstance(transcript, str) or not transcript:
        return False, [*refused, f"  - NO_CHAT_APPROVAL: {path.name} 不在，這個呼叫也沒有附對話紀錄"]
    if not os.path.isfile(transcript) or not readable(transcript):
        return False, [*refused, "  - NO_CHAT_APPROVAL: 讀不到這個對話的紀錄，程式對不到使用者的話；使用者真的確認過，就跑："
                       f"\n    {approve_command(spec, brief, folder)}"]
    if unmarked(transcript) and rests_on(spec, transcript, words) == "no_origin_kind" and not was_typed(
            spec, director or pathlib.Path(brief).parent, brief, pathlib.Path(transcript).stem, words):
        return False, [*refused, f"  - NO_CHAT_APPROVAL: {type_again(NO_ORIGIN, approve_command(spec, brief, folder))}"]
    reader = human_reader(spec, words, brief)
    status, lines = spec.check(brief, folder, approve=True, from_chat=True, transcript=transcript, reader=reader)
    if status != "PASS":
        first = next((line for line in lines if "READ_FIRST" in line), None)
        if first:  # the base names the option; the command goes with it
            number = first.rsplit("--read ", 1)[-1].split("`")[0]
            lines = [*lines, f"    讀完確定是核准，跑：{approve_command(spec, brief, folder, f' --read {number}')}"]
        return False, [*refused, *lines]
    how = "no_origin_kind" if reader.no_origin else "origin"
    write_record(common, path, dict(read_record(path), via="card-words", session_id=call.get("session_id"),
                                    checked_by_gate=how, checked_at=now().isoformat(timespec="seconds")), spec)
    return True, [*lines, f"CHAT_APPROVAL: CARD_WORDS 使用者說的「{words[:60]}」算核准（初衷卡版次 {rev}）", *degraded(how)]


def degraded(how):
    if how == "no_transcript":
        return ["CHAT_APPROVAL: DEGRADED reason=no_transcript (no transcript to check the user's words against; approved on "
                "the message the prompt hook kept when he sent it: name it in the report)"]
    if how == "no_origin_kind":
        return ["CHAT_APPROVAL: DEGRADED reason=no_origin_kind (this Claude Code writes no origin on transcript lines; "
                "approved on a typed line without one, which the prompt hook kept, or on an option he picked)"]
    return []


# ---- the gate switched off or on by the user -----------------------------------------------------------------------

def switch_path(director):
    return pathlib.Path(director) / "adapters" / "claude" / SWITCH


def decisions(record):
    """Every decision in a switch file, newest first."""
    past = record.get("history") if isinstance(record, dict) else None
    return [r for r in [record, *reversed(past if isinstance(past, list) else [])]
            if isinstance(r, dict) and r.get("kind") == SWITCH_KIND and r.get("want") in ("off", "on")]


def in_force(record, session=None):
    """The newest decision that covers this conversation (6.0.0 KI-354), or None. session None: the whole project's."""
    return next((r for r in decisions(record) if r.get("only_session") in (None, "", session)), None)


def switched_off(common, director, tools, session=None):
    """5.1.0 KI-286: (True, lines) when the user switched the spec gate off for this conversation, else (False, lines); lines
    say why a switch that is written there does not count."""
    path = switch_path(director)
    record = read_record(path) if path.is_file() else None
    mine = in_force(record, session)
    if mine is None or mine.get("want") != "off":
        return False, []
    prompt = str(mine.get("prompt") or "")
    if not prompt.strip() or mine.get("prompt_sha256") != digest(prompt):
        return False, [f"  - SPEC_GATE_OFF_REJECTED: {SWITCH} 的內容對不上"]
    if mine.get("verified") is True:
        return True, []
    # kept by the 5.1.0 hook and not looked at yet: the user's line is looked up now
    source = mine.get("transcript_path")
    real = in_projects(source) if isinstance(source, str) and source else None
    if real is None or not os.path.isfile(real) or not said_by_user(load(pathlib.Path(tools) / "spec_gate.py", "spec_gate"),
                                                                    real, prompt):
        return False, ["  - SPEC_GATE_OFF_REJECTED: 對話紀錄裡找不到使用者說過這句；使用者真的要關，請他在終端機用 approval_hook.py switch off 重新記一次"]
    mine.update(verified=True, verified_at=now().isoformat(timespec="seconds"))
    write_record(common, path, record)
    return True, []


def digest(text):
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def off_action(director, session):
    """What the user agreed to, as a record of consent.py: this gate, of this project, in this conversation."""
    return {"kind": "spec-gate-off", "gone": False, "repo": os.path.normcase(os.path.realpath(director)), "remote": session,
            "names": [GATE_NAME], "url": None, "text": f"關閉{GATE_NAME}（只有這個對話）",
            "folder": str(pathlib.Path(director).resolve().parent)}


def off_grants(consent, call_cwd, action):
    """(book, its grants to switch this gate off) of this conversation."""
    book = next((b for b in consent.books(consent.places(call_cwd, action["folder"])) if b["session"] == action["remote"]), None)
    return book, [g for g in book["grants"] if consent.fits(g, action)] if book else []


def question_before(consent, source, offset):
    """The id of what the Director wrote between the user's previous message and the one at OFFSET, when it names this gate."""
    while offset > 0:
        offset, raw = consent.line_at(source, offset - 1)
        entry = None if b'"api-request' in raw[:400] else consent.entry_of(raw)
        if not entry or entry.get("isSidechain"):
            continue
        told = consent.spoken(entry)
        if told and told["sure"]:
            return None
        if entry.get("type") == "assistant" and entry.get("uuid") and GATE_NAME in consent.words_of(entry):
            return entry["uuid"]
    return None


def consented_off(call, director, tools, message):
    """None when the user's words on record let the Director switch this gate off for this conversation, else why not (see the
    top of this file). The first time the record is made here; the checks are those of the base consent.py."""
    session, source = call.get("session_id"), call.get("transcript_path")
    if not isinstance(session, str) or not session or not isinstance(source, str) or not os.path.isfile(source) \
            or in_projects(source) is None:
        return "讀不到這個對話的紀錄，程式對不到使用者的話"
    consent, action = load(pathlib.Path(tools) / "consent.py", "dw_cld_consent"), off_action(director, session)
    consent.own_kind(action["kind"], lambda words, cwd: action)  # the base takes an action of this platform (KI-418)
    consent.own_proof(lambda path, said: pathlib.Path(path).stem == session and heard(director, session, said["text"]))  # KI-018
    cwd = call.get("cwd") if isinstance(call.get("cwd"), str) else None
    try:
        if any(r.get("message_id") == message and r["want"] == "off" for r in decisions(read_record(switch_path(director)))):
            return f"訊息 {message} 已經關過一次；同意只算那一次，要再關就再問使用者"
        mine = [g for g in off_grants(consent, cwd, action)[1] if g["message"]["id"] == message]
        if any(g["state"] != "open" for g in mine):
            return f"訊息 {message} 的同意已經結束（用過，或你讀過後面的話，記成改了或取消）；要關就再問使用者"
        if not mine:
            entry, cite = consent.place(source, message)
            told = consent.spoken(entry)
            if not told or entry.get("toolDenialKind"):
                return f"訊息 {message} 不是使用者的回答（可能是助理、背景通知、別的對話，或他按了拒絕）"
            asked = None if GATE_NAME in told["text"] else question_before(consent, source, cite["offset"])
            if asked is None and GATE_NAME not in told["text"]:
                return f"訊息 {message} 和它前面你問的話都沒有講到「{GATE_NAME}」，對不出他答應的是關這道閘門"
            consent.grant(message, [action["kind"]], cwd, session, source, context=[asked] if asked else [])
        return consent.check(action, call)[1] or None
    except (consent.NoConsent, OSError) as error:
        return str(error)


def switch(a, out=print):
    """Record the user's decision. 0 recorded, 1 the user's words have to be read first, 2 it cannot be recorded."""
    common, consent = load(a.tools / "_common.py", "dw_common"), load(a.tools / "consent.py", "dw_cld_consent")
    role = os.environ.get(ROLE_ENV)
    if role and role != "director":
        out("SPEC_GATE_SWITCH: REFUSED 使用者的話由總監讀、總監記；把那則訊息回報給總監")
        return 2
    try:
        source = consent.transcript_of(a.session or os.environ.get("CLAUDE_CODE_SESSION_ID"), a.transcript)
        entry, cite = consent.place(source, a.message)
        said = consent.spoken(entry)
        if not said or not said["sure"]:
            raise consent.NoConsent(f"訊息 {a.message} 不是使用者說的（可能是助理、背景通知或別的對話）")
        if in_projects(source) is None:
            raise consent.NoConsent("對話紀錄不在 Claude Code 的 projects 資料夾裡")
        session = str(entry.get("sessionId") or pathlib.Path(source).stem)
        book, grants = off_grants(consent, None, off_action(a.director, session)) if a.want == "off" else (None, [])
        read = {i for i, how in book["read"].items() if consent.agreed(how)} if book else ()
        later = [m for m in consent.once(consent.said_since(source, cite["offset"])[0])
                 if m["id"] != said["id"] and m["id"] not in read and m.get("was") not in read]
    except (consent.NoConsent, OSError) as error:
        out(f"SPEC_GATE_SWITCH: NOT_RECORDED {error}")
        return 2
    if later and a.read != later[-1]["id"]:
        out("SPEC_GATE_SWITCH: READ_FIRST 使用者在那之後又說了話，先讀完：")
        for m in later[-12:]:
            out(f"  [{m['id']}] {m['text'][:600]}")
        out(f"  讀完決定沒有變，就再跑一次並加 --read {later[-1]['id']}；改了就照新的做，看不懂就用選項卡問使用者")
        return 1
    path = switch_path(a.director)
    old = read_record(path) if path.is_file() else None
    past = (old or {}).get("history")
    past = [*(past if isinstance(past, list) else []), {k: v for k, v in (old or {}).items() if k != "history"}]
    record = {"kind": SWITCH_KIND, "want": a.want, "prompt": said["text"], "prompt_sha256": digest(said["text"]),
              "message_id": a.message, "message_time": said["at"], "read_upto": later[-1]["id"] if later else a.message,
              "recorded_at": now().isoformat(timespec="seconds"), "session_id": session, "transcript_path": str(source),
              "verified": True, **({"only_session": session} if a.only_session else {}), "history": [p for p in past if p]}
    path.parent.mkdir(parents=True, exist_ok=True)
    write_record(common, path, record)
    if any(g["state"] == "open" for g in grants):  # it is done: the words count once
        for g in grants:
            g["state"] = "done" if g["state"] == "open" else g["state"]
        consent.save(book)
    out(state_line(record, session))
    return 0


def last_typed(consent, source, director, session):
    """The last message the user typed himself in this transcript, or None: no line of the host, no tool result, nothing another
    conversation sent, no option he picked and no "no" he pressed. A line nobody marked (KI-018) counts when the prompt hook kept it."""
    enough = 1
    while True:
        found = consent.said_back(source, enough)[0]
        for m in reversed(found):
            if m["sure"] and not m.get("card") and (not m.get("unmarked") or heard(director, session, m["text"])) \
                    and not (consent.entry_of(consent.line_at(source, m["offset"])[1]) or {}).get("toolDenialKind"):
                return m
        if len(found) < enough:
            return None
        enough *= 4


def aside(a, out=print):
    """6.0.0 KI-354: a conversation that is not the Director's says how what it does stands to the brief, before it writes
    product files or starts a worker. Taken only when the user himself typed something in that conversation; his last message
    is kept with it and the Director's conversation is told both. Nothing here reads what they mean."""
    session = a.session or os.environ.get("CLAUDE_CODE_SESSION_ID")
    role = os.environ.get(ROLE_ENV)
    if role and role != "director" or not session:
        out("SPEC_GATE_ASIDE: NOT_RECORDED " + ("工作者照工單做，回報給總監" if role else "不知道是哪個對話，加 --session <編號>"))
        return 2
    if len(re.sub(r"[\W_]+", "", a.why)) < 4:
        out("SPEC_GATE_ASIDE: NOT_RECORDED --why 要寫這件事是什麼、和初衷卡有什麼關係")
        return 2
    consent = load(a.tools / "consent.py", "dw_cld_consent")
    try:
        source = consent.transcript_of(session, a.transcript)
        if in_projects(source) is None:
            raise consent.NoConsent("對話紀錄不在 Claude Code 的 projects 資料夾裡")
        said = last_typed(consent, source, a.director, session)
        if said is None:
            raise consent.NoConsent("這個對話裡沒有使用者自己打的話（系統提醒、工具結果、別的對話傳來的訊息都不算）。"
                                    "他要在這裡做，就請他在這個對話打一句；不然交給管卡的那個對話")
    except (consent.NoConsent, OSError) as error:
        out(f"SPEC_GATE_ASIDE: NOT_RECORDED {error}")
        return 2
    words = " ".join(load(a.tools / "secret_mask.py", "dw_cld_mask").mask(said["text"])[0].split())[:400]
    gate, common = load(HERE / "spec_gate_hook.py", "dw_cld_gate"), load(a.tools / "_common.py", "dw_common")
    state = gate.read_state(a.director)
    state["aside"][session] = {"why": " ".join(a.why.split())[:400], "at": now().isoformat(timespec="seconds"),
                               "said": words, "said_id": said["id"], "said_at": said["at"]}
    gate.write_state(a.director, state, common, a.tools)
    if not gate.said_aside(a.director, session):
        out("SPEC_GATE_ASIDE: NOT_RECORDED 紀錄寫不進 DIRECTOR/.dw_state")
        return 2
    out(f"SPEC_GATE_ASIDE: RECORDED {state['aside'][session]['why']}；使用者最近打的：「{words[:80]}」（總監的對話會看到）")
    return 0


def state_line(record, session=None):
    """One line about the gate as it stands for this conversation."""
    mine = in_force(record, session)
    if mine is None:
        return "SPEC_GATE: ON 沒有人關過規格閘門"
    where = "只有這個對話" if mine.get("only_session") else "整個專案"
    said = " ".join(str(mine.get("prompt") or "").split())[:80]
    if mine["want"] == "off":
        return f"SPEC_GATE: OFF {where}不等規格核准（使用者 {str(mine.get('recorded_at'))[:10]}：「{said}」）"
    return f"SPEC_GATE: ON {where}要等規格核准（使用者 {str(mine.get('recorded_at'))[:10]}：「{said}」）"


def command_line(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="action", required=True)
    for name in ("switch", "status", "aside"):
        p = sub.add_parser(name)
        if name == "switch":
            p.add_argument("want", choices=("off", "on"))
            p.add_argument("--message", required=True, metavar="ID", help="the user's message (consent.py messages)")
            p.add_argument("--only-session", action="store_true", help="for this conversation only")
            p.add_argument("--read", metavar="ID", help="his later messages are read up to this one")
        if name == "aside":
            p.add_argument("--why", required=True, help="what this is, and how it stands to the brief")
        p.add_argument("--director", type=pathlib.Path, default=HERE.parent.parent, help="default: the one this file is in")
        p.add_argument("--tools", type=pathlib.Path, help="default: tools/ in --director")
        p.add_argument("--session", help="default: CLAUDE_CODE_SESSION_ID")
        p.add_argument("--transcript", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    a.tools = a.tools or a.director / "tools"
    if (a.director / "adapters" / "claude" / "selftest_claude.py").is_file():  # the DW rules checkout, not a project's DIRECTOR/
        print(f"SPEC_GATE_SWITCH: NOT_RECORDED {a.director.as_posix()} 不是專案的 DIRECTOR 資料夾，用 --director 指定")
        return 2
    if a.action == "status":
        print(state_line(read_record(switch_path(a.director)), a.session or os.environ.get("CLAUDE_CODE_SESSION_ID")))
        return 0
    return aside(a) if a.action == "aside" else switch(a)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    if argv[:1] and argv[0].startswith("--tools"):  # the UserPromptSubmit hook
        try:
            ap = argparse.ArgumentParser()
            for name in ("--tools", "--brief", "--director"):
                ap.add_argument(name, type=pathlib.Path, required=True)
            a, raw = ap.parse_args(argv), sys.stdin.buffer.read() if sys.stdin is not None else b""
            pairing = load(HERE / "pairing.py", "dw_cld_pairing")
            raw = pairing.hook_input(raw, a.tools)
            done = pairing.hand_over("approval_hook.py", a.tools, argv, raw)  # KI-422: older tools are back
            if done is not None:
                return done
            say = load(HERE / "hook_json.py", "dw_cld_hook_json") if (HERE / "hook_json.py").is_file() else None
            timer = say and say.in_time(say.LIMIT - say.GIVE_UP, lambda: ("CLD_SPEC_APPROVAL: NOT_CHECKED " + say.busy(
                "approval_hook.py", say.LIMIT - say.GIVE_UP, "使用者這句話可能沒有存下來；他要是在核准規格而閘門對不到，請他再說一次。"), "", 0))  # KI-432
            call = json.loads(raw.decode("utf-8", errors="replace")) if raw.strip() else None
            keep_typed(call, a)
            try:
                said = for_this_moment(call, a)
            except Exception as error:  # noqa: BLE001 - what he typed is kept all the same
                said = [f"NOT_CHECKED 這次沒查使用者在別的對話給過、還有效的同意（{type(error).__name__}）：他要收回同意時，先跑 consent.py status"]
            print("\n".join(said), end="\n" if said else "", flush=True)
            if timer:
                timer.cancel()
        except (Exception, SystemExit) as error:  # noqa: BLE001 - never costs the user his prompt
            print(f"CLD_SPEC_APPROVAL: NOT_CHECKED 讀不到對話紀錄，使用者這句話也存不下來（{type(error).__name__}）；他要是在核准規格，先修好再請他說一次")
        return 0
    return command_line(argv)


if __name__ == "__main__":
    raise SystemExit(main())
