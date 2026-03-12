"""Data models for Slack messages and conversations."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class User:
    """Slack user information."""

    id: str
    name: str
    display_name: str
    real_name: str = ""
    is_bot: bool = False

    @property
    def mention_name(self) -> str:
        """Return the best name to use in @mentions."""
        return self.display_name or self.name


@dataclass
class Attachment:
    """File attachment on a message."""

    id: str
    name: str
    url_private: str
    mimetype: str = ""
    size: int = 0
    local_path: Optional[str] = None


@dataclass
class Reaction:
    """Emoji reaction on a message."""

    name: str
    count: int
    users: list[str] = field(default_factory=list)


@dataclass
class Message:
    """A Slack message."""

    ts: str  # Slack timestamp (also serves as message ID)
    user_id: str
    text: str
    thread_ts: Optional[str] = None
    reply_count: int = 0
    reactions: list[Reaction] = field(default_factory=list)
    attachments: list[Attachment] = field(default_factory=list)
    files: list[Attachment] = field(default_factory=list)
    edited: bool = False
    subtype: Optional[str] = None  # e.g., "channel_join", "bot_message"

    @property
    def datetime(self) -> datetime:
        """Convert Slack timestamp to datetime."""
        return datetime.fromtimestamp(float(self.ts.split(".")[0]))

    @property
    def is_thread_parent(self) -> bool:
        """Check if this message started a thread."""
        return self.reply_count > 0

    @property
    def is_thread_reply(self) -> bool:
        """Check if this message is a reply in a thread."""
        return self.thread_ts is not None and self.thread_ts != self.ts


@dataclass
class Thread:
    """A thread of messages."""

    parent: Message
    replies: list[Message] = field(default_factory=list)


@dataclass
class Conversation:
    """A Slack conversation (channel or DM)."""

    id: str
    name: str
    is_channel: bool = True
    is_private: bool = False
    is_dm: bool = False
    is_mpim: bool = False  # Multi-party IM
    messages: list[Message] = field(default_factory=list)
    threads: dict[str, Thread] = field(default_factory=dict)
