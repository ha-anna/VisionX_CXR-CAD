"""Values passed from the viewer to the Streamlit session."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ImageSelection:
    name: str
    data: bytes
    is_sample: bool = False


@dataclass(frozen=True)
class FindingSelection:
    name: str


@dataclass(frozen=True)
class OperatingPointSelection:
    """One of the operating points the API sent: which cutoffs flag findings."""

    point: str


@dataclass(frozen=True)
class ReportRequest:
    """What the user chose in the report dialog. Viewer zoom and colors are not included."""

    locale: str
    findings: tuple[str, ...] = ()
    patient: dict = field(default_factory=dict)
    assessment: str = ""
    utc_offset_minutes: int = 0


@dataclass(frozen=True)
class UploadProblem:
    reason: str
    name: str = ""
    size: int | None = None
