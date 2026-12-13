"""
Filters and a keyword pre-screen score that mirrors the job-matcher rubric's four
dimensions (hard skills 40, experience 25, DevOps & methods 20, language & logistics 15).

The score is an estimate from keywords. It decides which jobs get a CV built; the
candidate (or the job-matcher skill) still reads each posting before applying.
"""

import json
import re
from functools import lru_cache
from pathlib import Path

from .geo import candidate_can_take, description_restrictions, is_worldwide_text, matches_selection
from .text import DEVOPS_SKILLS, HARD_GAP_SKILLS, age_days, detect_language, find_emails, find_skills

PROJECT_ROOT = Path(__file__).resolve().parents[2]

SENIOR_TITLE = re.compile(r"\b(senior|sr\.?|lead|staff|principal|head|director|architect|vp|chief|manager|expert|confirmé|confirme)\b", re.I)
JUNIOR_TITLE = re.compile(r"\b(junior|jr\.?|entry|graduate|new grad|intern|internship|trainee|associate|apprentice|débutant|stagiaire|alternance)\b", re.I)
YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:-|–|to|à)?\s*(\d{1,2})?\s*\+?\s*(?:years?|yrs?|ans?|années?)", re.I)
OTHER_LANGUAGE = re.compile(
    r"\b(fluent|native|business[- ]level|proficient|c1|c2)\b[^.\n]{0,30}\b(german|deutsch|dutch|spanish|italian|portuguese|polish|swedish|japanese|hebrew)\b"
    r"|\b(german|dutch|spanish|italian|portuguese|polish|swedish|japanese|hebrew)\b[^.\n]{0,20}\b(fluent|native|required|mandatory|c1|c2)\b",
    re.I,
)
TZ = re.compile(r"\b(?:utc|gmt)\s*([+-−]\s*\d{1,2})(?::?30)?\s*(?:to|-|–|and)\s*(?:utc|gmt)?\s*([+-−]\s*\d{1,2})", re.I)


@lru_cache(maxsize=1)
def candidate_skills() -> frozenset:
    """Skills the master profile actually lists in its skill lines, project stacks and
    experience bullets. Summary phrases like "currently learning C#" do not count."""
    master = json.loads((PROJECT_ROOT / "data" / "cv_master.json").read_text(encoding="utf-8"))
    parts = []
    for profile in master.get("profiles", {}).values():
        for lang in ("en", "fr"):
            parts += [s.get("items", "") for s in (profile.get(lang) or {}).get("skills", [])]
    parts += [p.get("tech", "") for p in master.get("projects", [])]
    for exp in master.get("experiences", []):
        for lang in ("en", "fr"):
            parts += (exp.get(lang) or {}).get("highlights", [])
    return frozenset(find_skills("\n".join(parts)))


def min_years_required(text: str) -> int:
    """Smallest 'N years' figure stated next to experience in the description (0 if none)."""
    best = 0
    for m in YEARS.finditer(text or ""):
        window = text[max(0, m.start() - 60): m.end() + 60].lower()
        if not re.search(r"experien|expérience|exp\.", window):
            continue
        n = int(m.group(1))
        if 0 < n <= 20:
            best = n if best == 0 else min(best, n)
    return best


def _timezone_excludes(text: str, offset: float) -> bool:
    for m in TZ.finditer(text or ""):
        lo, hi = (int(g.replace("−", "-").replace(" ", "")) for g in m.groups())
        lo, hi = min(lo, hi), max(lo, hi)
        if not (lo <= offset <= hi):
            return True
    return False


def assess_eligibility(job, cfg) -> None:
    """Sets job.eligibility ('open' / 'restricted' / 'unknown') and its reason."""
    places = list(job.places)
    from_text = [p for p in description_restrictions(job.description) if p not in places]
    if from_text and (not places or not candidate_can_take(from_text, cfg.candidate_country)):
        places = places + from_text
    if not places:
        if _timezone_excludes(job.location + " " + job.description, cfg.candidate_utc_offset):
            job.eligibility, job.eligibility_reason = "restricted", "time-zone window excludes the candidate"
        elif is_worldwide_text(job.location) or job.work_mode == "remote":
            job.eligibility, job.eligibility_reason = "open", job.location or "no location limit stated"
        else:
            job.eligibility, job.eligibility_reason = "unknown", "no location stated"
        return
    job.places = places
    if candidate_can_take(places, cfg.candidate_country):
        job.eligibility, job.eligibility_reason = "open", f"open to {', '.join(places)}"
    elif job.work_mode == "remote":
        job.eligibility, job.eligibility_reason = "restricted", f"remote but limited to {', '.join(places)}"
    else:
        job.eligibility, job.eligibility_reason = "restricted", f"{job.work_mode} in {', '.join(places)}: relocation / work permit needed"


