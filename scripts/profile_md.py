"""Read and write the CV data stored in MASTER_PROFILE.md.

MASTER_PROFILE.md is the single place the candidate's profile is edited. It has two parts:

* Part 1 (free text): rules, evidence notes and matching strategy for people and AI agents.
* Part 2 (starts at the line ``<!-- CV-DATA:START -->``): the data the CV generator reads,
  written as plain Markdown lists so it stays easy to edit by hand.

Part 2 format
-------------
``## <section>`` names a section: contact, experiences, projects, education,
certifications, languages or profiles.  ``### <id>`` starts one record inside a section
(contact, certifications and languages have no records).  Each field is one line:

    - key: value
    - en.title: Full-Stack Developer          (dotted keys nest: {"en": {"title": ...}})
    - experience_ids: exp_a, exp_b            (keys ending in _ids are comma lists)
    - company: ""                             ("" is an empty value)
    - en.highlights:                          (a key with no value starts a list)
      - First bullet
      - Second bullet

List items under ``links``, ``skills`` and languages ``en`` / ``fr`` hold two parts
separated by `` | `` (name | url, category | items, language | level).

Run ``python scripts/profile_md.py`` to write data/cv_master.json from MASTER_PROFILE.md
(a generated copy for tools that want JSON; never edit it by hand).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MASTER_MD = ROOT / "MASTER_PROFILE.md"
MASTER_JSON = ROOT / "data" / "cv_master.json"
DATA_MARKER = "<!-- CV-DATA:START -->"

# section heading -> (key in the JSON data, kind)
SECTIONS = {
    "contact": ("personal_info", "single"),
    "experiences": ("experiences", "records"),
    "projects": ("projects", "records"),
    "education": ("education", "records"),
    "certifications": ("certifications", "single"),
    "languages": ("languages", "single"),
    "profiles": ("profiles", "map"),
}
PAIR_LISTS = {
    "links": ("name", "url"),
    "skills": ("category", "items"),
    "languages.en": ("name", "level"),
    "languages.fr": ("name", "level"),
}


class ProfileFormatError(ValueError):
    pass


def _pair_fields(section: str, key: str):
    last = key.rsplit(".", 1)[-1]
    if last in PAIR_LISTS:
        return PAIR_LISTS[last]
    return PAIR_LISTS.get(f"{section}.{key}")


def _set(record: dict, dotted: str, value):
    parts = dotted.split(".")
    node = record
    for part in parts[:-1]:
        node = node.setdefault(part, {})
        if not isinstance(node, dict):
            raise ProfileFormatError(f"field '{dotted}' mixes a value and sub-fields")
    node[parts[-1]] = value


def parse_profile_markdown(text: str) -> dict:
    """Returns the CV data dict described by Part 2 of MASTER_PROFILE.md."""
    if DATA_MARKER not in text:
        raise ProfileFormatError(f"MASTER_PROFILE.md has no '{DATA_MARKER}' line, so it holds no CV data.")
    lines = text.split(DATA_MARKER, 1)[1].splitlines()
    data: dict = {}
    section = None
    record = None
    list_target = None  # (record, dotted key, pair fields)
    for number, raw in enumerate(lines, start=1):
        line = raw.rstrip()
        stripped = line.strip()
        if not stripped or stripped.startswith("<!--") or stripped == "---":
            continue
        where = f"CV data line {number}: {stripped[:60]}"
        if line.startswith("## "):
            name = line[3:].strip().lower()
            if name not in SECTIONS:
                raise ProfileFormatError(f"{where} -> unknown section (expected one of {', '.join(SECTIONS)})")
            key, kind = SECTIONS[name]
            section = name
            list_target = None
            if kind == "single":
                record = data.setdefault(key, {})
            else:
                data.setdefault(key, [] if kind == "records" else {})
                record = None
            continue
        if line.startswith("### "):
            if section is None or SECTIONS[section][1] == "single":
                raise ProfileFormatError(f"{where} -> a '###' record must sit under experiences, projects, education or profiles")
            key, kind = SECTIONS[section]
            rid = line[4:].strip()
            list_target = None
            if kind == "records":
                record = {"id": rid}
                data[key].append(record)
            else:
                record = data[key].setdefault(rid, {})
            continue
        if record is None:
            if line.startswith("#") or not stripped.startswith("- "):
                continue  # headings / prose before the first record are notes
            raise ProfileFormatError(f"{where} -> field outside any record")
        if line.startswith("  - ") or line.startswith("    - "):
            if list_target is None:
                raise ProfileFormatError(f"{where} -> list item without a 'key:' line above it")
            target, dotted, pair = list_target
            item = stripped[2:].strip()
            if pair:
                if " | " not in item:
                    raise ProfileFormatError(f"{where} -> expected '{pair[0]} | {pair[1]}'")
                a, b = item.split(" | ", 1)
                item = {pair[0]: a.strip(), pair[1]: b.strip()}
            node = target
            for part in dotted.split(".")[:-1]:
                node = node[part]
            node[dotted.split(".")[-1]].append(item)
            continue
        if stripped.startswith("- "):
            body = stripped[2:]
            if ":" not in body:
                raise ProfileFormatError(f"{where} -> expected '- key: value'")
            dotted, value = body.split(":", 1)
            dotted, value = dotted.strip(), value.strip()
            if not value:
                _set(record, dotted, [])
                list_target = (record, dotted, _pair_fields(section, dotted))
            else:
                list_target = None
                if value == '""':
                    _set(record, dotted, "")
                elif dotted.endswith("_ids"):
                    _set(record, dotted, [v.strip() for v in value.split(",") if v.strip()])
                else:
                    _set(record, dotted, value)
            continue
        if line.startswith("#"):
            continue
        raise ProfileFormatError(f"{where} -> not understood")
    return data


def load_master(path: Path = MASTER_MD) -> dict:
    return parse_profile_markdown(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- writing


def _emit_fields(out: list, obj: dict, section: str, prefix: str = ""):
    for key, value in obj.items():
        if key == "id" and not prefix:
            continue
        dotted = f"{prefix}{key}"
        if isinstance(value, dict):
            _emit_fields(out, value, section, f"{dotted}.")
        elif isinstance(value, list):
            if dotted.endswith("_ids"):
                out.append(f"- {dotted}: {', '.join(value)}")
                continue
            out.append(f"- {dotted}:")
            pair = _pair_fields(section, dotted)
            for item in value:
                if pair:
                    out.append(f"  - {item[pair[0]]} | {item[pair[1]]}")
                else:
                    out.append(f"  - {item}")
        else:
            text = str(value)
            if "\n" in text:
                raise ProfileFormatError(f"field '{dotted}' contains a line break")
            out.append(f"- {dotted}: {text if text else chr(34) * 2}")


def render_profile_markdown(data: dict) -> str:
    """Inverse of parse_profile_markdown for the data part."""
    out = []
    for name, (key, kind) in SECTIONS.items():
        if key not in data:
            continue
        out.append(f"## {name}")
        out.append("")
        value = data[key]
        if kind == "single":
            _emit_fields(out, value, name)
            out.append("")
        elif kind == "records":
            for rec in value:
                out.append(f"### {rec['id']}")
                _emit_fields(out, rec, name)
                out.append("")
        else:
            for rid, rec in value.items():
                out.append(f"### {rid}")
                _emit_fields(out, rec, name)
                out.append("")
    return "\n".join(out)


def write_json_copy(data: dict, path: Path = MASTER_JSON) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    try:
        data = load_master()
    except ProfileFormatError as exc:
        print(f"Error in MASTER_PROFILE.md: {exc}", file=sys.stderr)
        return 1
    write_json_copy(data)
    print(f"Wrote {MASTER_JSON.relative_to(ROOT)} from MASTER_PROFILE.md "
          f"({len(data.get('experiences', []))} experiences, {len(data.get('projects', []))} projects).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
