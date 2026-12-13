"""
Builds a tailored one-page CV for a job with scripts/generate_cv.py.

Honest by construction: it only re-orders and selects what data/cv_master.json
already says (subtitle built from skills the profile lists, skill lines re-ordered,
the most relevant projects chosen). It never adds a skill, a number or a claim.
"""

import copy
import json
import re
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import generate_cv as gc  # noqa: E402

from .models import slugify  # noqa: E402
from .matching import candidate_skills  # noqa: E402
from .text import find_skills  # noqa: E402

IT_SUPPORT_WORDS = re.compile(
    r"\b(it support|helpdesk|help desk|service desk|desktop support|technicien|technician|sysadmin|system administrator|"
    r"administrateur syst|network engineer|réseau|support informatique|maintenance informatique)\b", re.I)

ROLE_NAMES = {
    "frontend": {"en": "Front-End Developer", "fr": "Développeur Front-End"},
    "backend": {"en": "Back-End Developer", "fr": "Développeur Back-End"},
    "mobile": {"en": "Mobile & Full-Stack Developer", "fr": "Développeur Mobile & Full-Stack"},
    "fullstack": {"en": "Full-Stack Developer", "fr": "Développeur Full-Stack"},
}


def choose_track(job) -> str:
    dev_skills = [s for s in find_skills(f"{job.title} {job.description}") if s not in ("Networking", "Windows Support")]
    if IT_SUPPORT_WORDS.search(job.title) or (IT_SUPPORT_WORDS.search(job.description) and len(dev_skills) < 3):
        return "it_support"
    return "fullstack"


def role_for(job) -> str:
    title = job.title.lower()
    if re.search(r"front[- ]?end|frontend|ui developer|react developer", title):
        return "frontend"
    if re.search(r"back[- ]?end|backend|api developer|node(\.js)? developer", title):
        return "backend"
    if re.search(r"mobile|flutter|react native|ios|android", title):
        return "mobile"
    return "fullstack"


def _reorder_items(items: str, wanted: list) -> tuple:
    """Moves the skills a job asks for to the front of one comma-separated skill line."""
    trailing = "." if items.rstrip().endswith(".") else ""
    parts = [p.strip() for p in items.rstrip().rstrip(".").split(",") if p.strip()]
    hits = [p for p in parts if set(find_skills(p)) & set(wanted)]
    rest = [p for p in parts if p not in hits]
    return ", ".join(hits + rest) + trailing, len(hits)


def tailor_profile(master: dict, job, track: str, lang: str) -> dict:
    data = copy.deepcopy(master)
    source = data["profiles"][track]
    content = copy.deepcopy(gc.get_language_section(source, lang, f"profile '{track}'"))
    jd_skills = find_skills(f"{job.title}\n{' '.join(job.tags)}\n{job.description}")
    mine = candidate_skills()
    # job.matched_skills is ordered by importance (title first, then most mentioned)
    matched = [s for s in job.matched_skills if s in mine] or [s for s in jd_skills if s in mine]

    if track == "fullstack" and matched:
        role = ROLE_NAMES[role_for(job)][lang]
        content["subtitle"] = f"{role} | {' · '.join(matched[:5])}"

    lines = []
    for index, line in enumerate(content.get("skills", [])):
        items, hits = _reorder_items(line.get("items", ""), matched)
        lines.append((-hits, index, {**line, "items": items}))
    content["skills"] = [line for _, _, line in sorted(lines, key=lambda t: (t[0], t[1]))]

    default_projects = source.get("project_ids", [p["id"] for p in data.get("projects", [])])
    scored = []
    for order, project in enumerate(data.get("projects", [])):
        info = project.get("en") or project.get("fr") or {}
        overlap = set(find_skills(f"{project.get('tech', '')} {info.get('description', '')}")) & set(jd_skills)
        bonus = 0.5 if project["id"] in default_projects else 0
        scored.append((len(overlap) + bonus, -order, project["id"]))
    picked = [pid for score, _, pid in sorted(scored, reverse=True) if score >= 1][: len(default_projects)]
    picked += [pid for pid in default_projects if pid not in picked][: len(default_projects) - len(picked)]

    data["profiles"] = {
        "tailored": {
            lang: content,
            "experience_ids": list(source.get("experience_ids", [e["id"] for e in data.get("experiences", [])])),
            "project_ids": picked,
        }
    }
    return data


def build_cv(job, outdir: Path, app_dir: Path, compile_pdf: bool = True, tex_engine: str = None) -> str:
    """Writes the tailored profile, the .tex and (when a LaTeX engine exists) the one-page PDF.
    Returns '' on success or a short problem description."""
    master = json.loads((gc.PROJECT_ROOT / "data" / "cv_master.json").read_text(encoding="utf-8"))
    lang = job.language if job.language in ("en", "fr") else "en"
    track = choose_track(job)
    data = tailor_profile(master, job, track, lang)
    job.track = track

    app_dir.mkdir(parents=True, exist_ok=True)
    (app_dir / "tailored_cv.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    name = slugify(master.get("personal_info", {}).get("name", "CV"), 30)
    stem = f"{name}_CV_{slugify(job.company, 20)}_{slugify(job.title, 40)}_{lang.upper()}"
    cv_dir = outdir / "cv" / stem
    cv_dir.mkdir(parents=True, exist_ok=True)
    tex_path = cv_dir / f"{stem}.tex"
    tex_path.write_text(gc.build_latex_document(data, track_name="tailored", lang=lang), encoding="utf-8")
    job.cv_tex = _rel(tex_path)
    job.cv_pdf = ""

    if not compile_pdf:
        return "PDF not compiled (--no-compile)"
    try:
        gc.resolve_tex_engine(tex_engine)
    except SystemExit:
        return "no LaTeX engine found: .tex written, install Tectonic to get the PDF"
    if not gc.compile_pdf(tex_path, cv_dir, tex_engine):
        return "LaTeX compile failed"
    pdf_path = tex_path.with_suffix(".pdf")
    if not pdf_path.exists():
        return "compiler reported success but the PDF is missing"
    job.cv_pdf = _rel(pdf_path)
    if not gc.assert_single_page_cv(pdf_path):
        return "CV is longer than one page: trim tailored_cv.json and rebuild"
    return ""


def _rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(gc.PROJECT_ROOT))
    except ValueError:
        return str(path)
