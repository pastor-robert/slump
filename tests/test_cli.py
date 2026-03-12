"""Tests for CLI."""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from click.testing import CliRunner

from slump.cli import main, parse_timestamp


class TestParseTimestamp:
    """Tests for timestamp parsing."""

    def test_parse_slack_timestamp(self) -> None:
        """Test parsing Slack timestamp format."""
        result = parse_timestamp("1709251200.123456")
        assert result == 1709251200.123456

    def test_parse_unix_timestamp(self) -> None:
        """Test parsing Unix timestamp."""
        result = parse_timestamp("1709251200")
        assert result == 1709251200.0

    def test_parse_iso_date(self) -> None:
        """Test parsing ISO date."""
        result = parse_timestamp("2024-03-01")
        dt = datetime.fromtimestamp(result)
        assert dt.year == 2024
        assert dt.month == 3
        assert dt.day == 1

    def test_parse_iso_datetime(self) -> None:
        """Test parsing ISO datetime."""
        result = parse_timestamp("2024-03-01T12:30:45")
        dt = datetime.fromtimestamp(result)
        assert dt.year == 2024
        assert dt.month == 3
        assert dt.day == 1
        assert dt.hour == 12
        assert dt.minute == 30

    def test_parse_datetime_with_space(self) -> None:
        """Test parsing datetime with space separator."""
        result = parse_timestamp("2024-03-01 12:30:45")
        dt = datetime.fromtimestamp(result)
        assert dt.hour == 12

    def test_parse_invalid_raises(self) -> None:
        """Test that invalid timestamps raise BadParameter."""
        from click import BadParameter

        with pytest.raises(BadParameter):
            parse_timestamp("not-a-timestamp")

        with pytest.raises(BadParameter):
            parse_timestamp("March 1, 2024")


class TestCli:
    """Tests for CLI commands."""

    @pytest.fixture
    def runner(self) -> CliRunner:
        """Create a CLI test runner."""
        return CliRunner()

    def test_help(self, runner: CliRunner) -> None:
        """Test --help flag."""
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "Dump a Slack conversation" in result.output
        assert "CHANNEL_ID" in result.output

    def test_version(self, runner: CliRunner) -> None:
        """Test --version flag."""
        result = runner.invoke(main, ["--version"])
        assert result.exit_code == 0
        assert "0.1.0" in result.output

    def test_missing_channel_id(self, runner: CliRunner) -> None:
        """Test that missing channel ID shows error."""
        result = runner.invoke(main, [])
        assert result.exit_code != 0
        assert "Missing argument" in result.output

    def test_no_token_error(self, runner: CliRunner) -> None:
        """Test error when no token is available."""
        with patch.dict("os.environ", {}, clear=True):
            # Make sure token file doesn't exist
            with patch("pathlib.Path.exists", return_value=False):
                result = runner.invoke(main, ["C12345678"])

        assert result.exit_code != 0
        assert "No Slack token found" in result.output

    @patch("slump.cli.asyncio.run")
    def test_basic_invocation(
        self, mock_run: MagicMock, runner: CliRunner
    ) -> None:
        """Test basic CLI invocation."""
        result = runner.invoke(
            main,
            ["C12345678", "--token", "xoxb-test"],
        )

        mock_run.assert_called_once()
        # Check the coroutine was created with right args
        call_args = mock_run.call_args

        # We can't easily inspect the coroutine, but we verified it was called

    @patch("slump.cli.asyncio.run")
    def test_output_option(
        self, mock_run: MagicMock, runner: CliRunner
    ) -> None:
        """Test -o/--output option."""
        result = runner.invoke(
            main,
            ["C12345678", "-o", "custom.md", "--token", "xoxb-test"],
        )
        mock_run.assert_called_once()

    @patch("slump.cli.asyncio.run")
    def test_message_option(
        self, mock_run: MagicMock, runner: CliRunner
    ) -> None:
        """Test -m/--message option."""
        result = runner.invoke(
            main,
            ["C12345678", "-m", "1234567890.123456", "--token", "xoxb-test"],
        )
        mock_run.assert_called_once()

    @patch("slump.cli.asyncio.run")
    def test_thread_option(
        self, mock_run: MagicMock, runner: CliRunner
    ) -> None:
        """Test -t/--thread option."""
        result = runner.invoke(
            main,
            ["C12345678", "-t", "1234567890.123456", "--token", "xoxb-test"],
        )
        mock_run.assert_called_once()

    @patch("slump.cli.asyncio.run")
    def test_date_range_options(
        self, mock_run: MagicMock, runner: CliRunner
    ) -> None:
        """Test --oldest and --latest options."""
        result = runner.invoke(
            main,
            [
                "C12345678",
                "--oldest",
                "2024-01-01",
                "--latest",
                "2024-03-01",
                "--token",
                "xoxb-test",
            ],
        )
        mock_run.assert_called_once()

    @patch("slump.cli.asyncio.run")
    def test_no_attachments_flag(
        self, mock_run: MagicMock, runner: CliRunner
    ) -> None:
        """Test --no-attachments flag."""
        result = runner.invoke(
            main,
            ["C12345678", "--no-attachments", "--token", "xoxb-test"],
        )
        mock_run.assert_called_once()

    @patch("slump.cli.asyncio.run")
    def test_no_threads_flag(
        self, mock_run: MagicMock, runner: CliRunner
    ) -> None:
        """Test --no-threads flag."""
        result = runner.invoke(
            main,
            ["C12345678", "--no-threads", "--token", "xoxb-test"],
        )
        mock_run.assert_called_once()

    @patch("slump.cli.asyncio.run")
    def test_json_flag(
        self, mock_run: MagicMock, runner: CliRunner
    ) -> None:
        """Test --json flag."""
        result = runner.invoke(
            main,
            ["C12345678", "--json", "--token", "xoxb-test"],
        )
        mock_run.assert_called_once()

    @patch("slump.cli.asyncio.run")
    def test_max_size_option(
        self, mock_run: MagicMock, runner: CliRunner
    ) -> None:
        """Test --max-size option."""
        result = runner.invoke(
            main,
            ["C12345678", "--max-size", "50", "--token", "xoxb-test"],
        )
        mock_run.assert_called_once()

    @patch("slump.cli.asyncio.run")
    def test_token_from_env(
        self, mock_run: MagicMock, runner: CliRunner
    ) -> None:
        """Test token from environment variable."""
        result = runner.invoke(
            main,
            ["C12345678"],
            env={"SLACK_TOKEN": "xoxb-from-env"},
        )
        mock_run.assert_called_once()


