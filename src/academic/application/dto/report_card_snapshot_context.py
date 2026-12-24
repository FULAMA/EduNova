from dataclasses import dataclass


@dataclass(frozen=True)
class ReportCardSnapshotContext:
    school: dict[str, object]
    student: dict[str, object]
    academic: dict[str, object]
    subject_names: dict[str, str]
