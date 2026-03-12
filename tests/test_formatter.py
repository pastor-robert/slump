"""Tests for Markdown formatter."""

import pytest

from slump.formatter import EMOJI_MAP, MarkdownFormatter
from slump.models import Attachment, Conversation, Message, Reaction, User


@pytest.fixture
def users() -> dict[str, User]:
    """Create test users."""
    return {
        "U12345678": User(
            id="U12345678", name="alice", display_name="Alice Smith"
        ),
        "U87654321": User(
            id="U87654321", name="bob", display_name="Bob Jones"
        ),
    }


@pytest.fixture
def formatter(users: dict[str, User]) -> MarkdownFormatter:
    """Create a formatter with test users."""
    return MarkdownFormatter(users=users)


class TestEmojiMap:
    """Tests for emoji mapping."""

    def test_common_emojis_exist(self) -> None:
        """Test that common emojis are in the map."""
        assert "+1" in EMOJI_MAP
        assert "heart" in EMOJI_MAP
        assert "fire" in EMOJI_MAP
        assert "rocket" in EMOJI_MAP

    def test_emoji_values_are_unicode(self) -> None:
        """Test that emoji values are valid Unicode."""
        for name, emoji in EMOJI_MAP.items():
            assert len(emoji) >= 1, f"Empty emoji for {name}"


class TestMarkdownFormatterText:
    """Tests for text formatting."""

    def test_user_mention_resolution(self, formatter: MarkdownFormatter) -> None:
        """Test that user mentions are resolved."""
        text = "Hello <@U12345678>!"
        result = formatter._format_text(text)
        assert result == "Hello @Alice Smith!"

    def test_unknown_user_mention(self, formatter: MarkdownFormatter) -> None:
        """Test unknown user mentions show ID."""
        text = "Hello <@UUNKNOWN>!"
        result = formatter._format_text(text)
        assert result == "Hello @UUNKNOWN!"

    def test_channel_mention_with_name(self, formatter: MarkdownFormatter) -> None:
        """Test channel mentions with name are resolved."""
        text = "Check out <#C123ABC|general>"
        result = formatter._format_text(text)
        assert result == "Check out #general"

    def test_channel_mention_without_name(self, formatter: MarkdownFormatter) -> None:
        """Test channel mentions without name use ID."""
        text = "Check out <#C123ABC>"
        result = formatter._format_text(text)
        assert result == "Check out #C123ABC"

    def test_link_with_text(self, formatter: MarkdownFormatter) -> None:
        """Test links with display text."""
        text = "Visit <https://example.com|our website>"
        result = formatter._format_text(text)
        assert result == "Visit [our website](https://example.com)"

    def test_link_without_text(self, formatter: MarkdownFormatter) -> None:
        """Test bare links."""
        text = "Visit <https://example.com>"
        result = formatter._format_text(text)
        assert result == "Visit https://example.com"

    def test_emoji_conversion(self, formatter: MarkdownFormatter) -> None:
        """Test emoji codes are converted."""
        text = "Great job! :+1: :heart:"
        result = formatter._format_text(text)
        assert "\U0001F44D" in result  # thumbs up
        assert "\u2764" in result  # heart

    def test_emoji_conversion_disabled(self, users: dict[str, User]) -> None:
        """Test emoji conversion can be disabled."""
        formatter = MarkdownFormatter(users=users, convert_emoji=False)
        text = "Great job! :+1:"
        result = formatter._format_text(text)
        assert result == "Great job! :+1:"

    def test_unknown_emoji_preserved(self, formatter: MarkdownFormatter) -> None:
        """Test unknown emoji codes are preserved."""
        text = ":custom_emoji:"
        result = formatter._format_text(text)
        assert result == ":custom_emoji:"

    def test_strikethrough_conversion(self, formatter: MarkdownFormatter) -> None:
        """Test Slack ~strike~ to Markdown ~~strike~~."""
        text = "This is ~deleted~ text"
        result = formatter._format_text(text)
        assert result == "This is ~~deleted~~ text"

    def test_multiple_formatting(self, formatter: MarkdownFormatter) -> None:
        """Test multiple formatting elements together."""
        text = "Hey <@U12345678>, check <https://example.com|this> :+1:"
        result = formatter._format_text(text)
        assert "@Alice Smith" in result
        assert "[this](https://example.com)" in result
        assert "\U0001F44D" in result