class TestRunDump:
    """Tests for the run_dump async function."""

    @pytest.mark.asyncio
    async def test_conversation_not_found(self) -> None:
        """Test handling when conversation is not found."""
        from slump.cli import run_dump

        with patch("slump.cli.SlackClient") as MockClient:
            mock_client = MockClient.return_value
            mock_client.get_conversation_info = AsyncMock(
                side_effect=Exception("channel_not_found")
            )

            with pytest.raises(SystemExit):
                await run_dump(
                    channel_id="C99999999",
                    output=None,
                    message_ts=None,
                    thread_ts=None,
                    oldest=None,
                    latest=None,
                    no_attachments=True,
                    no_threads=True,
                    output_json=False,
                    max_size_mb=100,
                    token="xoxb-test",
                )

    @pytest.mark.asyncio
    async def test_single_message_not_found(self, tmp_path) -> None:
        """Test handling when single message is not found."""
        from slump.cli import run_dump
        from slump.models import Conversation

        with patch("slump.cli.SlackClient") as MockClient:
            mock_client = MockClient.return_value
            mock_client.get_conversation_info = AsyncMock(
                return_value=Conversation(id="C123", name="test")
            )
            mock_client.get_single_message = AsyncMock(return_value=None)

            with pytest.raises(SystemExit):
                await run_dump(
                    channel_id="C123",
                    output=str(tmp_path / "out.md"),
                    message_ts="9999999999.999999",
                    thread_ts=None,
                    oldest=None,
                    latest=None,
                    no_attachments=True,
                    no_threads=True,
                    output_json=False,
                    max_size_mb=100,
                    token="xoxb-test",
                )

    @pytest.mark.asyncio
    async def test_successful_dump(self, tmp_path) -> None:
        """Test successful conversation dump."""
        from slump.cli import run_dump
        from slump.models import Conversation, Message, User

        output_file = tmp_path / "out.md"

        with patch("slump.cli.SlackClient") as MockClient:
            mock_client = MockClient.return_value
            mock_client.get_conversation_info = AsyncMock(
                return_value=Conversation(id="C123", name="test-channel")
            )

            # Mock async generator for messages
            async def mock_messages(*args, **kwargs):
                yield Message(ts="1709251200.000000", user_id="U123", text="Hello")
                yield Message(ts="1709251260.000000", user_id="U456", text="World")

            mock_client.get_messages = mock_messages
            mock_client.get_users_bulk = AsyncMock(
                return_value={
                    "U123": User(id="U123", name="alice", display_name="Alice"),
                    "U456": User(id="U456", name="bob", display_name="Bob"),
                }
            )
            mock_client.get_file_auth_headers = MagicMock(
                return_value={"Authorization": "Bearer test"}
            )

            await run_dump(
                channel_id="C123",
                output=str(output_file),
                message_ts=None,
                thread_ts=None,
                oldest=None,
                latest=None,
                no_attachments=True,
                no_threads=True,
                output_json=False,
                max_size_mb=100,
                token="xoxb-test",
            )

        assert output_file.exists()
        content = output_file.read_text()
        assert "#test-channel" in content
        assert "Hello" in content
        assert "World" in content
