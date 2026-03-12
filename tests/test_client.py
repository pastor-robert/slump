"""Tests for Slack client."""

import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from slack_sdk.errors import SlackApiError

from slump.client import SlackClient
from slump.models import Message, Reaction, User


class TestSlackClientInit:
    """Tests for client initialization."""

    def test_init_with_token(self) -> None:
        """Test initialization with explicit token."""
        client = SlackClient(token="xoxb-test-token")
        assert client.token == "xoxb-test-token"

    def test_init_from_env(self) -> None:
        """Test initialization from environment variable."""
        with patch.dict(os.environ, {"SLACK_TOKEN": "xoxb-env-token"}):
            client = SlackClient()
            assert client.token == "xoxb-env-token"

    def test_init_from_config_file(self, tmp_path: Path) -> None:
        """Test initialization from config file."""
        config_dir = tmp_path / ".config" / "slump"
        config_dir.mkdir(parents=True)
        (config_dir / "token").write_text("xoxb-file-token\n")

        with patch.dict(os.environ, {}, clear=True):
            # Remove SLACK_TOKEN if present
            os.environ.pop("SLACK_TOKEN", None)
            with patch("pathlib.Path.home", return_value=tmp_path):
                client = SlackClient()
                assert client.token == "xoxb-file-token"

    def test_init_no_token_raises(self, tmp_path: Path) -> None:
        """Test that missing token raises ValueError."""
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("SLACK_TOKEN", None)
            with patch("pathlib.Path.home", return_value=tmp_path):
                with pytest.raises(ValueError, match="No Slack token found"):
                    SlackClient()


class TestSlackClientParseMessage:
    """Tests for message parsing."""

    @pytest.fixture
    def client(self) -> SlackClient:
        """Create a client for testing."""
        return SlackClient(token="xoxb-test")

    def test_parse_basic_message(self, client: SlackClient) -> None:
        """Test parsing a basic message."""
        raw = {
            "ts": "1234567890.123456",
            "user": "U12345678",
            "text": "Hello, world!",
        }
        msg = client._parse_message(raw)

        assert msg.ts == "1234567890.123456"
        assert msg.user_id == "U12345678"
        assert msg.text == "Hello, world!"
        assert msg.thread_ts is None
        assert msg.reply_count == 0
        assert msg.reactions == []
        assert msg.files == []
        assert msg.edited is False
        assert msg.subtype is None

    def test_parse_thread_parent(self, client: SlackClient) -> None:
        """Test parsing a thread parent message."""
        raw = {
            "ts": "1234567890.123456",
            "user": "U12345678",
            "text": "Thread parent",
            "reply_count": 5,
        }
        msg = client._parse_message(raw)

        assert msg.reply_count == 5
        assert msg.is_thread_parent is True

    def test_parse_thread_reply(self, client: SlackClient) -> None:
        """Test parsing a thread reply."""
        raw = {
            "ts": "1234567890.999999",
            "user": "U12345678",
            "text": "Reply",
            "thread_ts": "1234567890.123456",
        }
        msg = client._parse_message(raw)

        assert msg.thread_ts == "1234567890.123456"
        assert msg.is_thread_reply is True

    def test_parse_message_with_reactions(self, client: SlackClient) -> None:
        """Test parsing a message with reactions."""
        raw = {
            "ts": "1234567890.123456",
            "user": "U12345678",
            "text": "React to this!",
            "reactions": [
                {"name": "+1", "count": 3, "users": ["U1", "U2", "U3"]},
                {"name": "heart", "count": 1, "users": ["U1"]},
            ],
        }
        msg = client._parse_message(raw)

        assert len(msg.reactions) == 2
        assert msg.reactions[0].name == "+1"
        assert msg.reactions[0].count == 3
        assert len(msg.reactions[0].users) == 3

    def test_parse_message_with_files(self, client: SlackClient) -> None:
        """Test parsing a message with file attachments."""
        raw = {
            "ts": "1234567890.123456",
            "user": "U12345678",
            "text": "Here's a file",
            "files": [
                {
                    "id": "F123",
                    "name": "document.pdf",
                    "url_private": "https://files.slack.com/...",
                    "mimetype": "application/pdf",
                    "size": 1024000,
                },
            ],
        }
        msg = client._parse_message(raw)

        assert len(msg.files) == 1
        assert msg.files[0].id == "F123"
        assert msg.files[0].name == "document.pdf"
        assert msg.files[0].mimetype == "application/pdf"
        assert msg.files[0].size == 1024000

    def test_parse_edited_message(self, client: SlackClient) -> None:
        """Test parsing an edited message."""
        raw = {
            "ts": "1234567890.123456",
            "user": "U12345678",
            "text": "Edited text",
            "edited": {"user": "U12345678", "ts": "1234567899.000000"},
        }
        msg = client._parse_message(raw)

        assert msg.edited is True

    def test_parse_bot_message(self, client: SlackClient) -> None:
        """Test parsing a bot message."""
        raw = {
            "ts": "1234567890.123456",
            "bot_id": "B12345678",
            "text": "Bot message",
            "subtype": "bot_message",
        }
        msg = client._parse_message(raw)

        assert msg.user_id == "B12345678"
        assert msg.subtype == "bot_message"

    def test_parse_missing_user(self, client: SlackClient) -> None:
        """Test parsing a message with missing user field."""
        raw = {
            "ts": "1234567890.123456",
            "text": "Mystery message",
        }
        msg = client._parse_message(raw)

        assert msg.user_id == "unknown"


