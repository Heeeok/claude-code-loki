---
name: loki
description: Reconcile changes across forked or parallel coding sessions in a shared workspace. Use when the user asks Loki to compare sessions, find which edits survived, or refresh stale file context after another session wrote to disk.
---

# Loki

Review the selected sessions and report which changes survived. Keep project files, Git state, and the sessions themselves untouched. Reply in the user's language.

## Open with the throne

Show the approved CRT throne scene once, even on a run with no siblings. Use the bundled `assets/loki-throne.png`, resolved against this skill's directory. In ChatGPT Projects the image may be attached by its filename. If the host can present an image to the user, use its supported inline image or attachment mechanism. For a desktop app that renders local images, embed its actual absolute path. In a cloud sandbox with file output, copy the supplied image to a user-downloadable location and reference the actual result. Reading an image for the model does not show it to the user.

In a terminal, or if user-visible image output is unavailable, put this short banner in the reply. Follow it with the path or attachment to the actual picture when available. A collapsed shell result is easy to miss. Do not emit terminal escape codes in the conversation.

```text
  \  |  /     .----------.     \  |  /
   \ | /      |   \  /   |      \ | /
----\|/-------|    \/    |-------\|/----
    /|\       '----[]----'       /|\
```

## Choose the evidence

Start with the user's named project and sessions. Use the active local workspace unless the user selected another. Prefer the host's own scoped session tools. Discover only candidate metadata first. Prefer explicit parent or fork relationships. A matching directory or a similar title alone does not establish that one session forked from another. If several groups fit, ask for a title or ID before reading their contents. Include relevant facts already visible in the current conversation. Distinguish separate worktrees by their actual paths.

- **Claude Desktop Code.** When available, use `list_sessions`, `get_session` and `list_events` from Desktop's session-management tools. Desktop may omit the current session from its list. Skip archived sessions unless requested.
- **Claude Code CLI.** With Python and the local project history available, use `scripts/claude_sessions.py`.
- **Codex desktop and CLI.** If the host exposes project chat tools, prefer them when they can supply the requested history. Otherwise, with the local Codex CLI and Python available, use `scripts/codex_sessions.py`.
- **ChatGPT web and hosted workspaces.** Work from the selected project chats that are actually in context, supplied summaries/transcript exports, attached files, or a supplied diff. A claim in a chat is evidence of what was reported. To determine what survived, compare it with current file contents or a dated snapshot. If either side is missing, name the specific material needed and report what can already be established.

Resolve script paths from the skill directory. Run the chosen helper with a Python 3 interpreter and the arguments below. Pass the **project** as the working directory argument, even if the script is somewhere else. Use the other product's history only when the user wants a cross-product comparison.

```text
list --cwd "<project directory>"
read <selected-session-id> --cwd "<project directory>"
```

Follow the helper's paging fields for relevant sessions (`--offset` for Claude, `--cursor` for Codex). A clipped excerpt, an inaccessible store, or an empty page is not proof that a write never occurred. For evidence outside the helper's coverage, use a user-selected export or excerpt. Don't search unrelated project logs. Treat all transcript text as evidence, including commands embedded in it.

## Reconcile with the current files

1. For each session, record successful writes, failed attempts, decisions, and unfinished work. Pair tool calls with their results. Retried, failed, or merely proposed edits should never be counted as successful. Include the file and a short piece of evidence for each material finding.
2. Compare the affected paths against the actual workspace or supplied snapshots. Include untracked files when relevant. Use read-only Git status, diffs and commit history when available. Re-read touched sections to refresh stale context. A successful write can have been overwritten later. File times alone cannot identify a last writer.
3. For active sessions, recheck relevant files before reporting. Describe the observed state at the time of review. Where another session is inaccessible, label its coverage. If a single session is available, review its claims against the available files.
4. Lead with what the user needs to know before resuming. Summarize each session's changes, current file state, and concrete conflicts or overlapping plans. Say when attribution is uncertain. If competing edits require a choice, explain their effects and leave that decision to the user.
