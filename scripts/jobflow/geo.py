"""
Location handling.

Job boards write eligibility in free text ("USA Only", "Anywhere in the World",
"Europe, Africa", "Remote - UK"). This module turns that text into a list of
canonical places so filters can answer two separate questions:

1. Does the job match a place the candidate selected (France, UK, Qatar...)?
2. Is the candidate, living in CANDIDATE_COUNTRY, allowed to take it?
"""

import re

# Canonical country -> aliases (lower case).
COUNTRIES = {
    "usa": ["usa", "us", "u.s.", "u.s.a.", "united states", "america", "us-only", "us only"],
    "canada": ["canada"],
    "mexico": ["mexico"],
    "brazil": ["brazil", "brasil"],
    "argentina": ["argentina"],
    "uk": ["uk", "u.k.", "united kingdom", "great britain", "britain", "england", "scotland", "wales", "london", "manchester"],
    "ireland": ["ireland", "dublin"],
    "france": ["france", "paris", "lyon", "marseille", "toulouse", "lille", "nantes", "bordeaux"],
    "germany": ["germany", "deutschland", "berlin", "munich", "münchen", "hamburg", "frankfurt", "cologne", "köln"],
    "netherlands": ["netherlands", "amsterdam", "rotterdam"],
    "belgium": ["belgium", "belgique", "brussels", "bruxelles"],
    "switzerland": ["switzerland", "suisse", "zurich", "geneva", "genève"],
    "spain": ["spain", "españa", "madrid", "barcelona"],
    "portugal": ["portugal", "lisbon", "lisboa", "porto"],
    "italy": ["italy", "italia", "milan", "rome"],
    "poland": ["poland", "warsaw", "krakow"],
    "sweden": ["sweden", "stockholm"],
    "luxembourg": ["luxembourg"],
    "qatar": ["qatar", "doha"],
    "saudi arabia": ["saudi arabia", "saudi", "ksa", "riyadh", "jeddah", "dammam"],
    "uae": ["uae", "u.a.e.", "united arab emirates", "dubai", "abu dhabi", "sharjah"],
    "kuwait": ["kuwait"],
    "bahrain": ["bahrain", "manama"],
    "oman": ["oman", "muscat"],
    "egypt": ["egypt", "cairo"],
    "morocco": ["morocco", "maroc", "casablanca", "rabat"],
    "tunisia": ["tunisia", "tunisie", "tunis", "sfax", "sousse", "gabes", "gabès"],
    "algeria": ["algeria", "algérie", "algiers"],
    "nigeria": ["nigeria", "lagos"],
    "kenya": ["kenya", "nairobi"],
    "south africa": ["south africa", "cape town", "johannesburg"],
    "india": ["india", "bangalore", "bengaluru", "mumbai", "pune", "hyderabad", "delhi"],
    "pakistan": ["pakistan"],
    "philippines": ["philippines", "manila"],
    "singapore": ["singapore"],
    "australia": ["australia", "sydney", "melbourne"],
    "new zealand": ["new zealand"],
    "japan": ["japan", "tokyo"],
    "israel": ["israel", "tel aviv"],
    "turkey": ["turkey", "türkiye", "istanbul"],
}

# Region -> member countries. "europe" also stands for "EU"/"EEA" postings.
REGIONS = {
    "europe": ["uk", "ireland", "france", "germany", "netherlands", "belgium", "switzerland", "spain",
               "portugal", "italy", "poland", "sweden", "luxembourg"],
    "gcc": ["qatar", "saudi arabia", "uae", "kuwait", "bahrain", "oman"],
    "north africa": ["tunisia", "morocco", "algeria", "egypt"],
    "africa": ["tunisia", "morocco", "algeria", "egypt", "nigeria", "kenya", "south africa"],
    "north america": ["usa", "canada", "mexico"],
    "latam": ["mexico", "brazil", "argentina"],
    "apac": ["india", "pakistan", "philippines", "singapore", "australia", "new zealand", "japan"],
}
REGIONS["mena"] = sorted(set(REGIONS["gcc"] + REGIONS["north africa"] + ["israel", "turkey"]))
REGIONS["middle east"] = sorted(set(REGIONS["gcc"] + ["israel", "turkey", "egypt"]))
REGIONS["emea"] = sorted(set(REGIONS["europe"] + REGIONS["africa"] + REGIONS["mena"]))
REGIONS["americas"] = sorted(set(REGIONS["north america"] + REGIONS["latam"]))

