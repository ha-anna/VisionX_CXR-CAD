"""Values passed from the viewer to the Streamlit session."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ImageSelection:
    name: str
    data: bytes
    is_sample: bool = False


@dataclass(frozen=True)
class FindingSelection:
    name: str


@dataclass(frozen=True)
class UploadProblem:
    reason: str
    name: str = ""
    size: int | None = None
