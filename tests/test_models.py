"""Tests for data models."""

from datetime import datetime

import pytest

from slump.models import Attachment, Conversation, Message, Reaction, Thread, User


class TestUser:
    """Tests for User model."""

    def test_mention_name_uses_display_name(self) -> None:
        """Mention name prefers display_name."""
        user = User(
            id="U123",
            name="jsmith",
            display_name="John Smith",
            real_name="John Q. Smith",
        )
        assert user.mention_name == "John Smith"

    def test_mention_name_falls_back_to_name(self) -> None:
        """Mention name falls back to name if no display_name."""
        user = User(
            id="U123",
            name="jsmith",
            display_name="",
            real_name="John Q. Smith",
        )
        assert user.mention_name == "jsmith"

    def test_default_values(self) -> None:
        """Test default values are set correctly."""
        user = User(id="U123", name="test", display_name="Test")
        assert user.real_name == ""
        assert user.is_bot is False


class TestAttachment:
    """Tests for Attachment model."""

    def test_basic_attachment(self) -> None:
        """Test creating a basic attachment."""
        att = Attachment(
            id="F123",
            name="file.txt",
            url_private="https://example.com/file.txt",
        )
        assert att.id == "F123"
        assert att.name == "file.txt"
        assert att.mimetype == ""
        assert att.size == 0
        assert att.local_path is None

    def test_full_attachment(self) -> None:
        """Test creating an attachment with all fields."""
        att = Attachment(
            id="F123",
            name="image.png",
            url_private="https://example.com/image.png",
            mimetype="image/png",
            size=50000,
            local_path="downloads/image.png",
        )
        assert att.mimetype == "image/png"
        assert att.size == 50000
        assert att.local_path == "downloads/image.png"


class TestReaction:
    """Tests for Reaction model."""

    def test_basic_reaction(self) -> None:
        """Test creating a basic reaction."""
        reaction = Reaction(name="+1", count=3)
        assert reaction.name == "+1"
        assert reaction.count == 3
        assert reaction.users == []

    def test_reaction_with_users(self) -> None:
        """Test reaction with user list."""
        reaction = Reaction(name="heart", count=2, users=["U1", "U2"])
        assert len(reaction.users) == 2


class TestMessage:
    """Tests for Message model."""

    def test_datetime_conversion(self) -> None:
        """Test converting Slack timestamp to datetime."""
        msg = Message(ts="1709251200.123456", user_id="U123", text="test")
        dt = msg.datetime
        assert isinstance(dt, datetime)
        # 1709251200 = 2024-03-01 00:00:00 UTC (local time may differ)
        assert dt.year == 2024
        # Just verify it parses to a reasonable date, exact value depends on timezone
        assert dt.month in (2, 3)  # Feb 29 or Mar 1 depending on timezone

    def test_is_thread_parent(self) -> None:
        """Test thread parent detection."""
        parent = Message(ts="1234.5678", user_id="U123", text="", reply_count=5)
        assert parent.is_thread_parent is True

        not_parent = Message(ts="1234.5678", user_id="U123", text="", reply_count=0)
        assert not_parent.is_thread_parent is False

    def test_is_thread_reply(self) -> None:
        """Test thread reply detection."""
        reply = Message(
            ts="1234.9999",
            user_id="U123",
            text="",
            thread_ts="1234.5678",
        )
        assert reply.is_thread_reply is True

        # Parent message has thread_ts == ts
        parent = Message(
            ts="1234.5678",
            user_id="U123",
            text="",
            thread_ts="1234.5678",
            reply_count=1,
        )
        assert parent.is_thread_reply is False

        regular = Message(ts="1234.5678", user_id="U123", text="")
        assert regular.is_thread_reply is False

    def test_default_values(self) -> None:
        """Test default values are set correctly."""
        msg = Message(ts="1234.5678", user_id="U123", text="hello")
        assert msg.thread_ts is None
        assert msg.reply_count == 0
        assert msg.reactions == []
        assert msg.attachments == []
        assert msg.files == []
        assert msg.edited is False
        assert msg.subtype is None


class TestThread:
    """Tests for Thread model."""

    def test_empty_thread(self) -> None:
        """Test thread with no replies."""
        parent = Message(ts="1234.5678", user_id="U123", text="parent")
        thread = Thread(parent=parent)
        assert thread.parent == parent
        assert thread.replies == []

    def test_thread_with_replies(self) -> None:
        """Test thread with replies."""
        parent = Message(ts="1234.5678", user_id="U123", text="parent")
        reply1 = Message(
            ts="1234.6000", user_id="U456", text="reply1", thread_ts="1234.5678"
        )
        reply2 = Message(
            ts="1234.7000", user_id="U789", text="reply2", thread_ts="1234.5678"
        )
        thread = Thread(parent=parent, replies=[reply1, reply2])
        assert len(thread.replies) == 2


class TestConversation:
    """Tests for Conversation model."""

    def test_public_channel(self) -> None:
        """Test public channel conversation."""
        conv = Conversation(
            id="C123",
            name="general",
            is_channel=True,
            is_private=False,
        )
        assert conv.is_channel is True
        assert conv.is_private is False
        assert conv.is_dm is False
        assert conv.is_mpim is False

    def test_private_channel(self) -> None:
        """Test private channel conversation."""
        conv = Conversation(
            id="C123",
            name="secret",
            is_channel=True,
            is_private=True,
        )
        assert conv.is_channel is True
        assert conv.is_private is True

    def test_dm(self) -> None:
        """Test DM conversation."""
        conv = Conversation(
            id="D123",
            name="user",
            is_channel=False,
            is_dm=True,
        )
        assert conv.is_dm is True
        assert conv.is_channel is False

    def test_group_dm(self) -> None:
        """Test multi-party DM conversation."""
        conv = Conversation(
            id="G123",
            name="mpdm-user1--user2--user3",
            is_mpim=True,
        )
        assert conv.is_mpim is True

    def test_default_values(self) -> None:
        """Test default values."""
        conv = Conversation(id="C123", name="test")
        assert conv.messages == []
        assert conv.threads == {}