class TestSlackClientApiCalls:
    """Tests for API call handling."""

    @pytest.fixture
    def client(self) -> SlackClient:
        """Create a client for testing."""
        return SlackClient(token="xoxb-test")

    def test_api_call_success(self, client: SlackClient) -> None:
        """Test successful API call."""
        mock_response = MagicMock()
        mock_response.data = {"ok": True, "channel": {"id": "C123"}}

        with patch.object(
            client._client, "conversations_info", return_value=mock_response
        ):
            result = client._api_call("conversations_info", channel="C123")

        assert result == {"ok": True, "channel": {"id": "C123"}}

    def test_api_call_rate_limit_retry(self, client: SlackClient) -> None:
        """Test that rate-limited calls are retried."""
        error_response = MagicMock()
        error_response.__getitem__ = lambda self, key: "ratelimited"
        error_response.headers = {"Retry-After": "0"}

        success_response = MagicMock()
        success_response.data = {"ok": True}

        call_count = 0

        def mock_api_call(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise SlackApiError("rate limited", error_response)
            return success_response

        with patch.object(
            client._client, "conversations_info", side_effect=mock_api_call
        ):
            result = client._api_call("conversations_info", channel="C123")

        assert call_count == 2
        assert result == {"ok": True}


class TestSlackClientGetUser:
    """Tests for user fetching."""

    @pytest.fixture
    def client(self) -> SlackClient:
        """Create a client for testing."""
        return SlackClient(token="xoxb-test")

    @pytest.mark.asyncio
    async def test_get_user_success(self, client: SlackClient) -> None:
        """Test successful user fetch."""
        mock_response = MagicMock()
        mock_response.data = {
            "ok": True,
            "user": {
                "id": "U12345678",
                "name": "testuser",
                "real_name": "Test User",
                "profile": {"display_name": "Test"},
                "is_bot": False,
            },
        }

        with patch.object(client._client, "users_info", return_value=mock_response):
            user = await client.get_user("U12345678")

        assert user.id == "U12345678"
        assert user.name == "testuser"
        assert user.display_name == "Test"
        assert user.real_name == "Test User"
        assert user.is_bot is False

    @pytest.mark.asyncio
    async def test_get_user_cached(self, client: SlackClient) -> None:
        """Test that users are cached."""
        cached_user = User(
            id="U12345678", name="cached", display_name="Cached User"
        )
        client._user_cache["U12345678"] = cached_user

        with patch.object(client._client, "users_info") as mock_api:
            user = await client.get_user("U12345678")

        assert user == cached_user
        mock_api.assert_not_called()

    @pytest.mark.asyncio
    async def test_get_user_not_found(self, client: SlackClient) -> None:
        """Test handling of user not found error."""
        error_response = MagicMock()
        error_response.__getitem__ = lambda self, key: "user_not_found"

        with patch.object(
            client._client,
            "users_info",
            side_effect=SlackApiError("user not found", error_response),
        ):
            user = await client.get_user("U99999999")

        # Should return placeholder user
        assert user.id == "U99999999"
        assert user.name == "U99999999"

    @pytest.mark.asyncio
    async def test_get_users_bulk(self, client: SlackClient) -> None:
        """Test fetching multiple users."""
        users_data = {
            "U1": {"name": "user1", "profile": {"display_name": "User 1"}},
            "U2": {"name": "user2", "profile": {"display_name": "User 2"}},
        }

        def mock_users_info(user: str):
            response = MagicMock()
            response.data = {
                "ok": True,
                "user": {
                    "id": user,
                    **users_data[user],
                    "is_bot": False,
                    "real_name": "",
                },
            }
            return response

        with patch.object(
            client._client, "users_info", side_effect=mock_users_info
        ):
            users = await client.get_users_bulk(["U1", "U2"])

        assert len(users) == 2
        assert users["U1"].name == "user1"
        assert users["U2"].name == "user2"


class TestSlackClientAuthHeaders:
    """Tests for authentication headers."""

    def test_get_file_auth_headers(self) -> None:
        """Test getting auth headers for file downloads."""
        client = SlackClient(token="xoxb-my-token")
        headers = client.get_file_auth_headers()

        assert headers == {"Authorization": "Bearer xoxb-my-token"}
