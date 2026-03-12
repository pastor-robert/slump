"""Download file attachments from Slack."""

import asyncio
import re
from pathlib import Path
from typing import Callable, Optional

import aiohttp

from .models import Attachment, Message


def sanitize_filename(name: str) -> str:
    """Sanitize a filename for safe filesystem use."""
    # Remove or replace problematic characters
    name = re.sub(r'[<>:"/\\|?*]', "_", name)
    name = re.sub(r"\s+", "_", name)
    # Limit length
    if len(name) > 200:
        ext = Path(name).suffix
        name = name[: 200 - len(ext)] + ext
    return name


class AttachmentDownloader:
    """Download attachments from Slack messages."""

    def __init__(
        self,
        output_dir: Path,
        auth_headers: dict[str, str],
        max_size_mb: float = 100,
        concurrency: int = 5,
    ):
        """Initialize the downloader.

        Args:
            output_dir: Directory to save attachments.
            auth_headers: Headers for authenticated requests.
            max_size_mb: Maximum file size to download in MB.
            concurrency: Maximum concurrent downloads.
        """
        self.output_dir = output_dir
        self.auth_headers = auth_headers
        self.max_size_bytes = int(max_size_mb * 1024 * 1024)
        self.semaphore = asyncio.Semaphore(concurrency)
        self._downloaded: dict[str, str] = {}  # file_id -> local_path

    async def _download_file(
        self,
        session: aiohttp.ClientSession,
        attachment: Attachment,
    ) -> Optional[str]:
        """Download a single file.

        Returns:
            The local filename if successful, None otherwise.
        """
        if not attachment.url_private:
            return None

        # Check size limit
        if attachment.size > self.max_size_bytes:
            print(f"  Skipping {attachment.name} ({attachment.size / 1024 / 1024:.1f} MB > limit)")
            return None

        # Check if already downloaded
        if attachment.id in self._downloaded:
            return self._downloaded[attachment.id]

        # Sanitize filename and handle duplicates
        base_name = sanitize_filename(attachment.name)
        local_path = self.output_dir / base_name

        # Handle filename collisions
        if local_path.exists():
            stem = local_path.stem
            suffix = local_path.suffix
            counter = 1
            while local_path.exists():
                local_path = self.output_dir / f"{stem}_{counter}{suffix}"
                counter += 1

        async with self.semaphore:
            try:
                async with session.get(
                    attachment.url_private,
                    headers=self.auth_headers,
                ) as response:
                    if response.status != 200:
                        print(f"  Failed to download {attachment.name}: HTTP {response.status}")
                        return None

                    # Stream to file
                    self.output_dir.mkdir(parents=True, exist_ok=True)
                    with open(local_path, "wb") as f:
                        async for chunk in response.content.iter_chunked(8192):
                            f.write(chunk)

                self._downloaded[attachment.id] = local_path.name
                return local_path.name

            except aiohttp.ClientError as e:
                print(f"  Error downloading {attachment.name}: {e}")
                return None

    async def download_message_attachments(
        self,
        session: aiohttp.ClientSession,
        message: Message,
    ) -> list[Attachment]:
        """Download all attachments from a message.

        Returns:
            List of attachments with local_path populated.
        """
        updated_files: list[Attachment] = []

        for f in message.files:
            local_name = await self._download_file(session, f)
            updated = Attachment(
                id=f.id,
                name=f.name,
                url_private=f.url_private,
                mimetype=f.mimetype,
                size=f.size,
                local_path=local_name,
            )
            updated_files.append(updated)

        return updated_files

    async def download_all(
        self,
        messages: list[Message],
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> dict[str, list[Attachment]]:
        """Download attachments from all messages.

        Args:
            messages: List of messages to process.
            progress_callback: Optional callback(current, total) for progress.

        Returns:
            Mapping of message ts to list of attachments with local paths.
        """
        # Collect all files
        all_files: list[tuple[Message, Attachment]] = []
        for msg in messages:
            for f in msg.files:
                all_files.append((msg, f))

        if not all_files:
            return {}

        result: dict[str, list[Attachment]] = {}
        completed = 0

        async with aiohttp.ClientSession() as session:
            for msg, attachment in all_files:
                local_name = await self._download_file(session, attachment)

                if msg.ts not in result:
                    result[msg.ts] = []

                result[msg.ts].append(
                    Attachment(
                        id=attachment.id,
                        name=attachment.name,
                        url_private=attachment.url_private,
                        mimetype=attachment.mimetype,
                        size=attachment.size,
                        local_path=local_name,
                    )
                )

                completed += 1
                if progress_callback:
                    progress_callback(completed, len(all_files))

        return result
