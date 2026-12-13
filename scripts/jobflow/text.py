"""Small text helpers: HTML to text, dates, language detection, skill aliases."""

import html
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser


class _TextExtractor(HTMLParser):
    BLOCK = {"p", "br", "li", "div", "h1", "h2", "h3", "h4", "tr", "ul", "ol"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def html_to_text(raw: str) -> str:
    if not raw:
        return ""
    if "<" not in raw:
        return html.unescape(raw).strip()
    parser = _TextExtractor()
    parser.feed(raw)
    text = "".join(parser.parts)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def parse_date(value) -> str:
    """Returns an ISO-8601 UTC string, or '' when the value cannot be read."""
    if value in (None, "", 0):
        return ""
    try:
        if isinstance(value, (int, float)) or (isinstance(value, str) and value.isdigit()):
            ts = float(value)
            if ts > 1e12:  # milliseconds
                ts /= 1000
            return datetime.fromtimestamp(ts, tz=timezone.utc).replace(microsecond=0).isoformat()
        text = str(value).strip()
        try:
            dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            dt = parsedate_to_datetime(text)  # RFC 822, used by RSS
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()
    except (ValueError, TypeError, OverflowError):
        return ""


def age_days(iso: str, now: datetime = None) -> float:
    if not iso:
        return 0.0
    now = now or datetime.now(timezone.utc)
    try:
        return (now - datetime.fromisoformat(iso)).total_seconds() / 86400
    except ValueError:
        return 0.0


_FR = {"le", "la", "les", "des", "et", "vous", "nous", "pour", "avec", "une", "est", "dans", "sur", "poste", "votre", "notre", "au", "du"}
_EN = {"the", "and", "you", "we", "for", "with", "our", "is", "in", "on", "role", "your", "to", "of", "will", "are"}
_DE = {"und", "wir", "die", "der", "mit", "für", "sie", "das", "eine", "ist", "bei", "auf", "unsere", "ihre", "zu"}


def detect_language(text: str) -> str:
    words = re.findall(r"[a-zàâçéèêëîïôûùüÿœæäöß]+", (text or "").lower())[:600]
    if not words:
        return "en"
    counts = {
        "fr": sum(w in _FR for w in words),
        "en": sum(w in _EN for w in words),
        "de": sum(w in _DE for w in words),
    }
    return max(counts, key=counts.get) if max(counts.values()) else "en"


# Canonical skill -> aliases as they appear in job posts. Order matters only for display.
SKILL_ALIASES = {
    "JavaScript": ["javascript", "es6", "ecmascript"],
    "TypeScript": ["typescript"],
    "React": ["react", "react.js", "reactjs"],
    "Next.js": ["next.js", "nextjs", "next js"],
    "Node.js": ["node.js", "nodejs", "node"],
    "Express": ["express.js", "expressjs", "node/express", "express framework"],
    "NestJS": ["nestjs", "nest.js"],
    "Python": ["python"],
    "PHP": ["php"],
    "Laravel": ["laravel"],
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3", "tailwind", "tailwindcss", "sass"],
    "PostgreSQL": ["postgresql", "postgres"],
    "MongoDB": ["mongodb", "mongo"],
    "SQL": ["sql", "mysql", "mariadb", "sqlite"],
    "REST APIs": ["rest api", "rest apis", "restful", "apis", "api"],
    "GraphQL": ["graphql"],
    "Flutter": ["flutter", "dart"],
    "React Native": ["react native"],
    "Docker": ["docker", "containers"],
    "CI/CD": ["ci/cd", "github actions", "continuous integration", "cicd"],
    "Linux": ["linux", "ubuntu", "debian"],
    "Nginx": ["nginx"],
    "Git": ["git", "github", "gitlab"],
    "Stripe": ["stripe"],
    "Testing": ["testing", "jest", "unit tests", "cypress", "playwright"],
    "Agile": ["agile", "scrum", "kanban"],
    "AWS": ["aws", "amazon web services"],
    "GCP": ["gcp", "google cloud"],
    "Azure": ["azure"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Vue": ["vue", "vue.js", "vuejs"],
    "Angular": ["angular"],
    "Java": ["java", "spring", "spring boot"],
    "C#/.NET": ["c#", ".net", "dotnet", "asp.net"],
    "C++": ["c++"],
    "Go": ["golang"],
    "Ruby": ["ruby", "rails"],
    "Swift": ["swift", "ios native"],
    "Kotlin": ["kotlin"],
    "Salesforce": ["salesforce", "apex"],
    "SAP": ["sap", "abap"],
    "Windows Support": ["windows 10", "windows 11", "helpdesk", "help desk", "service desk", "it support", "desktop support"],
    "Networking": ["networking", "tcp/ip", "lan", "router", "switches", "cabling", "vlan"],
    "Active Directory": ["active directory", "ldap"],
}

DEVOPS_SKILLS = {"Docker", "CI/CD", "Linux", "Nginx", "Git", "Testing", "Agile", "AWS", "GCP", "Azure", "Kubernetes"}
# Stacks the job-matcher rubric treats as hard gaps when they are the core of the role.
HARD_GAP_SKILLS = {"Java", "C#/.NET", "C++", "Swift", "Salesforce", "SAP", "Ruby", "Go", "Kotlin"}

_ALIAS_PATTERNS = {
    skill: re.compile(
        "|".join(r"(?<![A-Za-z0-9])" + re.escape(a) + r"(?![A-Za-z0-9+#])" for a in sorted(aliases, key=len, reverse=True)),
        re.IGNORECASE,
    )
    for skill, aliases in SKILL_ALIASES.items()
}


def find_skills(text: str) -> list:
    """Canonical skills mentioned in text, in SKILL_ALIASES order."""
    text = text or ""
    found = [s for s, pat in _ALIAS_PATTERNS.items() if pat.search(text)]
    # "React Native" also matches "React": keep React only when it appears on its own too.
    if "React Native" in found and "React" in found:
        if not re.search(r"(?<![A-Za-z])react(?!\s*native)(?![A-Za-z])", text, re.IGNORECASE):
            found.remove("React")
    if "Java" in found and re.search(r"(?<![A-Za-z])java(?!script)(?![A-Za-z])", text, re.IGNORECASE) is None:
        found.remove("Java")
    return found


def find_emails(text: str) -> list:
    return sorted(set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text or "")))
