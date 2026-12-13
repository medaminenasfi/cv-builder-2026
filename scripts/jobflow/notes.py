"""
Recruiter notes and application e-mails, written from the job and the master profile.

These are drafts for the candidate to read, edit and send themselves. Nothing here
sends anything.
"""

import json
import urllib.parse
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
LINKEDIN_NOTE_LIMIT = 300  # characters allowed in a LinkedIn connection note

PROOF = {
    "en": "I have shipped 4 client web apps end to end as a freelancer",
    "fr": "j'ai livré 4 applications web clientes de bout en bout en freelance",
}


def _profile():
    master = json.loads((PROJECT_ROOT / "data" / "cv_master.json").read_text(encoding="utf-8"))
    info = master.get("personal_info", {})
    links = {l.get("name", "").lower(): l.get("url", "") for l in info.get("links", [])}
    full = info.get("name", "")
    first = " ".join(full.split()[:-1]) or full
    return full, first, links


def _skills_phrase(job, n: int) -> str:
    skills = job.matched_skills[:n] or ["React", "Node.js"]
    if len(skills) == 1:
        return skills[0]
    joiner = " et " if job.language == "fr" else " and "
    return ", ".join(skills[:-1]) + joiner + skills[-1]


def short_note(job) -> str:
    """LinkedIn-style connection note, at most 300 characters."""
    _, first, _ = _profile()
    company = job.company or ("votre équipe" if job.language == "fr" else "your team")
    for n in (3, 2, 1):
        if job.language == "fr":
            hello = f"Bonjour {job.recruiter_name}," if job.recruiter_name else "Bonjour,"
            text = (f"{hello} je viens de postuler au poste de {job.title} chez {company}. "
                    f"Développeur full-stack ({_skills_phrase(job, n)}), {PROOF['fr']}. "
                    f"Je serais ravi d'échanger avec vous. {first}")
        else:
            hello = f"Hi {job.recruiter_name}," if job.recruiter_name else "Hi,"
            text = (f"{hello} I just applied for the {job.title} role at {company}. "
                    f"I'm a full-stack developer ({_skills_phrase(job, n)}) and {PROOF['en']}. "
                    f"I'd be glad to talk. Thanks, {first}")
        if len(text) <= LINKEDIN_NOTE_LIMIT:
            return text
    return text[: LINKEDIN_NOTE_LIMIT - 1] + "…"


def email_note(job) -> tuple:
    """(subject, body) for an e-mail to the recruiter, CV attached by the candidate."""
    full, first, links = _profile()
    portfolio = links.get("portfolio", "")
    github = links.get("github", "")
    company = job.company or ("votre entreprise" if job.language == "fr" else "your company")
    if job.language == "fr":
        subject = f"Candidature : {job.title}"
        hello = f"Bonjour {job.recruiter_name}," if job.recruiter_name else "Bonjour,"
        body = "\n\n".join([
            hello,
            f"Je vous écris au sujet du poste de {job.title} chez {company}. "
            f"Je suis développeur full-stack ({_skills_phrase(job, 4)}) et {PROOF['fr']}.",
            "Vous trouverez mon CV en pièce jointe"
            + (f", ainsi que mes réalisations sur {portfolio}" if portfolio else "") + ".",
            "Je serais heureux d'échanger avec vous sur ce poste.",
            f"Cordialement,\n{full}" + (f"\n{github}" if github else ""),
        ])
    else:
        subject = f"Application: {job.title}"
        hello = f"Hi {job.recruiter_name}," if job.recruiter_name else "Hi,"
        body = "\n\n".join([
            hello,
            f"I'm writing about the {job.title} role at {company}. "
            f"I'm a full-stack developer working with {_skills_phrase(job, 4)}, and {PROOF['en']}.",
            "My CV is attached" + (f", and you can see my work at {portfolio}" if portfolio else "") + ".",
            "I'd be glad to talk about how I can help your team.",
            f"Best regards,\n{full}" + (f"\n{github}" if github else ""),
        ])
    return subject, body


def mailto_link(job, subject: str, body: str) -> str:
    """A mailto: link that opens the candidate's own mail app with the draft filled in."""
    if not job.recruiter_email:
        return ""
    query = urllib.parse.urlencode({"subject": subject, "body": body}, quote_via=urllib.parse.quote)
    return f"mailto:{job.recruiter_email}?{query}"


def write_note_file(job, app_dir: Path) -> Path:
    subject, body = email_note(job)
    lines = [
        f"# Recruiter note: {job.title} at {job.company}",
        "",
        f"Job link: {job.link}",
        f"Recruiter: {job.recruiter_name or 'not named in the posting'}"
        + (f" <{job.recruiter_email}>" if job.recruiter_email else ""),
        "",
        "Review and edit before sending. Nothing is sent automatically.",
        "",
        f"## Short note ({len(short_note(job))}/{LINKEDIN_NOTE_LIMIT} characters, fits a LinkedIn connection request)",
        "",
        short_note(job),
        "",
        "## E-mail",
        "",
        f"Subject: {subject}",
        "",
        body,
        "",
    ]
    app_dir.mkdir(parents=True, exist_ok=True)
    path = app_dir / "recruiter_note.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
