"""Command-line interface for slump."""

import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import click
from dotenv import load_dotenv

from . import __version__
from .client import SlackClient
from .downloader import AttachmentDownloader
from .formatter import MarkdownFormatter
from .models import Message


def parse_timestamp(value: str) -> float:
    """Parse a timestamp string (Slack ts, ISO date, or Unix timestamp)."""
    # Slack timestamp format: 1234567890.123456
    if "." in value and value.replace(".", "").isdigit():
        return float(value)

    # Unix timestamp
    if value.isdigit():
        return float(value)

    # ISO date/datetime
    for fmt in ["%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"]:
        try:
            return datetime.strptime(value, fmt).timestamp()
        except ValueError:
            continue

    raise click.BadParameter(f"Cannot parse timestamp: {value}")


async def run_dump(
    channel_id: str,
    output: Optional[str],
    message_ts: Optional[str],
    thread_ts: Optional[str],
    oldest: Optional[str],
    latest: Optional[str],
    no_attachments: bool,
    no_threads: bool,
    output_json: bool,
    max_size_mb: float,
    token: Optional[str],
) -> None:
    """Main async function to dump a conversation."""
    # Initialize client
    try:
        client = SlackClient(token=token)
    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)

    # Get conversation info
    click.echo(f"Fetching conversation {channel_id}...")
    try:
        conversation = await client.get_conversation_info(channel_id)
    except Exception as e:
        click.echo(f"Error fetching conversation: {e}", err=True)
        sys.exit(1)

    click.echo(f"  Name: {conversation.name}")

    # Determine output paths
    if output:
        output_path = Path(output)
    else:
        output_path = Path(f"{channel_id}.md")

    attachment_dir = output_path.with_suffix("")

    # Parse time bounds
    oldest_ts = parse_timestamp(oldest) if oldest else None
    latest_ts = parse_timestamp(latest) if latest else None

    # Fetch messages
    messages: list[Message] = []

    if message_ts:
        # Single message mode
        click.echo(f"Fetching message {message_ts}...")
        msg = await client.get_single_message(channel_id, message_ts)
        if msg:
            messages = [msg]
        else:
            click.echo("Message not found", err=True)
            sys.exit(1)

    elif thread_ts:
        # Thread mode
        click.echo(f"Fetching thread {thread_ts}...")
        parent = await client.get_single_message(channel_id, thread_ts)
        if parent:
            messages = [parent]
            async for reply in client.get_thread_replies(channel_id, thread_ts):
                messages.append(reply)
            click.echo(f"  Found {len(messages)} messages in thread")
        else:
            click.echo("Thread parent not found", err=True)
            sys.exit(1)

    else:
        # Full conversation mode
        click.echo("Fetching messages...")
        count = 0
        async for msg in client.get_messages(
            channel_id, oldest=oldest_ts, latest=latest_ts
        ):
            messages.append(msg)
            count += 1
            if count % 100 == 0:
                click.echo(f"  {count} messages...")

        click.echo(f"  Total: {len(messages)} messages")

    if not messages:
        click.echo("No messages found")
        return

    # Fetch thread replies if needed
    threads: dict[str, list[Message]] = {}
    if not no_threads and not thread_ts:
        thread_parents = [m for m in messages if m.is_thread_parent]
        if thread_parents:
            click.echo(f"Fetching {len(thread_parents)} threads...")
            for i, parent in enumerate(thread_parents):
                replies = []
                async for reply in client.get_thread_replies(channel_id, parent.ts):
                    replies.append(reply)
                if replies:
                    threads[parent.ts] = replies
                if (i + 1) % 10 == 0:
                    click.echo(f"  {i + 1}/{len(thread_parents)} threads...")

    # Collect all user IDs
    user_ids: set[str] = set()
    for msg in messages:
        user_ids.add(msg.user_id)
        for r in msg.reactions:
            user_ids.update(r.users)
    for replies in threads.values():
        for msg in replies:
            user_ids.add(msg.user_id)

    # Fetch user info
    click.echo(f"Resolving {len(user_ids)} users...")
    users = await client.get_users_bulk(list(user_ids))

    # Download attachments
    all_messages = messages + [m for replies in threads.values() for m in replies]
    file_count = sum(len(m.files) for m in all_messages)

    downloaded_files: dict[str, list] = {}
    if not no_attachments and file_count > 0:
        click.echo(f"Downloading {file_count} attachments...")
        downloader = AttachmentDownloader(
            output_dir=attachment_dir,
            auth_headers=client.get_file_auth_headers(),
            max_size_mb=max_size_mb,
        )

        def progress(current: int, total: int) -> None:
            click.echo(f"  {current}/{total} files...", nl=False)
            click.echo("\r", nl=False)

        downloaded_files = await downloader.download_all(all_messages, progress)
        click.echo(f"  Saved to {attachment_dir}/")

        # Update message file references
        for msg in all_messages:
            if msg.ts in downloaded_files:
                msg.files = downloaded_files[msg.ts]

    # Output
    if output_json:
        # JSON output
        data = {
            "conversation": {
                "id": conversation.id,
                "name": conversation.name,
                "is_channel": conversation.is_channel,
                "is_private": conversation.is_private,
                "is_dm": conversation.is_dm,
            },
            "messages": [
                {
                    "ts": m.ts,
                    "user": m.user_id,
                    "user_name": users[m.user_id].mention_name
                    if m.user_id in users
                    else m.user_id,
                    "text": m.text,
                    "datetime": m.datetime.isoformat(),
                    "thread_ts": m.thread_ts,
                    "reactions": [
                        {"name": r.name, "count": r.count} for r in m.reactions
                    ],
                    "files": [
                        {"name": f.name, "local_path": f.local_path} for f in m.files
                    ],
                }
                for m in sorted(messages, key=lambda x: float(x.ts))
            ],
            "threads": {
                ts: [
                    {
                        "ts": m.ts,
                        "user": m.user_id,
                        "text": m.text,
                        "datetime": m.datetime.isoformat(),
                    }
                    for m in replies
                ]
                for ts, replies in threads.items()
            },
        }
        output_path = output_path.with_suffix(".json")
        output_path.write_text(json.dumps(data, indent=2, ensure_ascii=False))

    else:
        # Markdown output
        formatter = MarkdownFormatter(
            users=users,
            attachment_dir=attachment_dir.name if file_count > 0 else None,
        )
        markdown = formatter.format_conversation(conversation, messages, threads)
        output_path.write_text(markdown, encoding="utf-8")

    click.echo(f"Written to {output_path}")


