# Slump

Copyright 2026 University of Illinois Board of Trustees
Rob Adams <robadams@illinois.edu>

Slump dumps a Slack conversation to Markdown. It works equally well with direct messages and channels. Optionally, it can download a single message or a single thread.

By default the output is named `<ID>.md`. If there are attachments, they are stored in `<ID>/`.

## Installation

```bash
pip install .
```

For development:
```bash
pip install -e ".[dev]"
```

## Authentication

Slump needs a Slack API token with these scopes:
- `channels:history` - Read public channel messages
- `groups:history` - Read private channel messages
- `im:history` - Read direct messages
- `mpim:history` - Read group DMs
- `users:read` - Resolve user IDs to names
- `files:read` - Download attachments

Set your token via environment variable:
```bash
export SLACK_TOKEN=xoxb-your-token-here
```

Or create a config file:
```bash
mkdir -p ~/.config/slump
echo "xoxb-your-token-here" > ~/.config/slump/token
```

## Usage

```
slump CHANNEL_ID [OPTIONS]
```

### Arguments

- `CHANNEL_ID` - The Slack channel or DM ID (e.g., `C01234567` or `D01234567`)

### Options

| Option | Description |
|--------|-------------|
| `-o, --output PATH` | Output file path (default: `<channel_id>.md`) |
| `-m, --message TS` | Dump a single message by its timestamp |
| `-t, --thread TS` | Dump a thread by the parent message timestamp |
| `--oldest DATE` | Only include messages after this time |
| `--latest DATE` | Only include messages before this time |
| `--no-attachments` | Skip downloading attachments |
| `--no-threads` | Don't fetch thread replies |
| `--json` | Output as JSON instead of Markdown |
| `--max-size MB` | Maximum attachment size in MB (default: 100) |
| `--token TOKEN` | Slack API token (overrides env var) |
| `--version` | Show version and exit |
| `--help` | Show help and exit |

### Examples

Dump an entire channel:
```bash
slump C01234567
```

Dump a DM to a specific file:
```bash
slump D01234567 -o chat.md
```

Dump a specific thread:
```bash
slump C01234567 -t 1234567890.123456
```

Dump messages since a date:
```bash
slump C01234567 --oldest 2024-01-01
```

Output as JSON:
```bash
slump C01234567 --json
```

Skip large attachments:
```bash
slump C01234567 --max-size 10
```

## Finding Channel IDs

In Slack:
1. Right-click on a channel name
2. Select "Copy link"
3. The ID is the last part of the URL (e.g., `C01234567`)

Or use the Slack API:
```bash
curl -H "Authorization: Bearer $SLACK_TOKEN" \
  https://slack.com/api/conversations.list | jq '.channels[] | {name, id}'
```

## Output Format

### Markdown

```markdown
# #channel-name

## 2024-03-10

**@alice** (10:32 AM)
Here's the update on the project.

> **@bob** (10:35 AM) [thread reply]
> Looks good! One question...

---

**@charlie** (11:45 AM)
Thanks everyone [+1 5, heart 2]
```

### JSON

```json
{
  "conversation": {
    "id": "C01234567",
    "name": "general",
    "is_channel": true,
    "is_private": false,
    "is_dm": false
  },
  "messages": [...],
  "threads": {...}
}
```

## License

MIT
