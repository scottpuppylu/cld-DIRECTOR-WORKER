#!/usr/bin/env python3
"""Claude Code adapter, 6.0.0 KI-422: the hooks in this folder belong to the tools of one version.

`install.py rollback` puts DIRECTOR/tools of the version before back and does not know DIRECTOR/adapters/claude. A hook of 6.0.0
that asks the tools of 5.1.0 finds functions missing, and a gate with an error stops every call that is not a read. So
hooks.py apply keeps the files it replaces, and a hook that finds the tools of that version hands the call over to them:

  DEPLOYED.json           {"schema", "version"}: the rules version the files of this folder came from
  before/<version>/       the files of this folder as that version had them (hooks.py too: its `apply` writes the settings
                          entries of that version; `hooks.py check` names the line)

Nothing kept for the version of the tools, or no DEPLOYED.json (a rules checkout): the hook works as it is.
Standard library only.
"""
import importlib.util
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
DEPLOYED, BEFORE, SCHEMA = "DEPLOYED.json", "before", "dw-cld-deployed/1"
OWN_STATE = (DEPLOYED, "SPEC_GATE_SWITCH.json")  # what the project wrote, the same for every version


def version_in(path):
    try:
        found = json.loads(pathlib.Path(path).read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError):
        return ""
    return found if isinstance(found, str) else ""


def older(tools, folder=HERE):
    """(version of the tools, the kept folder of that version) when the tools are not of the version of FOLDER and its files
    were kept, else None."""
    mine = version_in(pathlib.Path(folder) / DEPLOYED)
    theirs = version_in(pathlib.Path(tools) / "INSTALL_MANIFEST.json") if mine else ""
    kept = pathlib.Path(folder) / BEFORE / theirs
    return (theirs, kept) if theirs and theirs != mine and kept.is_dir() else None


def hook_input(raw, tools):
    """6.0.0: the bytes of a hook's input as plain UTF-8, whatever they start with (a byte order mark, UTF-16), read as the base
    reads them (_runtime.hook_text); tools without it (an older version is back): the same here."""
    try:
        spec = importlib.util.spec_from_file_location("dw_cld_runtime_text", pathlib.Path(tools) / "_runtime.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        text = module.hook_text(raw)
    except Exception:  # noqa: BLE001 - a hook reads its input also when the tools are broken
        text = raw.decode(json.detect_encoding(raw), "replace").lstrip("\ufeff")
    return text.encode("utf-8", "replace")


def hand_over(name, tools, argv, raw):
    """The exit code of the kept NAME on the same input, its answer passed on; None: this version answers itself."""
    found = older(tools)
    if found is None or not (found[1] / name).is_file():
        return None
    done = subprocess.run([sys.executable, "-I", "-X", "utf8", str(found[1] / name), *argv], input=raw, capture_output=True)
    for stream, data in ((sys.stdout, done.stdout), (sys.stderr, done.stderr)):
        stream.buffer.write(data)
        stream.flush()
    return done.returncode


def keep(folder, version, common):
    """Before the files of FOLDER are replaced: a copy of them under before/<VERSION>, once. The line to print, or None."""
    folder = pathlib.Path(folder)
    files = [p for p in folder.iterdir() if p.is_file() and p.name not in OWN_STATE] if folder.is_dir() else []
    target = folder / BEFORE / version
    if not version or not files or target.exists():
        return None
    for path in files:
        common.write_bytes_atomic(target / path.name, path.read_bytes())
    return f"KEPT_BEFORE {target.as_posix()} (the hooks of {version}: they work again when install.py rollback puts those tools back)"
