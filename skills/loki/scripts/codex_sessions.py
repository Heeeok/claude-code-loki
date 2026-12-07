"""Inspect selected, same-directory Codex histories over the local stdio app server."""

import argparse
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading
import time


class RpcError(ValueError):
    def __init__(self, method, detail):
        self.code = detail.get("code")
        super().__init__(f"{method}: {detail.get('message', 'request failed')}")


def collect_lines(output, responses):
    try:
        for line in output:
            responses.put(line)
    finally:
        responses.put(None)


class AppServer:
    def __enter__(self):
        executable = shutil.which("codex.exe") if os.name == "nt" else None
        executable = executable or shutil.which("codex")
        if not executable:
            raise ValueError("Codex CLI is unavailable. Supply selected conversation exports.")
        self.process = subprocess.Popen(
            [executable, "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.responses = queue.Queue()
        self.request_id = 0
        threading.Thread(target=collect_lines, args=(self.process.stdout, self.responses),
                         daemon=True).start()
        return self

    def __exit__(self, *_):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()

    def send(self, payload):
        self.process.stdin.write((json.dumps(payload) + "\n").encode("utf-8"))
        self.process.stdin.flush()

    def call(self, method, params):
        self.request_id += 1
        self.send({"id": self.request_id, "method": method, "params": params})
        deadline = time.monotonic() + 20
        while True:
            try:
                line = self.responses.get(timeout=max(0, deadline - time.monotonic()))
            except queue.Empty:
                raise ValueError(f"Codex timed out during {method}.") from None
            if line is None:
                raise ValueError(f"Codex app-server closed during {method}.")
            message = json.loads(line)
            if message.get("method") or message.get("id") != self.request_id:
                continue
            if "error" in message:
                raise RpcError(method, message["error"])
            return message["result"]


def in_workspace(thread, workspace):
    path = thread.get("cwd")
    return bool(path) and Path(path).resolve() == workspace


def abbreviated(value, limit):
    value = str(value or "")
    return value if len(value) <= limit else value[:limit] + " [excerpt truncated]"


def metadata(thread):
    summary = {key: thread[key] for key in
               ("id", "sessionId", "forkedFromId", "updatedAt")
               if thread.get(key) is not None}
    summary["title"] = abbreviated(thread.get("name") or "", 100)
    summary["status"] = (thread.get("status") or {}).get("type")
    return summary


def evidence(record):
    item = record["item"]
    kind = item.get("type")
    row = {"turn": record.get("turnId"), "item": item.get("id"), "type": kind}
    if kind == "fileChange":
        changes = item.get("changes") or []
        row["changes"] = [{"path": c.get("path"), "kind": c.get("kind")} for c in changes[:20]]
        if len(changes) > 20:
            row["omitted_changes"] = len(changes) - 20
        row["status"] = item.get("status")
    elif kind == "commandExecution":
        row.update(command=abbreviated(item.get("command"), 400), cwd=item.get("cwd"),
                   status=item.get("status"), exit_code=item.get("exitCode"))
    elif kind in ("mcpToolCall", "dynamicToolCall"):
        row.update(tool=item.get("tool"), status=item.get("status"))
        if item.get("success") is not None:
            row["success"] = item["success"]
        arguments = item.get("arguments")
        if isinstance(arguments, dict):
            for key in ("path", "file_path", "cmd", "command"):
                if isinstance(arguments.get(key), str):
                    row[key] = abbreviated(arguments[key], 300)
    elif kind in ("agentMessage", "plan", "userMessage"):
        value = item.get("text") or ""
        if kind == "userMessage":
            value = " ".join(c.get("text", "") for c in item.get("content", [])
                             if c.get("type") == "text")
        row["excerpt"] = abbreviated(value, 480)
    else:
        return None
    return row


def history_page(server, session, page):
    cursor = page.get("cursor", "")
    if not cursor.startswith("legacy:"):
        try:
            return server.call("thread/items/list", dict(page, threadId=session, sortDirection="desc"))
        except RpcError as error:
            message = str(error).lower()
            if cursor or (error.code != -32601 and "not support" not in message and
                          "unsupported" not in message and "legacy" not in message):
                raise
    # Legacy Codex stored turns in the thread itself; page their output locally.
    offset = int(cursor.split(":", 1)[1]) if cursor else 0
    if offset < 0:
        raise ValueError("Invalid legacy cursor.")
    result = server.call("thread/read", {"threadId": session, "includeTurns": True})
    records = ({"turnId": turn["id"], "item": item}
               for turn in reversed(result["thread"]["turns"]) for item in reversed(turn["items"]))
    from itertools import islice
    batch = list(islice(records, offset, offset + page["limit"] + 1))
    next_cursor = f"legacy:{offset + page['limit']}" if len(batch) > page["limit"] else None
    return {"data": batch[:page["limit"]], "nextCursor": next_cursor}


def query(server, args, workspace):
    page = {"limit": 24}
    if args.cursor:
        page["cursor"] = args.cursor
    if args.mode == "list":
        reply = server.call("thread/list", dict(
            page, cwd=str(workspace), archived=False, useStateDbOnly=True,
            modelProviders=[], sourceKinds=["cli", "vscode", "appServer", "exec"],
            sortKey="updated_at", sortDirection="desc",
        ))
        results = [metadata(t) for t in reply["data"] if in_workspace(t, workspace)]
        return {"workspace": str(workspace), "sessions": results,
                "next_cursor": reply.get("nextCursor")}

    # Recheck the selected ID's workspace before any request for conversation content.
    thread = server.call("thread/read", {"threadId": args.session, "includeTurns": False})["thread"]
    if not in_workspace(thread, workspace):
        raise ValueError("The selected session belongs to another workspace.")
    reply = history_page(server, args.session, page)
    rows = [evidence(record) for record in reply["data"]]
    return {"workspace": str(workspace), "session": metadata(thread),
            "order": "newest first", "evidence": [row for row in rows if row is not None],
            "omitted_nonreview_items": rows.count(None), "next_cursor": reply.get("nextCursor")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    for name in ("list", "read"):
        command = modes.add_parser(name)
        command.add_argument("--cwd", default=".", help="Exact project working directory")
        command.add_argument("--cursor", help="next_cursor returned by the same query")
        if name == "read":
            command.add_argument("session", help="Selected same-workspace session ID")
    args = parser.parse_args()
    try:
        workspace = Path(args.cwd).resolve(strict=True)
        if not workspace.is_dir():
            raise ValueError("Workspace must be a directory.")
        with AppServer() as server:
            server.call("initialize", {"clientInfo": {"name": "loki", "version": "1.0"}})
            server.send({"method": "initialized"})
            result = query(server, args, workspace)
        print(json.dumps(result, ensure_ascii=True, indent=2))
    except (OSError, ValueError, KeyError) as error:
        print(f"Loki: {error} Supply selected exports if history is unavailable.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
