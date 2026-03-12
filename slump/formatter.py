"""Format Slack messages as Markdown."""

import re
from datetime import date, datetime
from typing import Optional

from .models import Attachment, Conversation, Message, Reaction, Thread, User


# Common Slack emoji codes to Unicode
EMOJI_MAP: dict[str, str] = {
    "+1": "\U0001F44D",
    "-1": "\U0001F44E",
    "heart": "\u2764\uFE0F",
    "smile": "\U0001F604",
    "laughing": "\U0001F606",
    "blush": "\U0001F60A",
    "smiley": "\U0001F603",
    "relaxed": "\u263A\uFE0F",
    "smirk": "\U0001F60F",
    "heart_eyes": "\U0001F60D",
    "kissing_heart": "\U0001F618",
    "flushed": "\U0001F633",
    "relieved": "\U0001F60C",
    "satisfied": "\U0001F60C",
    "grin": "\U0001F601",
    "wink": "\U0001F609",
    "stuck_out_tongue_winking_eye": "\U0001F61C",
    "stuck_out_tongue_closed_eyes": "\U0001F61D",
    "grinning": "\U0001F600",
    "kissing": "\U0001F617",
    "stuck_out_tongue": "\U0001F61B",
    "sleeping": "\U0001F634",
    "worried": "\U0001F61F",
    "frowning": "\U0001F626",
    "anguished": "\U0001F627",
    "open_mouth": "\U0001F62E",
    "grimacing": "\U0001F62C",
    "confused": "\U0001F615",
    "hushed": "\U0001F62F",
    "expressionless": "\U0001F611",
    "unamused": "\U0001F612",
    "sweat_smile": "\U0001F605",
    "sweat": "\U0001F613",
    "weary": "\U0001F629",
    "pensive": "\U0001F614",
    "disappointed": "\U0001F61E",
    "confounded": "\U0001F616",
    "fearful": "\U0001F628",
    "cold_sweat": "\U0001F630",
    "persevere": "\U0001F623",
    "cry": "\U0001F622",
    "sob": "\U0001F62D",
    "joy": "\U0001F602",
    "astonished": "\U0001F632",
    "scream": "\U0001F631",
    "tired_face": "\U0001F62B",
    "angry": "\U0001F620",
    "rage": "\U0001F621",
    "triumph": "\U0001F624",
    "sleepy": "\U0001F62A",
    "yum": "\U0001F60B",
    "mask": "\U0001F637",
    "sunglasses": "\U0001F60E",
    "dizzy_face": "\U0001F635",
    "imp": "\U0001F47F",
    "smiling_imp": "\U0001F608",
    "neutral_face": "\U0001F610",
    "no_mouth": "\U0001F636",
    "innocent": "\U0001F607",
    "alien": "\U0001F47D",
    "yellow_heart": "\U0001F49B",
    "blue_heart": "\U0001F499",
    "purple_heart": "\U0001F49C",
    "green_heart": "\U0001F49A",
    "broken_heart": "\U0001F494",
    "heartpulse": "\U0001F497",
    "heartbeat": "\U0001F493",
    "two_hearts": "\U0001F495",
    "sparkling_heart": "\U0001F496",
    "revolving_hearts": "\U0001F49E",
    "cupid": "\U0001F498",
    "love_letter": "\U0001F48C",
    "kiss": "\U0001F48B",
    "ring": "\U0001F48D",
    "gem": "\U0001F48E",
    "fire": "\U0001F525",
    "sparkles": "\u2728",
    "star": "\u2B50",
    "zap": "\u26A1",
    "sunny": "\u2600\uFE0F",
    "cloud": "\u2601\uFE0F",
    "snowflake": "\u2744\uFE0F",
    "umbrella": "\u2614",
    "coffee": "\u2615",
    "pizza": "\U0001F355",
    "beer": "\U0001F37A",
    "beers": "\U0001F37B",
    "wine_glass": "\U0001F377",
    "tada": "\U0001F389",
    "party_popper": "\U0001F389",
    "confetti_ball": "\U0001F38A",
    "balloon": "\U0001F388",
    "gift": "\U0001F381",
    "trophy": "\U0001F3C6",
    "medal": "\U0001F3C5",
    "checkered_flag": "\U0001F3C1",
    "rocket": "\U0001F680",
    "airplane": "\u2708\uFE0F",
    "car": "\U0001F697",
    "taxi": "\U0001F695",
    "bus": "\U0001F68C",
    "train": "\U0001F686",
    "ship": "\U0001F6A2",
    "bike": "\U0001F6B2",
    "warning": "\u26A0\uFE0F",
    "no_entry": "\u26D4",
    "x": "\u274C",
    "o": "\u2B55",
    "white_check_mark": "\u2705",
    "heavy_check_mark": "\u2714\uFE0F",
    "question": "\u2753",
    "exclamation": "\u2757",
    "100": "\U0001F4AF",
    "clap": "\U0001F44F",
    "wave": "\U0001F44B",
    "raised_hands": "\U0001F64C",
    "pray": "\U0001F64F",
    "muscle": "\U0001F4AA",
    "point_up": "\u261D\uFE0F",
    "point_down": "\U0001F447",
    "point_left": "\U0001F448",
    "point_right": "\U0001F449",
    "ok_hand": "\U0001F44C",
    "v": "\u270C\uFE0F",
    "eyes": "\U0001F440",
    "eye": "\U0001F441\uFE0F",
    "thinking": "\U0001F914",
    "thinking_face": "\U0001F914",
    "bulb": "\U0001F4A1",
    "mag": "\U0001F50D",
    "lock": "\U0001F512",
    "unlock": "\U0001F513",
    "key": "\U0001F511",
    "hammer": "\U0001F528",
    "wrench": "\U0001F527",
    "gear": "\u2699\uFE0F",
    "link": "\U0001F517",
    "paperclip": "\U0001F4CE",
    "scissors": "\u2702\uFE0F",
    "pencil": "\u270F\uFE0F",
    "memo": "\U0001F4DD",
    "book": "\U0001F4D6",
    "books": "\U0001F4DA",
    "computer": "\U0001F4BB",
    "phone": "\U0001F4DE",
    "email": "\U0001F4E7",
    "inbox_tray": "\U0001F4E5",
    "outbox_tray": "\U0001F4E4",
    "folder": "\U0001F4C1",
    "file_folder": "\U0001F4C1",
    "calendar": "\U0001F4C5",
    "chart_with_upwards_trend": "\U0001F4C8",
    "chart_with_downwards_trend": "\U0001F4C9",
    "bar_chart": "\U0001F4CA",
    "clipboard": "\U0001F4CB",
    "pushpin": "\U0001F4CC",
    "round_pushpin": "\U0001F4CD",
    "dog": "\U0001F436",
    "cat": "\U0001F431",
    "mouse": "\U0001F42D",
    "rabbit": "\U0001F430",
    "bear": "\U0001F43B",
    "panda_face": "\U0001F43C",
    "penguin": "\U0001F427",
    "bird": "\U0001F426",
    "monkey": "\U0001F435",
    "see_no_evil": "\U0001F648",
    "hear_no_evil": "\U0001F649",
    "speak_no_evil": "\U0001F64A",
    "skull": "\U0001F480",
    "ghost": "\U0001F47B",
    "poop": "\U0001F4A9",
    "robot_face": "\U0001F916",
    "space_invader": "\U0001F47E",
}


