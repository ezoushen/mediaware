"""Optional system interface. A provider instance is scoped to the authorized caller."""

from dataclasses import dataclass
from typing import BinaryIO, Literal, Protocol


def matches_format(content_type: str, header: bytes) -> bool:
    """Check the first 12 bytes for a supported signature before submitting to a decoder."""
    return {
        "application/pdf": header.startswith(b"%PDF-"),
        "audio/wav": header.startswith(b"RIFF") and header[8:12] == b"WAVE",
        "video/mp4": header[4:8] == b"ftyp",
    }.get(content_type, False)


@dataclass(frozen=True)
class MediaPart:
    content_type: str
    data: str | bytes
    start_s: float | None = None
    end_s: float | None = None
    page: int | None = None

    def label(self) -> str:
        if self.page is not None:
            return f"[page {self.page}] "
        if self.start_s is not None:
            end = "" if self.end_s is None else f"–{self.end_s}"
            return f"[{self.start_s}{end}s] "
        return ""


@dataclass(frozen=True)
class MediaResult:
    status: Literal["pending", "ready", "failed", "expired"]
    parts: tuple[MediaPart, ...] = ()


class MediaProvider(Protocol):
    def submit(self, source: BinaryIO, *, content_type: str) -> str:
        """Stage an authorized stream and return an opaque ID before processing finishes."""
        ...

    def read(
        self,
        media_id: str,
        *,
        start_s: float | None = None,
        end_s: float | None = None,
        page: int | None = None,
    ) -> MediaResult:
        """Recheck access. Ready means the requested interval, page or file is covered."""
        ...