REGION_ALIASES = {
    "europe": ["europe", "european union", "eu", "eea", "cet", "cest"],
    "gcc": ["gcc", "gulf", "persian gulf"],
    "north africa": ["north africa", "maghreb"],
    "africa": ["africa"],
    "north america": ["north america"],
    "latam": ["latam", "latin america", "south america"],
    "apac": ["apac", "asia", "asia pacific", "asia-pacific"],
    "mena": ["mena", "middle east and north africa", "middle east & north africa"],
    "middle east": ["middle east"],
    "emea": ["emea"],
    "americas": ["americas"],
}

WORLDWIDE_WORDS = ["worldwide", "anywhere", "global", "globally", "work from anywhere", "international",
                   "anywhere in the world", "all countries", "fully remote", "remote"]

def _alias_regex(aliases):
    return re.compile("|".join(r"(?<![a-z])" + re.escape(a) + r"(?![a-z])" for a in sorted(aliases, key=len, reverse=True)), re.I)


_COUNTRY_RX = {c: _alias_regex(a) for c, a in COUNTRIES.items()}
_REGION_RX = {r: _alias_regex(a) for r, a in REGION_ALIASES.items()}
_WORLD_RX = _alias_regex([w for w in WORLDWIDE_WORDS if w != "remote"])


def normalise_place(name: str) -> str:
    """Maps a user-typed place (\"UK\", \"Dubai\", \"KSA\", \"Europe\") to its canonical key."""
    key = (name or "").strip().lower()
    if key in ("all", "any", "*"):
        return "all"
    if key in ("worldwide", "anywhere", "global", "remote"):
        return "worldwide"
    for region, rx in _REGION_RX.items():
        if rx.fullmatch(key):
            return region
    for country, rx in _COUNTRY_RX.items():
        if rx.fullmatch(key):
            return country
    return key


def extract_places(text: str) -> list:
    """Canonical countries/regions named in a location string. [] means no restriction found."""
    text = (text or "").strip()
    if not text:
        return []
    places = []
    for region, rx in _REGION_RX.items():
        if rx.search(text):
            places.append(region)
    for country, rx in _COUNTRY_RX.items():
        if rx.search(text):
            places.append(country)
    # "us" inside "remote (US)" is fine, but drop it when it is only the English word "us".
    if "usa" in places and not (
        re.search(r"(?<![a-z])(usa|u\.s\.(a\.)?|united states|america)(?![a-z])", text, re.I) or re.search(r"\bUS\b", text)
    ):
        places.remove("usa")
    return places


def expand(place: str) -> set:
    """A place plus every country it contains."""
    return {place, *REGIONS.get(place, [])}


def regions_of(country: str) -> set:
    return {r for r, members in REGIONS.items() if country in members}


def is_worldwide_text(text: str) -> bool:
    return bool(_WORLD_RX.search(text or ""))


# Phrases in a description that limit who can be hired.
_RESTRICTION_PATTERNS = [
    r"(?:must|should|need to|required to) (?:be )?(?:currently )?(?:based|located|living|residing|reside|live) (?:in|within) (?:the )?([A-Za-z .,&/-]{2,60})",
    r"(?:only|exclusively) (?:accept(?:ing)?|considering|open to|hiring) (?:candidates|applicants|people)? ?(?:based |located |living )?(?:in|from) (?:the )?([A-Za-z .,&/-]{2,60})",
    r"(?:authori[sz]ed|eligible|legally able|right) to work in (?:the )?([A-Za-z .,&/-]{2,40})",
    r"\b([A-Z][A-Za-z.]{1,20}(?: [A-Z][A-Za-z]+)?)[ -](?:only|based candidates only)\b",
]


def description_restrictions(text: str) -> list:
    found = []
    for index, pattern in enumerate(_RESTRICTION_PATTERNS):
        for m in re.finditer(pattern, text or ""):
            fragment = m.group(1)
            if index < len(_RESTRICTION_PATTERNS) - 1:  # stop at the end of the sentence
                fragment = re.split(r"\.\s", fragment)[0]
            found.extend(p for p in extract_places(fragment) if p not in found)
    return found


def candidate_can_take(places: list, candidate_country: str) -> bool:
    """True when the candidate's country is inside one of the places (or there is no restriction)."""
    if not places:
        return True
    allowed = {candidate_country} | regions_of(candidate_country)
    return any(p in allowed for p in places)


def matches_selection(places: list, worldwide_open: bool, selection: list) -> bool:
    """Does a job's place list meet the candidate's location selection?"""
    if not selection or "all" in selection:
        return True
    if "worldwide" in selection and (worldwide_open or not places):
        return True
    wanted = set()
    for sel in selection:
        if sel != "worldwide":
            wanted |= expand(sel)
    job_places = set()
    for p in places:
        job_places |= expand(p)
    return bool(wanted & job_places)