class MarkdownFormatter:
    """Format Slack messages as Markdown."""

    def __init__(
        self,
        users: dict[str, User],
        attachment_dir: Optional[str] = None,
        include_reactions: bool = True,
        convert_emoji: bool = True,
    ):
        """Initialize the formatter.

        Args:
            users: Mapping of user IDs to User objects.
            attachment_dir: Relative path to attachment directory.
            include_reactions: Whether to show reactions on messages.
            convert_emoji: Whether to convert :emoji: to Unicode.
        """
        self.users = users
        self.attachment_dir = attachment_dir
        self.include_reactions = include_reactions
        self.convert_emoji = convert_emoji

    def _resolve_user_mention(self, match: re.Match[str]) -> str:
        """Replace <@USERID> with @username."""
        user_id = match.group(1)
        if user_id in self.users:
            return f"@{self.users[user_id].mention_name}"
        return f"@{user_id}"

    def _resolve_channel_mention(self, match: re.Match[str]) -> str:
        """Replace <#CHANNELID|name> with #name."""
        parts = match.group(1).split("|")
        if len(parts) >= 2:
            return f"#{parts[1]}"
        return f"#{parts[0]}"

    def _resolve_link(self, match: re.Match[str]) -> str:
        """Replace <URL|text> with [text](URL) or just URL."""
        content = match.group(1)
        if "|" in content:
            url, text = content.split("|", 1)
            return f"[{text}]({url})"
        return content

    def _convert_emoji(self, text: str) -> str:
        """Convert :emoji: codes to Unicode characters."""
        if not self.convert_emoji:
            return text

        def replace_emoji(match: re.Match[str]) -> str:
            name = match.group(1)
            return EMOJI_MAP.get(name, f":{name}:")

        return re.sub(r":([a-z0-9_+-]+):", replace_emoji, text)

    def _format_text(self, text: str) -> str:
        """Process Slack mrkdwn to standard Markdown."""
        # Resolve user mentions: <@U123ABC>
        text = re.sub(r"<@([A-Z0-9]+)>", self._resolve_user_mention, text)

        # Resolve channel mentions: <#C123ABC|channel-name>
        text = re.sub(r"<#([^>]+)>", self._resolve_channel_mention, text)

        # Resolve links: <https://example.com|text> or <https://example.com>
        text = re.sub(r"<(https?://[^>]+)>", self._resolve_link, text)

        # Convert emoji codes to Unicode
        text = self._convert_emoji(text)

        # Slack uses *bold* and _italic_, same as Markdown
        # But Slack uses ~strike~ while Markdown uses ~~strike~~
        text = re.sub(r"~([^~]+)~", r"~~\1~~", text)

        return text

    def _format_time(self, dt: datetime) -> str:
        """Format a time for display."""
        return dt.strftime("%I:%M %p").lstrip("0")

    def _format_reactions(self, reactions: list[Reaction]) -> str:
        """Format reactions as a bracketed list."""
        if not reactions or not self.include_reactions:
            return ""

        parts = []
        for r in reactions:
            emoji = EMOJI_MAP.get(r.name, f":{r.name}:")
            parts.append(f"{emoji} {r.count}")

        return f" [{', '.join(parts)}]"

    def _format_attachments(self, files: list[Attachment]) -> str:
        """Format file attachments as Markdown links."""
        if not files:
            return ""

        lines = []
        for f in files:
            if f.local_path and self.attachment_dir:
                # Link to locally downloaded file
                lines.append(f"\U0001F4CE [{f.name}]({self.attachment_dir}/{f.name})")
            else:
                # Just show filename (private URL won't work)
                lines.append(f"\U0001F4CE {f.name}")

        return "\n" + "\n".join(lines)

    def format_message(
        self,
        msg: Message,
        indent: bool = False,
        show_thread_indicator: bool = True,
    ) -> str:
        """Format a single message as Markdown.

        Args:
            msg: The message to format.
            indent: Whether to indent the message (for thread replies).
            show_thread_indicator: Whether to show "[thread reply]" for replies.
        """
        user = self.users.get(msg.user_id)
        username = f"@{user.mention_name}" if user else f"@{msg.user_id}"
        time_str = self._format_time(msg.datetime)

        # Handle special message subtypes
        if msg.subtype == "channel_join":
            return f"*{username} joined the channel*\n"
        if msg.subtype == "channel_leave":
            return f"*{username} left the channel*\n"

        # Build the message
        text = self._format_text(msg.text)
        reactions = self._format_reactions(msg.reactions)
        attachments = self._format_attachments(msg.files)
        edited = " (edited)" if msg.edited else ""

        # Thread reply indicator
        thread_marker = ""
        if msg.is_thread_reply and show_thread_indicator:
            thread_marker = " [thread reply]"

        if indent:
            # Indent for thread replies
            lines = [f"> **{username}** ({time_str}){thread_marker}{edited}"]
            for line in text.split("\n"):
                lines.append(f"> {line}")
            if reactions:
                lines[-1] += reactions
            if attachments:
                for att_line in attachments.strip().split("\n"):
                    lines.append(f"> {att_line}")
            return "\n".join(lines) + "\n"
        else:
            result = f"**{username}** ({time_str}){thread_marker}{edited}\n{text}"
            if reactions:
                result += reactions
            if attachments:
                result += attachments
            return result + "\n"

    def format_thread(self, thread: Thread) -> str:
        """Format a thread (parent + replies)."""
        lines = [self.format_message(thread.parent, indent=False)]
        lines.append("")
        for reply in thread.replies:
            lines.append(self.format_message(reply, indent=True))
        return "\n".join(lines)

    def format_conversation(
        self,
        conversation: Conversation,
        messages: list[Message],
        threads: dict[str, list[Message]],
    ) -> str:
        """Format an entire conversation as Markdown.

        Args:
            conversation: The conversation metadata.
            messages: All messages (sorted newest first from API).
            threads: Mapping of thread_ts to list of replies.
        """
        lines: list[str] = []

        # Header
        if conversation.is_dm:
            lines.append(f"# Direct Message: {conversation.name}")
        elif conversation.is_mpim:
            lines.append(f"# Group DM: {conversation.name}")
        else:
            prefix = "\U0001F512 " if conversation.is_private else ""
            lines.append(f"# {prefix}#{conversation.name}")

        lines.append("")

        # Sort messages oldest first
        sorted_messages = sorted(messages, key=lambda m: float(m.ts))

        # Group by date
        current_date: Optional[date] = None
        thread_parents_shown: set[str] = set()

        for msg in sorted_messages:
            msg_date = msg.datetime.date()

            # Skip thread replies in main flow - they'll be shown under parent
            if msg.is_thread_reply:
                continue

            # Date header
            if msg_date != current_date:
                current_date = msg_date
                lines.append(f"## {msg_date.strftime('%Y-%m-%d')}")
                lines.append("")

            # Format the message
            lines.append(self.format_message(msg))

            # If this message has thread replies, show them indented
            if msg.ts in threads and msg.ts not in thread_parents_shown:
                thread_parents_shown.add(msg.ts)
                for reply in threads[msg.ts]:
                    lines.append(self.format_message(reply, indent=True))

            lines.append("---")
            lines.append("")

        return "\n".join(lines)