class TestMarkdownFormatterReactions:
    """Tests for reaction formatting."""

    def test_single_reaction(self, formatter: MarkdownFormatter) -> None:
        """Test formatting a single reaction."""
        reactions = [Reaction(name="+1", count=3, users=[])]
        result = formatter._format_reactions(reactions)
        assert "\U0001F44D 3" in result

    def test_multiple_reactions(self, formatter: MarkdownFormatter) -> None:
        """Test formatting multiple reactions."""
        reactions = [
            Reaction(name="+1", count=3, users=[]),
            Reaction(name="heart", count=2, users=[]),
        ]
        result = formatter._format_reactions(reactions)
        assert "\U0001F44D 3" in result
        assert "2" in result

    def test_no_reactions(self, formatter: MarkdownFormatter) -> None:
        """Test empty reactions list."""
        result = formatter._format_reactions([])
        assert result == ""

    def test_reactions_disabled(self, users: dict[str, User]) -> None:
        """Test reactions can be disabled."""
        formatter = MarkdownFormatter(users=users, include_reactions=False)
        reactions = [Reaction(name="+1", count=3, users=[])]
        result = formatter._format_reactions(reactions)
        assert result == ""


class TestMarkdownFormatterAttachments:
    """Tests for attachment formatting."""

    def test_attachment_with_local_path(self) -> None:
        """Test attachment with downloaded file."""
        formatter = MarkdownFormatter(users={}, attachment_dir="files")
        files = [
            Attachment(
                id="F123",
                name="doc.pdf",
                url_private="https://...",
                local_path="doc.pdf",
            )
        ]
        result = formatter._format_attachments(files)
        assert "[doc.pdf](files/doc.pdf)" in result
        assert "\U0001F4CE" in result  # paperclip

    def test_attachment_without_local_path(self) -> None:
        """Test attachment that wasn't downloaded."""
        formatter = MarkdownFormatter(users={})
        files = [
            Attachment(
                id="F123",
                name="doc.pdf",
                url_private="https://...",
            )
        ]
        result = formatter._format_attachments(files)
        assert "doc.pdf" in result
        assert "](files/" not in result

    def test_no_attachments(self, formatter: MarkdownFormatter) -> None:
        """Test empty attachments list."""
        result = formatter._format_attachments([])
        assert result == ""


class TestMarkdownFormatterMessage:
    """Tests for full message formatting."""

    def test_basic_message(self, formatter: MarkdownFormatter) -> None:
        """Test formatting a basic message."""
        msg = Message(ts="1709251200.123456", user_id="U12345678", text="Hello!")
        result = formatter.format_message(msg)
        assert "**@Alice Smith**" in result
        assert "Hello!" in result
        assert "AM" in result or "PM" in result  # time formatted

    def test_edited_message(self, formatter: MarkdownFormatter) -> None:
        """Test edited message shows indicator."""
        msg = Message(
            ts="1709251200.123456",
            user_id="U12345678",
            text="Hello!",
            edited=True,
        )
        result = formatter.format_message(msg)
        assert "(edited)" in result

    def test_thread_reply_indicator(self, formatter: MarkdownFormatter) -> None:
        """Test thread reply shows indicator."""
        msg = Message(
            ts="1709251260.123456",
            user_id="U12345678",
            text="Reply",
            thread_ts="1709251200.123456",
        )
        result = formatter.format_message(msg)
        assert "[thread reply]" in result

    def test_thread_reply_indented(self, formatter: MarkdownFormatter) -> None:
        """Test thread reply can be indented."""
        msg = Message(
            ts="1709251260.123456",
            user_id="U12345678",
            text="Reply",
            thread_ts="1709251200.123456",
        )
        result = formatter.format_message(msg, indent=True)
        assert result.startswith(">")

    def test_channel_join_message(self, formatter: MarkdownFormatter) -> None:
        """Test channel join system message."""
        msg = Message(
            ts="1709251200.123456",
            user_id="U12345678",
            text="",
            subtype="channel_join",
        )
        result = formatter.format_message(msg)
        assert "joined" in result.lower()

    def test_unknown_user(self, formatter: MarkdownFormatter) -> None:
        """Test message from unknown user."""
        msg = Message(ts="1709251200.123456", user_id="UUNKNOWN", text="Hi")
        result = formatter.format_message(msg)
        assert "@UUNKNOWN" in result