@click.command()
@click.argument("channel_id")
@click.option(
    "-o",
    "--output",
    help="Output file path (default: <channel_id>.md)",
)
@click.option(
    "-m",
    "--message",
    "message_ts",
    help="Dump a single message by its timestamp",
)
@click.option(
    "-t",
    "--thread",
    "thread_ts",
    help="Dump a thread by the parent message timestamp",
)
@click.option(
    "--oldest",
    help="Only include messages after this time (ISO date or Unix timestamp)",
)
@click.option(
    "--latest",
    help="Only include messages before this time (ISO date or Unix timestamp)",
)
@click.option(
    "--no-attachments",
    is_flag=True,
    help="Skip downloading attachments",
)
@click.option(
    "--no-threads",
    is_flag=True,
    help="Don't fetch thread replies",
)
@click.option(
    "--json",
    "output_json",
    is_flag=True,
    help="Output as JSON instead of Markdown",
)
@click.option(
    "--max-size",
    "max_size_mb",
    type=float,
    default=100,
    help="Maximum attachment size in MB (default: 100)",
)
@click.option(
    "--token",
    envvar="SLACK_TOKEN",
    help="Slack API token (or set SLACK_TOKEN env var)",
)
@click.version_option(version=__version__)
def main(
    channel_id: str,
    output: Optional[str],
    message_ts: Optional[str],
    thread_ts: Optional[str],
    oldest: Optional[str],
    latest: Optional[str],
    no_attachments: bool,
    no_threads: bool,
    output_json: bool,
    max_size_mb: float,
    token: Optional[str],
) -> None:
    """Dump a Slack conversation to Markdown.

    CHANNEL_ID is the Slack channel or DM ID (e.g., C01234567 or D01234567).

    Examples:

        slump C01234567                     # Dump entire channel

        slump D01234567 -o chat.md          # Dump DM to specific file

        slump C01234567 -t 1234567890.123   # Dump a specific thread

        slump C01234567 --oldest 2024-01-01 # Messages since Jan 1

        slump C01234567 --json              # Output as JSON
    """
    load_dotenv()

    asyncio.run(
        run_dump(
            channel_id=channel_id,
            output=output,
            message_ts=message_ts,
            thread_ts=thread_ts,
            oldest=oldest,
            latest=latest,
            no_attachments=no_attachments,
            no_threads=no_threads,
            output_json=output_json,
            max_size_mb=max_size_mb,
            token=token,
        )
    )


if __name__ == "__main__":
    main()
