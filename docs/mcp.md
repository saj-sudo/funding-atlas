# The MCP server (2026-12-02)

`atlas_mcp.py` is a read-only [Model Context Protocol](https://modelcontextprotocol.io) server over the published
database, so an assistant such as Claude can answer "what can a Maryland town apply for that closes this month?" from
the same views the site is built from. It runs on your own machine over stdio; nothing is hosted.

```
uv run --group mcp python cli.py mcp                 # downloads /atlas.db.gz from the site, cached a day
uv run --group mcp python cli.py mcp --refresh       # download now even if the cached copy is fresh
uv run --group mcp python cli.py mcp --db atlas.db   # a local database instead
```

The cached copy lives in `~/.cache/funding-atlas/atlas.db` (`FUNDING_ATLAS_CACHE` moves it). If a download fails
the cached copy is used and the server says so on stderr. The database is opened read-only (`mode=ro`).

## Connecting it

Claude Code, from this repository:

```
claude mcp add funding-atlas -- uv run --directory /path/to/funding-atlas --group mcp python cli.py mcp
```

Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "funding-atlas": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/funding-atlas", "--group", "mcp", "python", "cli.py", "mcp"]
    }
  }
}
```

## Tools

| Tool | Reads | What it answers |
|---|---|---|
| `find_programs(state, applicant_type="municipality", category, closes_within_days, query, include_federal, limit)` | `v_briefing` | What one kind of applicant in one state can apply for now: open or announced, deadline not passed, soonest first. A municipality gets the site's rule (tier likely or possible); any other applicant gets every record tagged for it, ungraded (the `cli.py briefing` rule). |
| `get_program(slug)` | `program`, its tag tables, `program_change`, `v_change_cause` | One program in full, with the source's own summary and eligibility text (cut at 4,000 characters, and says so) and its last ten logged changes with their cause. |
| `recent_changes(state, days=7, include_federal, limit)` | `v_navigator_change`, `v_change_cause` | The site's change feed: records a municipality could apply to that were added, changed or went missing. |
| `registry_coverage(state)` | `v_navigator_coverage`, `run` | Which states and agencies are read and when each was last read, so a gap in the registry is not reported as an absence of funding. |

The server's instructions tell the assistant the registry's rules: status is what the source said on its last read;
`unknown` is neither open nor closed; a null field means the source does not say and is never filled in; every
answer gives `source_url` and asks the reader to confirm there. A bad argument (an unknown state, applicant type or
category) comes back as an error naming the accepted values.

## Not done

- No hosted (HTTP) server: that would need auth and someone to keep it up. The stdio server and the static files
  (`commongrants/<state>.json`, `<state>/summary.json`, the feeds) cover the uses seen so far.
- No new SQL: every tool reads a view the site already reads. A question the views cannot answer is a view to add
  first, as with the site.

Tests: `tests/test_atlas_mcp.py` (the tool functions on the navigator tests' records; the MCP listing only when the
`mcp` group is installed). The `mcp` group is not part of CI's install.
