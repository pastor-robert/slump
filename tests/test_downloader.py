"""Tests for attachment downloader."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from slump.downloader import AttachmentDownloader, sanitize_filename
from slump.models import Attachment, Message


class TestSanitizeFilename:
    """Tests for filename sanitization."""

    def test_safe_filename_unchanged(self) -> None:
        """Test that safe filenames are unchanged."""
        assert sanitize_filename("document.pdf") == "document.pdf"
        assert sanitize_filename("my_file-v2.txt") == "my_file-v2.txt"

    def test_removes_invalid_characters(self) -> None:
        """Test that invalid characters are replaced."""
        assert sanitize_filename('file<>:"/\\|?*.txt') == "file_________.txt"

    def test_replaces_spaces(self) -> None:
        """Test that spaces are replaced with underscores."""
        assert sanitize_filename("my file name.pdf") == "my_file_name.pdf"

    def test_multiple_spaces(self) -> None:
        """Test that multiple spaces become single underscore."""
        assert sanitize_filename("my   file.pdf") == "my_file.pdf"

    def test_truncates_long_names(self) -> None:
        """Test that very long names are truncated."""
        long_name = "a" * 250 + ".pdf"
        result = sanitize_filename(long_name)
        assert len(result) <= 200
        assert result.endswith(".pdf")

    def test_preserves_extension_on_truncation(self) -> None:
        """Test that extension is preserved when truncating."""
        long_name = "a" * 250 + ".docx"
        result = sanitize_filename(long_name)
        assert result.endswith(".docx")


class TestAttachmentDownloader:
    """Tests for AttachmentDownloader class."""

    @pytest.fixture
    def downloader(self, tmp_path: Path) -> AttachmentDownloader:
        """Create a downloader with temp directory."""
        return AttachmentDownloader(
            output_dir=tmp_path,
            auth_headers={"Authorization": "Bearer xoxb-test"},
            max_size_mb=10,
            concurrency=2,
        )

    def test_init(self, tmp_path: Path) -> None:
        """Test downloader initialization."""
        dl = AttachmentDownloader(
            output_dir=tmp_path,
            auth_headers={"Authorization": "Bearer test"},
            max_size_mb=50,
            concurrency=3,
        )
        assert dl.output_dir == tmp_path
        assert dl.max_size_bytes == 50 * 1024 * 1024
        assert dl._downloaded == {}

    @pytest.mark.asyncio
    async def test_skip_large_file(
        self, downloader: AttachmentDownloader, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Test that files over size limit are skipped."""
        large_attachment = Attachment(
            id="F123",
            name="huge.zip",
            url_private="https://example.com/huge.zip",
            size=100 * 1024 * 1024,  # 100 MB, over 10 MB limit
        )

        # Mock session
        mock_session = AsyncMock()

        result = await downloader._download_file(mock_session, large_attachment)
        assert result is None
        captured = capsys.readouterr()
        assert "Skipping" in captured.out

    @pytest.mark.asyncio
    async def test_skip_no_url(self, downloader: AttachmentDownloader) -> None:
        """Test that files without URL are skipped."""
        attachment = Attachment(
            id="F123",
            name="nourl.txt",
            url_private="",
        )

        mock_session = AsyncMock()
        result = await downloader._download_file(mock_session, attachment)
        assert result is None

    @pytest.mark.asyncio
    async def test_download_success(
        self, downloader: AttachmentDownloader, tmp_path: Path
    ) -> None:
        """Test successful file download."""
        attachment = Attachment(
            id="F123",
            name="test.txt",
            url_private="https://example.com/test.txt",
            size=100,
        )

        # Mock response with proper async context manager
        mock_response = MagicMock()
        mock_response.status = 200
        mock_response.content.iter_chunked.return_value = AsyncIterator([b"Hello, World!"])

        # Create async context manager mock
        mock_cm = MagicMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_response)
        mock_cm.__aexit__ = AsyncMock(return_value=None)

        mock_session = MagicMock()
        mock_session.get.return_value = mock_cm

        result = await downloader._download_file(mock_session, attachment)

        assert result == "test.txt"
        assert (tmp_path / "test.txt").exists()
        assert downloader._downloaded["F123"] == "test.txt"

    @pytest.mark.asyncio
    async def test_download_http_error(
        self, downloader: AttachmentDownloader, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Test handling of HTTP errors."""
        attachment = Attachment(
            id="F123",
            name="test.txt",
            url_private="https://example.com/test.txt",
            size=100,
        )

        mock_response = MagicMock()
        mock_response.status = 404

        mock_cm = MagicMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_response)
        mock_cm.__aexit__ = AsyncMock(return_value=None)

        mock_session = MagicMock()
        mock_session.get.return_value = mock_cm

        result = await downloader._download_file(mock_session, attachment)

        assert result is None
        captured = capsys.readouterr()
        assert "Failed" in captured.out
        assert "404" in captured.out

    @pytest.mark.asyncio
    async def test_duplicate_filename_handling(
        self, downloader: AttachmentDownloader, tmp_path: Path
    ) -> None:
        """Test that duplicate filenames get numbered."""
        # Create existing file
        (tmp_path / "test.txt").write_text("existing")

        attachment = Attachment(
            id="F123",
            name="test.txt",
            url_private="https://example.com/test.txt",
            size=100,
        )

        mock_response = MagicMock()
        mock_response.status = 200
        mock_response.content.iter_chunked.return_value = AsyncIterator([b"New content"])

        mock_cm = MagicMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_response)
        mock_cm.__aexit__ = AsyncMock(return_value=None)

        mock_session = MagicMock()
        mock_session.get.return_value = mock_cm

        result = await downloader._download_file(mock_session, attachment)

        assert result == "test_1.txt"
        assert (tmp_path / "test.txt").read_text() == "existing"
        assert (tmp_path / "test_1.txt").exists()

    @pytest.mark.asyncio
    async def test_cached_download(
        self, downloader: AttachmentDownloader
    ) -> None:
        """Test that already downloaded files are not re-downloaded."""
        downloader._downloaded["F123"] = "cached.txt"

        attachment = Attachment(
            id="F123",
            name="test.txt",
            url_private="https://example.com/test.txt",
            size=100,
        )

        mock_session = AsyncMock()
        result = await downloader._download_file(mock_session, attachment)

        assert result == "cached.txt"
        mock_session.get.assert_not_called()

    @pytest.mark.asyncio
    async def test_download_all_empty(self, downloader: AttachmentDownloader) -> None:
        """Test download_all with no files."""
        result = await downloader.download_all([])
        assert result == {}

    @pytest.mark.asyncio
    async def test_download_all_with_progress(
        self, downloader: AttachmentDownloader
    ) -> None:
        """Test download_all calls progress callback."""
        msg = Message(
            ts="1234.5678",
            user_id="U123",
            text="",
            files=[
                Attachment(
                    id="F1",
                    name="file1.txt",
                    url_private="https://example.com/1",
                    size=100,
                ),
            ],
        )

        progress_calls: list[tuple[int, int]] = []

        def progress(current: int, total: int) -> None:
            progress_calls.append((current, total))

        with patch.object(
            downloader, "_download_file", new_callable=AsyncMock
        ) as mock_download:
            mock_download.return_value = "file1.txt"
            await downloader.download_all([msg], progress_callback=progress)

        assert len(progress_calls) == 1
        assert progress_calls[0] == (1, 1)


class AsyncIterator:
    """Helper to create async iterator from list."""

    def __init__(self, items: list) -> None:
        self.items = items
        self.index = 0

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self.index >= len(self.items):
            raise StopAsyncIteration
        item = self.items[self.index]
        self.index += 1
        return item
