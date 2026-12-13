"""Job record shared by every pipeline step."""

import hashlib
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

# Pipeline statuses, in the order a job normally moves through them.
STATUSES = (
    "new",            # captured, not scored yet
    "filtered_out",   # failed a filter (seniority, location, language...)
    "below_match",    # scored under the match gate: no CV is built
    "cv_ready",       # tailored CV built, waiting for the candidate's review
    "cv_needs_fix",   # CV written but not compiled / not one page
    "applied",        # candidate confirmed they applied
    "note_sent",      # candidate confirmed they sent the recruiter note
    "interview",
    "offer",
    "rejected",
    "skipped",        # candidate chose not to apply
    "closed",         # posting expired or withdrawn
)

WORK_MODES = ("remote", "hybrid", "onsite")
JOB_TYPES = ("full_time", "part_time", "contract", "freelance", "internship", "temporary", "other")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def slugify(text: str, max_len: int = 40) -> str:
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")
    if len(text) > max_len:  # cut at a word boundary
        cut = text[:max_len]
        text = cut.rsplit("_", 1)[0] if "_" in cut else cut
    return text.strip("_") or "job"


@dataclass
class Job:
    source: str
    source_id: str
    title: str
    company: str
    url: str
    description: str = ""
    location: str = ""                 # raw location / eligibility text from the source
    places: list = field(default_factory=list)   # normalised places the job is open to ([] = anywhere)
    work_mode: str = "remote"
    job_type: str = "other"
    tags: list = field(default_factory=list)
    posted_at: str = ""
    salary: str = ""
    apply_url: str = ""                # the board's apply link, passed through unchanged
    recruiter_name: str = ""
    recruiter_email: str = ""
    # Filled in by later steps
    id: str = ""
    captured_at: str = ""
    eligibility: str = ""              # open / restricted / unknown
    eligibility_reason: str = ""
    language: str = ""
    match_score: int = 0
    tier: str = ""
    decision: str = ""
    matched_skills: list = field(default_factory=list)
    gaps: list = field(default_factory=list)
    disqualifiers: list = field(default_factory=list)
    track: str = ""
    cv_tex: str = ""
    cv_pdf: str = ""
    note_path: str = ""
    status: str = "new"
    history: list = field(default_factory=list)
    user_notes: str = ""

    def __post_init__(self):
        if not self.id:
            self.id = make_job_id(self.source, self.source_id, self.url)
        if not self.captured_at:
            self.captured_at = now_iso()

    @property
    def link(self) -> str:
        return self.apply_url or self.url

    def set_status(self, status: str, note: str = "") -> None:
        if status not in STATUSES:
            raise ValueError(f"unknown status '{status}' (use one of: {', '.join(STATUSES)})")
        self.status = status
        entry = {"at": now_iso(), "status": status}
        if note:
            entry["note"] = note
        self.history.append(entry)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Job":
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in data.items() if k in known})


def make_job_id(source: str, source_id: str, url: str) -> str:
    raw = f"{source}:{source_id or url}".lower()
    return f"{slugify(source, 12).lower()}-{hashlib.sha1(raw.encode('utf-8')).hexdigest()[:10]}"
