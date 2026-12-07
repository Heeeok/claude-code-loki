"""Read compact Claude Code evidence for one local workspace. Python 3.8+."""

import argparse
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path


UUID = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", re.I)
MAX_LINE = 2 * 1024 * 1024
HEADER_BYTES = 4 * 1024 * 1024
TEXT_LIMIT = 320
PATH_KEYS = ("file_path", "path", "notebook_path")


def project_name(path):
    override = os.getenv("CLAUDE_CODE_PROJECT_DIR_NAME", "")
    if (os.getenv("CLAUDE_CONFIG_DIR") and re.fullmatch(r"[\w-]{1,64}", override, re.ASCII)
            and not re.fullmatch(r"(con|prn|aux|nul|com[0-9]|lpt[0-9])", override, re.I)):
        return override
    name = re.sub("[^a-zA-Z0-9]", "-", path)
    if len(name) <= 200:
        return name
    # The CLI encodes long directory names with a signed 32-bit hash in base 36.
    number = 0
    units = path.encode("utf-16-le")
    for i in range(0, len(units), 2):
        number = (31 * number + int.from_bytes(units[i:i + 2], "little")) & 0xffffffff
    number = abs(number - (1 << 32) if number >= 1 << 31 else number)
    suffix = ""
    while number:
        number, digit = divmod(number, 36)
        suffix = "0123456789abcdefghijklmnopqrstuvwxyz"[digit] + suffix
    return name[:200] + "-" + (suffix or "0")


def parse_line(raw):
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError, RecursionError):
        return {}
    return value if isinstance(value, dict) else {}


def same_workspace(record, workspace):
    cwd = record.get("cwd")
    return isinstance(cwd, str) and os.path.normcase(os.path.normpath(cwd)) == workspace


def belongs(path, workspace):
    if path.is_symlink() or not path.is_file() or path.resolve().parent != path.parent:
        return False
    with path.open("rb") as stream:
        while stream.tell() < HEADER_BYTES:
            raw = stream.readline(min(MAX_LINE, HEADER_BYTES - stream.tell()))
            if not raw:
                break
            if not raw.endswith(b"\n") and stream.peek(1):
                return False
            row = parse_line(raw)
            if row.get("type") in ("user", "assistant") and isinstance(row.get("cwd"), str):
                return same_workspace(row, workspace)
    return False


def short(value):
    if not isinstance(value, str):
        return ""
    value = value.strip()
    return value if len(value) <= TEXT_LIMIT else value[:TEXT_LIMIT] + " [excerpt truncated]"


def evidence(row):
    role = row.get("type")
    message = row.get("message")
    if role not in ("assistant", "user") or not isinstance(message, dict):
        return []
    content = message.get("content", [])
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    if not isinstance(content, list):
        return []
    events = []
    for item in content:
        if not isinstance(item, dict):
            continue
        kind = item.get("type")
        if kind == "tool_use":
            data = item.get("input")
            data = data if isinstance(data, dict) else {}
            event = {"kind": "tool_call", "tool": short(item.get("name")), "id": short(item.get("id"))}
            for key in PATH_KEYS + ("command", "old_string", "new_string"):
                if isinstance(data.get(key), str):
                    event[key] = short(data[key])
        elif kind == "tool_result":
            result = item.get("content")
            if isinstance(result, list):
                result = next((b.get("text") for b in result if isinstance(b, dict) and b.get("type") == "text"), "")
            event = {"kind": "tool_result", "id": short(item.get("tool_use_id")),
                     "is_error": item.get("is_error", False) is True, "excerpt": short(result)}
        elif kind == "text" and not row.get("isMeta") and short(item.get("text")):
            event = {"kind": role + "_excerpt", "text": short(item["text"])}
        else:
            continue
        events.append(event)
    return events


