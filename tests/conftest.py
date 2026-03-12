"""Shared test fixtures."""

import pytest

from slump.models import Attachment, Conversation, Message, Reaction, User


@pytest.fixture
def sample_user() -> User:
    """Create a sample user."""
    return User(
        id="U12345678",
        name="testuser",
        display_name="Test User",
        real_name="Test J. User",
        is_bot=False,
    )


@pytest.fixture
def sample_bot_user() -> User:
    """Create a sample bot user."""
    return User(
        id="B12345678",
        name="testbot",
        display_name="Test Bot",
        real_name="",
        is_bot=True,
    )


@pytest.fixture
def sample_users(sample_user: User, sample_bot_user: User) -> dict[str, User]:
    """Create a mapping of sample users."""
    return {
        sample_user.id: sample_user,
        sample_bot_user.id: sample_bot_user,
    }


@pytest.fixture
def sample_message() -> Message:
    """Create a sample message."""
    return Message(
        ts="1709251200.123456",  # 2024-03-01 00:00:00 UTC
        user_id="U12345678",
        text="Hello, world!",
        thread_ts=None,
        reply_count=0,
        reactions=[],
        files=[],
        edited=False,
        subtype=None,
    )


@pytest.fixture
def sample_message_with_reactions() -> Message:
    """Create a sample message with reactions."""
    return Message(
        ts="1709251200.123456",
        user_id="U12345678",
        text="Great work everyone!",
        thread_ts=None,
        reply_count=0,
        reactions=[
            Reaction(name="+1", count=5, users=["U1", "U2", "U3", "U4", "U5"]),
            Reaction(name="heart", count=2, users=["U1", "U2"]),
        ],
        files=[],
        edited=False,
        subtype=None,
    )


@pytest.fixture
def sample_message_with_attachment() -> Message:
    """Create a sample message with a file attachment."""
    return Message(
        ts="1709251200.123456",
        user_id="U12345678",
        text="Here's the document",
        thread_ts=None,
        reply_count=0,
        reactions=[],
        files=[
            Attachment(
                id="F12345678",
                name="document.pdf",
                url_private="https://files.slack.com/files-pri/T123/document.pdf",
                mimetype="application/pdf",
                size=1024000,
            )
        ],
        edited=False,
        subtype=None,
    )


@pytest.fixture
def sample_thread_parent() -> Message:
    """Create a sample thread parent message."""
    return Message(
        ts="1709251200.000000",
        user_id="U12345678",
        text="Let's discuss this",
        thread_ts=None,
        reply_count=2,
        reactions=[],
        files=[],
        edited=False,
        subtype=None,
    )


@pytest.fixture
def sample_thread_reply() -> Message:
    """Create a sample thread reply message."""
    return Message(
        ts="1709251260.000000",  # 1 minute later
        user_id="U87654321",
        text="Good point!",
        thread_ts="1709251200.000000",
        reply_count=0,
        reactions=[],
        files=[],
        edited=False,
        subtype=None,
    )


@pytest.fixture
def sample_conversation() -> Conversation:
    """Create a sample conversation."""
    return Conversation(
        id="C12345678",
        name="general",
        is_channel=True,
        is_private=False,
        is_dm=False,
        is_mpim=False,
    )


@pytest.fixture
def sample_dm_conversation() -> Conversation:
    """Create a sample DM conversation."""
    return Conversation(
        id="D12345678",
        name="testuser",
        is_channel=False,
        is_private=True,
        is_dm=True,
        is_mpim=False,
    )
