"""
The saved job list: applications/jobs.json (full records) and applications/jobs.csv
(one row per job, ready to import into a spreadsheet such as the Applications Google Sheet).

applications/ is git-ignored so a public repository never publishes the job hunt.
"""

import csv
import json
from pathlib import Path

from .models import Job, now_iso

CSV_COLUMNS = [
    ("captured", lambda j: j.captured_at[:10]),
    ("posted", lambda j: j.posted_at[:10]),
    ("company", lambda j: j.company),
    ("role", lambda j: j.title),
    ("location", lambda j: j.location),
    ("work_mode", lambda j: j.work_mode),
    ("job_type", lambda j: j.job_type),
    ("eligibility", lambda j: j.eligibility),
    ("source", lambda j: j.source),
    ("link", lambda j: j.link),
    ("match_score", lambda j: j.match_score),
    ("tier", lambda j: j.tier),
    ("status", lambda j: j.status),
    ("applied_on", lambda j: _status_date(j, "applied")),
    ("note_sent_on", lambda j: _status_date(j, "note_sent")),
    ("cv", lambda j: j.cv_pdf or j.cv_tex),
    ("recruiter", lambda j: " ".join(x for x in (j.recruiter_name, j.recruiter_email) if x)),
    ("notes", lambda j: j.user_notes),
    ("id", lambda j: j.id),
]


def _status_date(job, status):
    for entry in reversed(job.history):
        if entry.get("status") == status:
            return entry["at"][:10]
    return ""


def _key(job) -> str:
    return f"{job.company.strip().lower()}|{job.title.strip().lower()}"


class Tracker:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.json_path = self.folder / "jobs.json"
        self.csv_path = self.folder / "jobs.csv"
        self.jobs = {}
        if self.json_path.exists():
            for record in json.loads(self.json_path.read_text(encoding="utf-8")).get("jobs", []):
                job = Job.from_dict(record)
                self.jobs[job.id] = job

    def find(self, job_id: str):
        if job_id in self.jobs:
            return self.jobs[job_id]
        hits = [j for j in self.jobs.values() if j.id.startswith(job_id) or j.id.endswith(job_id)]
        return hits[0] if len(hits) == 1 else None

    def add(self, job) -> bool:
        """Adds a new job. Returns False for one already saved (same id, link, or company + role)."""
        if job.id in self.jobs:
            return False
        keys = {_key(j) for j in self.jobs.values()} | {j.url for j in self.jobs.values()}
        if job.url in keys or (job.company and _key(job) in keys):
            return False
        self.jobs[job.id] = job
        return True

    def by_status(self, *statuses):
        return [j for j in self.sorted() if not statuses or j.status in statuses]

    def sorted(self):
        return sorted(self.jobs.values(), key=lambda j: (-j.match_score, j.captured_at))

    def app_dir(self, job) -> Path:
        return self.folder / job.id

    def save(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        payload = {"saved_at": now_iso(), "jobs": [j.to_dict() for j in self.sorted()]}
        tmp = self.json_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.json_path)
        self.export_csv(self.csv_path)

    def export_csv(self, path: Path, statuses=None) -> int:
        rows = self.by_status(*(statuses or []))
        with Path(path).open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow([name for name, _ in CSV_COLUMNS])
            for job in rows:
                writer.writerow([fn(job) for _, fn in CSV_COLUMNS])
        return len(rows)
