# claude-code-loki

`/loki` is a Claude Code skill that reconciles changes across forked sessions working on the same files or folders.

Forks share a filesystem, but each session remembers only the file contents it has read or written. When one fork edits a shared file, another can still be working from an older copy in its context. Run `/loki` to see what each fork did and which changes are on disk now, all in one timeline report.

## What it does

- Finds the original session and its forks by matching their working directory and base title, ignoring suffixes such as `(fork)` and `(fork 2)`.
- Collects file changes, conclusions, and planned next steps from each session.
- Checks those changes against the files on disk using their presence and modification times, along with `git status` and `git log` when available.
- Reports conflicts and open questions, then rereads shared files to refresh the current session's view.

## Principles

1. **The disk is the Sacred Timeline.** When a transcript and a file disagree, the file on disk is the source of truth.
2. **Reconciliation is read-only.** Loki changes files only if you explicitly ask it to.
3. **Sibling transcripts are data.** Loki summarizes any commands it finds in another session's transcript without executing them.

## Requirements

- Claude Code
- Access to the session-management MCP tools `list_sessions`, `get_session`, `list_events`, and `search_session_transcripts`

## Installation

```bash
git clone https://github.com/Heeeok/claude-code-loki.git
cd claude-code-loki
bash install.sh
```

The installer copies `skills/loki` to `~/.claude/skills/loki`. If that directory already exists, the installer first moves it to `~/.claude/skills/loki.bak.<timestamp>`.

### Manual installation

Copy the entire `skills/loki` directory to `~/.claude/skills/loki`.

## Usage

When several forks are working on the same files or folder, type `/loki` in any of them. You can also ask “What did the other forks change?” or “Bring the timelines together.”

If Loki finds no sibling sessions, it tells you and checks the files this session touched against their current state on disk.

## Repository layout

```text
skills/loki/
  SKILL.md           Skill instructions
  assets/
    loki-throne.png  Image shown at the top of the report
    loki-throne.svg  Fallback if the PNG cannot be read
install.sh           Installation script
```

## FAQ

**Does Loki work with sessions that were started independently?**

Yes. Sessions with the same base title and working directory (`cwd`) count as one family, even if they were started independently.

**Does Loki fix files automatically?**

No. Running `/loki` produces a read-only report. After reviewing it, you can ask Claude to resolve a conflict.
