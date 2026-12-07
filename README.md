# Loki

Loki compares parallel coding sessions with the files they changed. It shows which edits reached disk, which were overwritten, and where two sessions still disagree. Each review opens with the CRT throne illustration or a compact text version in a terminal.

![Loki holding the timelines](skills/loki/assets/loki-throne.png)

## Install and run

Clone this repo and run the installer for Claude Code CLI, or copy the `skills/loki` folder to the path for your client.

```bash
git clone https://github.com/Heeeok/claude-code-loki.git
cd claude-code-loki
bash install.sh
```

The installer copies `skills/loki` to `~/.claude/skills/loki`. If that directory already exists, the installer first moves it to `~/.claude/skills/loki.bak.<timestamp>`.

| Client | Location | Run |
| --- | --- | --- |
| Claude Code CLI | `.claude/skills/loki/` | `/loki` |
| Codex desktop or CLI | `.agents/skills/loki/` | `$loki` |
| ChatGPT with Skills enabled | Upload the ZIP from **Plugins → Skills → Add** | Type `@` and select Loki |

For ChatGPT, zip the `skills/loki` folder first and upload the ZIP. In ChatGPT, attach the session excerpts and current files or diff you want to compare. For accounts using ChatGPT Projects, add the [skill instructions](skills/loki/SKILL.md) and the [illustration](skills/loki/assets/loki-throne.png) as project sources. Ask the project to follow Loki's instructions when you say “Run Loki.”

## Agensi

Also listed on [Agensi](https://www.agensi.io/skills/loki-fork-session-review) (free) as Loki Fork Session Review. A client connected to the Agensi marketplace can load the skill on request — ask your agent to use Loki Fork Session Review from Agensi to compare the sessions that worked on a folder.

[한국어 설치·사용법](docs/Loki-사용법.txt)