def list_sessions(store, workspace, offset, limit):
    names = []
    if store.is_dir():
        for p in store.glob("*.jsonl"):
            if UUID.fullmatch(p.stem) and not p.is_symlink() and p.is_file():
                names.append((p.stat().st_mtime, p))
    names.sort(key=lambda pair: (pair[0], pair[1].name), reverse=True)
    page = names[offset:offset + limit]
    matches = []
    for modified, path in page:
        if belongs(path, workspace):
            matches.append({"session_id": path.stem, "modified_utc": datetime.fromtimestamp(
                modified, timezone.utc).isoformat()})
    return {"sessions": matches, "next_offset": offset + limit if offset + limit < len(names) else None,
            "scope": "Current project's top-level transcripts with confirmed matching cwd only."}


def read_session(path, workspace, offset, limit):
    if not belongs(path, workspace):
        raise ValueError("Session unavailable for this workspace. Supply a selected export if needed.")
    records = []
    skipped = {"invalid": 0, "oversized": 0, "unverified_cwd": 0, "excess_blocks": 0}
    with path.open("rb") as stream:
        size = os.fstat(stream.fileno()).st_size
        if offset > size:
            raise ValueError("Offset exceeds transcript size. Restart at offset 0.")
        if offset:
            stream.seek(offset - 1)
            if stream.read(1) != b"\n":
                raise ValueError("Use a next_offset returned by this command.")
        for _ in range(limit):
            start = stream.tell()
            if start >= size:
                break
            raw = stream.readline(min(MAX_LINE + 1, size - start))
            if len(raw) > MAX_LINE:
                while not raw.endswith(b"\n") and stream.tell() < size:
                    raw = stream.readline(min(MAX_LINE, size - stream.tell()))
                skipped["oversized"] += 1
                continue
            row = parse_line(raw)
            if not row:
                skipped["invalid"] += 1
            elif row.get("type") in ("assistant", "user"):
                if not same_workspace(row, workspace):
                    skipped["unverified_cwd"] += 1
                    continue
                events = evidence(row)
                remaining = 120 - sum(len(record["events"]) for record in records)
                kept = events[:min(24, remaining)]
                skipped["excess_blocks"] += len(events) - len(kept)
                if kept:
                    records.append({"offset": start, "time": short(row.get("timestamp")),
                                    "message_uuid": short(row.get("uuid")), "events": kept})
                if remaining == len(kept):
                    break
        after = stream.tell()
    return {"session_id": path.stem, "records": records, "skipped": skipped,
            "next_offset": after if after < size else None, "snapshot_bytes": size}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="action", required=True)
    for action in ("list", "read"):
        sub = subparsers.add_parser(action)
        if action == "read":
            sub.add_argument("session_id")
        sub.add_argument("--workspace", "--cwd", default=".", help="Exact project working directory")
        sub.add_argument("--offset", type=int, default=0, help="Use the previous page's next_offset")
        sub.add_argument("--limit", type=int, default=30, help="Candidate sessions or transcript rows per page (1-100)")
    args = parser.parse_args()
    if args.offset < 0 or not 1 <= args.limit <= 100:
        parser.error("Use a non-negative offset and a limit from 1 to 100.")
    if args.action == "read" and not UUID.fullmatch(args.session_id):
        parser.error("A full session UUID is required.")
    try:
        workspace = Path(args.workspace).expanduser().resolve(strict=True)
        if not workspace.is_dir():
            raise ValueError("Workspace must be a directory.")
        config = Path(os.getenv("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").expanduser()
        projects = (config / "projects").resolve()
        store = projects / project_name(str(workspace))
        if store.resolve().parent != projects or store.is_symlink():
            raise ValueError("Project store is redirected. Supply a selected export.")
        key = os.path.normcase(str(workspace))
        if args.action == "list":
            report = list_sessions(store, key, args.offset, args.limit)
        else:
            report = read_session(store / (args.session_id + ".jsonl"), key, args.offset, args.limit)
    except (OSError, ValueError) as exc:
        parser.exit(1, str(exc) + "\n")
    print(json.dumps(report, ensure_ascii=True))


if __name__ == "__main__":
    main()
