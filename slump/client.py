"""Slack API client wrapper."""

import asyncio
import os
import time
from pathlib import Path
from typing import Any, AsyncIterator, Optional

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

from .models import Attachment, Conversation, Message, Reaction, User


class SlackClient:
    """Wrapper around the Slack SDK with rate limiting and pagination."""

    def __init__(self, token: Optional[str] = None):
        """Initialize the client.

        Args:
            token: Slack API token. If not provided, looks for SLACK_TOKEN env var
                   or reads from ~/.config/slump/token.
        """
        self.token = token or self._find_token()
        self._client = WebClient(token=self.token)
        self._user_cache: dict[str, User] = {}
        self._last_request_time: float = 0
        self._min_request_interval: float = 0.05  # 20 requests per second max

    def _find_token(self) -> str:
        """Find the Slack token from environment or config file."""
        # Check environment variable
        if token := os.environ.get("SLACK_TOKEN"):
            return token

        # Check config file
        config_path = Path.home() / ".config" / "slump" / "token"
        if config_path.exists():
            return config_path.read_text().strip()

        raise ValueError(
            "No Slack token found. Set SLACK_TOKEN environment variable "
            "or create ~/.config/slump/token"
        )

    async def _rate_limit(self) -> None:
        """Ensure we don't exceed rate limits."""
        elapsed = time.time() - self._last_request_time
        if elapsed < self._min_request_interval:
            await asyncio.sleep(self._min_request_interval - elapsed)
        self._last_request_time = time.time()

    def _api_call(self, method: str, **kwargs: Any) -> dict[str, Any]:
        """Make a rate-limited API call."""
        # Note: slack_sdk is synchronous, we wrap it for consistency
        try:
            response = getattr(self._client, method)(**kwargs)
            return response.data
        except SlackApiError as e:
            if e.response["error"] == "ratelimited":
                retry_after = int(e.response.headers.get("Retry-After", 1))
                time.sleep(retry_after)
                return self._api_call(method, **kwargs)
            raise

    async def get_conversation_info(self, channel_id: str) -> Conversation:
        """Get information about a channel or DM."""
        await self._rate_limit()
        response = self._api_call("conversations_info", channel=channel_id)
        channel = response["channel"]

        return Conversation(
            id=channel_id,
            name=channel.get("name", channel_id),
            is_channel=channel.get("is_channel", False),
            is_private=channel.get("is_private", False),
            is_dm=channel.get("is_im", False),
            is_mpim=channel.get("is_mpim", False),
        )

    def _parse_message(self, msg: dict[str, Any]) -> Message:
        """Parse a raw Slack message into our Message model."""
        reactions = [
            Reaction(name=r["name"], count=r["count"], users=r.get("users", []))
            for r in msg.get("reactions", [])
        ]

        files = [
            Attachment(
                id=f["id"],
                name=f.get("name", f["id"]),
                url_private=f.get("url_private", ""),
                mimetype=f.get("mimetype", ""),
                size=f.get("size", 0),
            )
            for f in msg.get("files", [])
        ]

        return Message(
            ts=msg["ts"],
            user_id=msg.get("user", msg.get("bot_id", "unknown")),
            text=msg.get("text", ""),
            thread_ts=msg.get("thread_ts"),
            reply_count=msg.get("reply_count", 0),
            reactions=reactions,
            files=files,
            edited="edited" in msg,
            subtype=msg.get("subtype"),
        )

    async def get_messages(
        self,
        channel_id: str,
        oldest: Optional[float] = None,
        latest: Optional[float] = None,
        limit: Optional[int] = None,
    ) -> AsyncIterator[Message]:
        """Fetch messages from a conversation with pagination.

        Args:
            channel_id: The channel or DM ID.
            oldest: Only messages after this Unix timestamp.
            latest: Only messages before this Unix timestamp.
            limit: Maximum number of messages to return.
        """
        cursor = None
        count = 0
        batch_size = min(200, limit) if limit else 200

        while True:
            await self._rate_limit()
            kwargs: dict[str, Any] = {
                "channel": channel_id,
                "limit": batch_size,
            }
            if cursor:
                kwargs["cursor"] = cursor
            if oldest:
                kwargs["oldest"] = str(oldest)
            if latest:
                kwargs["latest"] = str(latest)

            response = self._api_call("conversations_history", **kwargs)

            for msg in response.get("messages", []):
                yield self._parse_message(msg)
                count += 1
                if limit and count >= limit:
                    return

            # Check for more pages
            metadata = response.get("response_metadata", {})
            cursor = metadata.get("next_cursor")
            if not cursor:
                break

    async def get_thread_replies(
        self, channel_id: str, thread_ts: str
    ) -> AsyncIterator[Message]:
        """Fetch all replies in a thread.

        Args:
            channel_id: The channel ID.
            thread_ts: The timestamp of the parent message.
        """
        cursor = None

        while True:
            await self._rate_limit()
            kwargs: dict[str, Any] = {
                "channel": channel_id,
                "ts": thread_ts,
                "limit": 200,
            }
            if cursor:
                kwargs["cursor"] = cursor

            response = self._api_call("conversations_replies", **kwargs)

            for msg in response.get("messages", []):
                # Skip the parent message (it has ts == thread_ts)
                if msg["ts"] != thread_ts:
                    yield self._parse_message(msg)

            metadata = response.get("response_metadata", {})
            cursor = metadata.get("next_cursor")
            if not cursor:
                break

    async def get_single_message(
        self, channel_id: str, message_ts: str
    ) -> Optional[Message]:
        """Fetch a single message by its timestamp.

        Args:
            channel_id: The channel ID.
            message_ts: The message timestamp.
        """
        await self._rate_limit()
        response = self._api_call(
            "conversations_history",
            channel=channel_id,
            oldest=message_ts,
            latest=message_ts,
            inclusive=True,
            limit=1,
        )

        messages = response.get("messages", [])
        if messages:
            return self._parse_message(messages[0])
        return None

    async def get_user(self, user_id: str) -> User:
        """Fetch user information, with caching.

        Args:
            user_id: The Slack user ID.
        """
        if user_id in self._user_cache:
            return self._user_cache[user_id]

        await self._rate_limit()
        try:
            response = self._api_call("users_info", user=user_id)
            user_data = response["user"]
            user = User(
                id=user_id,
                name=user_data.get("name", user_id),
                display_name=user_data.get("profile", {}).get("display_name", ""),
                real_name=user_data.get("real_name", ""),
                is_bot=user_data.get("is_bot", False),
            )
        except SlackApiError:
            # User not found or deleted - return placeholder
            user = User(id=user_id, name=user_id, display_name=user_id)

        self._user_cache[user_id] = user
        return user

    async def get_users_bulk(self, user_ids: list[str]) -> dict[str, User]:
        """Fetch multiple users, utilizing cache.

        Args:
            user_ids: List of user IDs to fetch.
        """
        result: dict[str, User] = {}
        for user_id in user_ids:
            result[user_id] = await self.get_user(user_id)
        return result

    def get_file_auth_headers(self) -> dict[str, str]:
        """Get headers needed to download private files."""
        return {"Authorization": f"Bearer {self.token}"}