def filter_reason(job, cfg) -> str:
    """Why a job fails the filters, or '' when it passes."""
    haystack = f"{job.title}\n{' '.join(job.tags)}\n{job.description}".lower()
    title = job.title.lower()
    if cfg.keywords and not any(_contains(haystack, k) for k in cfg.keywords):
        return "no keyword match"
    for k in cfg.exclude_keywords:
        if _contains(title, k) or _contains(" ".join(job.tags).lower(), k):
            return f"excluded keyword '{k}'"
    if cfg.max_age_days and job.posted_at and age_days(job.posted_at) > cfg.max_age_days:
        return f"older than {cfg.max_age_days} days"
    if job.work_mode not in cfg.work_modes:
        return f"work mode {job.work_mode}"
    if job.job_type not in cfg.job_types and job.job_type != "other":
        return f"job type {job.job_type}"
    if cfg.exclude_senior and SENIOR_TITLE.search(job.title) and not JUNIOR_TITLE.search(job.title):
        return "senior-level title"
    years = min_years_required(job.description)
    if cfg.max_years_experience and years > cfg.max_years_experience:
        return f"asks for {years}+ years"
    # "worldwide" = remote jobs the candidate can take from where they live (no limit, or a region
    # that includes their country, such as EMEA or Africa).
    if not matches_selection(job.places, job.work_mode == "remote" and job.eligibility == "open", cfg.locations):
        return "outside selected locations"
    if cfg.only_jobs_open_to_candidate and job.work_mode == "remote" and job.eligibility == "restricted":
        return f"not open to {cfg.candidate_country}: {job.eligibility_reason}"
    if job.language not in cfg.languages and job.language != "de":
        return f"posting language {job.language}"
    return ""


def _mentions(text: str, skill: str) -> int:
    from .text import _ALIAS_PATTERNS
    return len(_ALIAS_PATTERNS[skill].findall(text))


def _contains(text: str, keyword: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])", text) is not None


def score_job(job, cfg) -> None:
    """Fills match_score, tier, decision, matched_skills, gaps, disqualifiers."""
    text = f"{job.title}\n{' '.join(job.tags)}\n{job.description}"
    in_title = set(find_skills(job.title))
    jd_skills = sorted(find_skills(text), key=lambda s: (s not in in_title, -_mentions(text, s)))
    mine = candidate_skills()
    matched = [s for s in jd_skills if s in mine]
    missing = [s for s in jd_skills if s not in mine]
    disqualifiers = []

    core = [s for s in jd_skills if s not in DEVOPS_SKILLS]
    hard = 40 * (len([s for s in core if s in mine]) / len(core)) if core else 20
    title_gaps = [s for s in find_skills(job.title) if s in HARD_GAP_SKILLS]
    if title_gaps:
        disqualifiers.append(f"core stack {', '.join(title_gaps)} is not in the profile")
        hard = min(hard, 10)

    years = min_years_required(job.description)
    if JUNIOR_TITLE.search(job.title):
        experience = 25
    elif SENIOR_TITLE.search(job.title) or years >= 5:
        experience = 0
        disqualifiers.append(f"senior role ({years}+ years)" if years else "senior role")
    elif years >= 3:
        experience = 12
    else:
        experience = 20

    devops = [s for s in jd_skills if s in DEVOPS_SKILLS]
    methods = 20 * (len([s for s in devops if s in mine]) / len(devops)) if devops else 14

    language_points = 7
    if job.language == "de":
        language_points = 0
        disqualifiers.append("posting is in German, so German is likely required")
    elif OTHER_LANGUAGE.search(job.description):
        language_points = 0
        missing.append("another working language (" + OTHER_LANGUAGE.search(job.description).group(0).strip() + ")")
    if job.eligibility == "open":
        logistics = 8
    elif job.eligibility == "unknown":
        logistics = 5
    elif job.work_mode != "remote":
        logistics = 3
        missing.append("relocation / work permit")
    else:
        logistics = 0
        disqualifiers.append(job.eligibility_reason)

    score = round(hard + experience + methods + language_points + logistics)
    if disqualifiers:
        score = min(score, 59)
    job.match_score = score
    job.matched_skills = matched
    job.gaps = missing
    job.disqualifiers = disqualifiers
    job.tier = "STRONG" if score >= 80 else "COMPETITIVE" if score >= cfg.min_match_score else "REACH"
    job.decision = "GENERATE CV" if score >= cfg.min_match_score and not disqualifiers else "STOP"


def enrich(job, cfg) -> None:
    """Language, recruiter e-mail and eligibility: everything the filters need."""
    job.language = detect_language(f"{job.title}\n{job.description}")
    if not job.recruiter_email:
        emails = [e for e in find_emails(job.description) if not re.search(r"noreply|no-reply|example\.", e)]
        job.recruiter_email = emails[0] if emails else ""
    assess_eligibility(job, cfg)
