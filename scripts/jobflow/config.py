"""Search filters, read from a JSON file and overridable from the command line."""

import json
from dataclasses import dataclass, field, fields
from pathlib import Path

from .geo import normalise_place
from .models import JOB_TYPES, WORK_MODES

DEFAULT_SOURCES = ["remotive", "remoteok", "weworkremotely", "jobicy", "himalayas", "arbeitnow", "freelancer", "adzuna"]


@dataclass
class FilterConfig:
    keywords: list = field(default_factory=lambda: ["react", "next.js", "node.js", "full stack", "frontend", "javascript", "typescript"])
    exclude_keywords: list = field(default_factory=list)
    locations: list = field(default_factory=lambda: ["worldwide"])
    work_modes: list = field(default_factory=lambda: ["remote"])
    job_types: list = field(default_factory=lambda: list(JOB_TYPES))
    max_age_days: int = 14
    max_years_experience: int = 3
    exclude_senior: bool = True
    only_jobs_open_to_candidate: bool = True
    candidate_country: str = "tunisia"
    candidate_utc_offset: float = 1.0
    languages: list = field(default_factory=lambda: ["en", "fr"])
    min_match_score: int = 60
    sources: list = field(default_factory=lambda: list(DEFAULT_SOURCES))
    rss_feeds: list = field(default_factory=list)
    max_cvs_per_run: int = 15

    def __post_init__(self):
        self.locations = [normalise_place(p) for p in self.locations] or ["all"]
        self.candidate_country = normalise_place(self.candidate_country)
        self.keywords = [k.strip().lower() for k in self.keywords if k.strip()]
        self.exclude_keywords = [k.strip().lower() for k in self.exclude_keywords if k.strip()]
        bad_modes = set(self.work_modes) - set(WORK_MODES)
        bad_types = set(self.job_types) - set(JOB_TYPES)
        if bad_modes or bad_types:
            raise ValueError(f"unknown work mode(s) {sorted(bad_modes)} or job type(s) {sorted(bad_types)}; "
                             f"use {WORK_MODES} and {JOB_TYPES}")


def load_config(path: str = None, overrides: dict = None) -> FilterConfig:
    data = {}
    if path:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        data = {k: v for k, v in data.items() if not k.startswith("_")}
    known = {f.name for f in fields(FilterConfig)}
    unknown = set(data) - known
    if unknown:
        raise ValueError(f"unknown filter setting(s): {', '.join(sorted(unknown))}")
    for key, value in (overrides or {}).items():
        if value is not None:
            data[key] = value
    return FilterConfig(**data)