class TestMarkdownFormatterConversation:
    """Tests for full conversation formatting."""

    def test_channel_header(self, formatter: MarkdownFormatter) -> None:
        """Test channel header formatting."""
        conv = Conversation(id="C123", name="general", is_channel=True)
        messages = [
            Message(ts="1709251200.123456", user_id="U12345678", text="Hello")
        ]
        result = formatter.format_conversation(conv, messages, {})
        assert "# #general" in result

    def test_private_channel_header(self, formatter: MarkdownFormatter) -> None:
        """Test private channel shows lock icon."""
        conv = Conversation(
            id="C123", name="secret", is_channel=True, is_private=True
        )
        messages = [
            Message(ts="1709251200.123456", user_id="U12345678", text="Hello")
        ]
        result = formatter.format_conversation(conv, messages, {})
        assert "\U0001F512" in result  # lock icon

    def test_dm_header(self, formatter: MarkdownFormatter) -> None:
        """Test DM header formatting."""
        conv = Conversation(id="D123", name="alice", is_dm=True, is_channel=False)
        messages = [
            Message(ts="1709251200.123456", user_id="U12345678", text="Hello")
        ]
        result = formatter.format_conversation(conv, messages, {})
        assert "Direct Message" in result

    def test_date_grouping(self, formatter: MarkdownFormatter) -> None:
        """Test messages are grouped by date."""
        messages = [
            Message(ts="1709251200.123456", user_id="U12345678", text="Day 1"),
            Message(ts="1709337600.123456", user_id="U12345678", text="Day 2"),
        ]
        conv = Conversation(id="C123", name="test")
        result = formatter.format_conversation(conv, messages, {})
        # Check that there are two different date headers (exact dates depend on timezone)
        import re
        date_headers = re.findall(r"## \d{4}-\d{2}-\d{2}", result)
        assert len(date_headers) == 2
        assert date_headers[0] != date_headers[1]

    def test_thread_replies_included(self, formatter: MarkdownFormatter) -> None:
        """Test thread replies are shown under parent."""
        parent = Message(
            ts="1709251200.000000",
            user_id="U12345678",
            text="Question?",
            reply_count=1,
        )
        reply = Message(
            ts="1709251260.000000",
            user_id="U87654321",
            text="Answer!",
            thread_ts="1709251200.000000",
        )
        conv = Conversation(id="C123", name="test")
        threads = {"1709251200.000000": [reply]}
        result = formatter.format_conversation(conv, [parent], threads)
        assert "Question?" in result
        assert "Answer!" in result
        # Reply should be indented
        assert "> **@Bob Jones**" in result

    def test_messages_sorted_oldest_first(self, formatter: MarkdownFormatter) -> None:
        """Test messages are sorted chronologically."""
        messages = [
            Message(ts="1709251300.000000", user_id="U12345678", text="Second"),
            Message(ts="1709251200.000000", user_id="U12345678", text="First"),
        ]
        conv = Conversation(id="C123", name="test")
        result = formatter.format_conversation(conv, messages, {})
        first_pos = result.find("First")
        second_pos = result.find("Second")
        assert first_pos < second_pos
