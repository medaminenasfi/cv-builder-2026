#!/usr/bin/env python3
"""
Job search -> tailored CV -> reviewed application -> recruiter note -> saved tracker.

    python scripts/job_pipeline.py search            # find and score jobs with your filters
    python scripts/job_pipeline.py build             # tailored one-page CV for each good match
    python scripts/job_pipeline.py review            # one job at a time: open it, apply, note the recruiter
    python scripts/job_pipeline.py run               # all three in a row
    python scripts/job_pipeline.py list | show | status | add | import | export

Nothing is submitted or sent for you. `review` opens the job page or a pre-filled
e-mail draft; you apply and send yourself, then confirm so the tracker is updated.
"""

import argparse
import os
import shlex
import subprocess
import sys
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from jobflow import notes  # noqa: E402
from jobflow.config import load_config  # noqa: E402
from jobflow.matching import enrich, filter_reason, score_job  # noqa: E402
from jobflow.models import JOB_TYPES, STATUSES, WORK_MODES  # noqa: E402
from jobflow.sources import ATTRIBUTION, SOURCES, load_manual_file, parse_manual  # noqa: E402
from jobflow.tailor import build_cv  # noqa: E402
from jobflow.tracker import Tracker  # noqa: E402
from jobflow.http import HttpClient  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FILTERS = PROJECT_ROOT / "config" / "job_filters.json"
EXAMPLE_FILTERS = PROJECT_ROOT / "config" / "job_filters.example.json"


def _csv(value):
    return [v.strip() for v in value.split(",") if v.strip()] if value else None


def config_from_args(args):
    path = args.filters or (DEFAULT_FILTERS if DEFAULT_FILTERS.exists() else EXAMPLE_FILTERS)
    overrides = {
        "keywords": _csv(getattr(args, "keywords", None)),
        "locations": _csv(getattr(args, "where", None)),
        "work_modes": _csv(getattr(args, "modes", None)),
        "job_types": _csv(getattr(args, "types", None)),
        "sources": _csv(getattr(args, "sources", None)),
        "max_age_days": getattr(args, "max_age", None),
        "min_match_score": getattr(args, "min_score", None),
    }
    if getattr(args, "include_restricted", False):
        overrides["only_jobs_open_to_candidate"] = False
    if getattr(args, "include_senior", False):
        overrides["exclude_senior"] = False
    return load_config(path, overrides)


def tracker_from_args(args) -> Tracker:
    return Tracker(Path(args.data_dir) if Path(args.data_dir).is_absolute() else PROJECT_ROOT / args.data_dir)


# ------------------------------------------------------------------ search

def process(jobs, cfg, tracker, stats):
    """Enrich, filter, score and save. Returns the jobs that were newly saved."""
    added = []
    for job in jobs:
        enrich(job, cfg)
        reason = filter_reason(job, cfg)
        if reason:
            stats[reason.split(":")[0]] = stats.get(reason.split(":")[0], 0) + 1
            continue
        score_job(job, cfg)
        if job.decision != "GENERATE CV":
            job.set_status("below_match", "; ".join(job.disqualifiers) or f"score {job.match_score}")
        else:
            job.set_status("new", f"score {job.match_score}")
        if tracker.add(job):
            added.append(job)
        else:
            stats["already saved"] = stats.get("already saved", 0) + 1
    return added


def cmd_search(args):
    cfg = config_from_args(args)
    tracker = tracker_from_args(args)
    http = HttpClient(tracker.folder / ".cache", offline=args.offline)
    print(f"Filters: keywords={cfg.keywords} where={cfg.locations} modes={cfg.work_modes} "
          f"types={cfg.job_types} max_age={cfg.max_age_days}d candidate={cfg.candidate_country}")
    stats, fetched, added = {}, 0, []
    for name in cfg.sources:
        fetch = SOURCES.get(name)
        if not fetch:
            print(f"  {name}: unknown source (known: {', '.join(SOURCES)})", file=sys.stderr)
            continue
        try:
            jobs = fetch(http, cfg)
        except Exception as exc:  # one broken board must not stop the others
            print(f"  {name}: failed ({exc.__class__.__name__}: {exc})", file=sys.stderr)
            continue
        fetched += len(jobs)
        new = process(jobs, cfg, tracker, stats)
        added += new
        print(f"  {name}: {len(jobs)} fetched, {len(new)} new saved")
    tracker.save()
    good = [j for j in added if j.decision == "GENERATE CV"]
    print(f"\n{fetched} jobs fetched, {len(added)} new saved, {len(good)} above the match gate ({cfg.min_match_score}%).")
    if stats:
        print("Left out: " + ", ".join(f"{k} {v}" for k, v in sorted(stats.items(), key=lambda kv: -kv[1])))
    print_table(good[:25])
    print(f"\nSaved to {tracker.csv_path}")
    print("Sources: " + ", ".join(ATTRIBUTION[s] for s in cfg.sources if s in ATTRIBUTION))
    return 0


# ------------------------------------------------------------------ manual add / import

def _save_manual(jobs, args):
    cfg = config_from_args(args)
    tracker = tracker_from_args(args)
    for job in jobs:
        enrich(job, cfg)
        reason = filter_reason(job, cfg) if not args.no_filters else ""
        score_job(job, cfg)
        if reason:
            job.set_status("below_match", f"filter: {reason}")
        elif job.decision != "GENERATE CV":
            job.set_status("below_match", "; ".join(job.disqualifiers) or f"score {job.match_score}")
        else:
            job.set_status("new", f"score {job.match_score}")
        if tracker.add(job):
            print(f"Saved {job.id}: {job.title} at {job.company} -> {job.match_score}% {job.decision}"
                  + (f" (filter: {reason})" if reason else ""))
        else:
            print(f"Already saved: {job.title} at {job.company}")
    tracker.save()
    return 0


def cmd_add(args):
    description = args.description or ""
    if args.description_file:
        description = Path(args.description_file).read_text(encoding="utf-8")
    record = {"url": args.url, "title": args.title, "company": args.company or "", "location": args.location or "",
              "description": description, "work_mode": args.mode, "job_type": args.type or "",
              "recruiter_name": args.recruiter_name or "", "recruiter_email": args.recruiter_email or "",
              "source": args.source}
    return _save_manual(parse_manual([record]), args)


def cmd_import(args):
    return _save_manual(load_manual_file(args.file), args)


# ------------------------------------------------------------------ build

def write_job_file(job, app_dir: Path):
    lines = [
        f"# {job.title} at {job.company}",
        "",
        f"- Link: {job.link}",
        f"- Source: {ATTRIBUTION.get(job.source, job.source)}",
        f"- Location: {job.location or 'not stated'} ({job.work_mode}, {job.job_type})",
        f"- Eligibility: {job.eligibility} ({job.eligibility_reason})",
        f"- Posted: {job.posted_at[:10] or 'unknown'}   Salary: {job.salary or 'not stated'}",
        "",
        f"## Match: {job.match_score}% {job.tier}, decision {job.decision}",
        "",
        f"- Direct matches: {', '.join(job.matched_skills) or 'none found'}",
        f"- Gaps: {', '.join(job.gaps) or 'none found'}",
        f"- Hard disqualifiers: {', '.join(job.disqualifiers) or 'none'}",
        "",
        "The score is a keyword estimate. Read the posting before applying.",
        "",
        "## Description",
        "",
        job.description,
        "",
    ]
    app_dir.mkdir(parents=True, exist_ok=True)
    (app_dir / "job.md").write_text("\n".join(lines), encoding="utf-8")


def cmd_build(args):
    cfg = config_from_args(args)
    tracker = tracker_from_args(args)
    todo = [j for j in tracker.by_status("new") if j.decision == "GENERATE CV"]
    if args.id:
        todo = [j for j in (tracker.find(i) for i in args.id) if j]
    limit = args.limit or cfg.max_cvs_per_run
    if len(todo) > limit:
        print(f"{len(todo)} jobs wait for a CV; building the best {limit} (raise with --limit).")
        todo = todo[:limit]
    outdir = PROJECT_ROOT / args.outdir
    for job in todo:
        app_dir = tracker.app_dir(job)
        write_job_file(job, app_dir)
        problem = build_cv(job, outdir, app_dir, compile_pdf=not args.no_compile, tex_engine=args.tex_engine)
        note_file = notes.write_note_file(job, app_dir)
        job.note_path = str(note_file.relative_to(PROJECT_ROOT) if note_file.is_relative_to(PROJECT_ROOT) else note_file)
        if problem:
            job.set_status("cv_needs_fix", problem)
        else:
            job.set_status("cv_ready")
        print(f"{'OK ' if not problem else '!! '} {job.match_score}% {job.title} at {job.company}: "
              f"{job.cv_pdf or job.cv_tex}" + (f"  ({problem})" if problem else ""))
        tracker.save()
    if not todo:
        print("No job waits for a CV. Run `search` first, or pass --id.")
    return 0


# ------------------------------------------------------------------ review (apply + note)

def _ask(prompt, choices):
    while True:
        answer = input(prompt).strip().lower()[:1]
        if answer in choices:
            return answer


def _confirm(prompt):
    return input(f"{prompt} [y/N] ").strip().lower() in ("y", "yes", "o", "oui")


def _edit(path: Path):
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR") or ("notepad" if os.name == "nt" else "nano")
    subprocess.call(shlex.split(editor) + [str(path)])


def print_card(job):
    print("\n" + "=" * 72)
    print(f"{job.title} | {job.company}")
    print(f"{job.match_score}% {job.tier}   {job.work_mode}, {job.job_type}   {job.location or 'location not stated'}")
    print(f"Eligibility: {job.eligibility} ({job.eligibility_reason})")
    print(f"Matches: {', '.join(job.matched_skills) or '-'}")
    if job.gaps:
        print(f"Gaps: {', '.join(job.gaps)}")
    print(f"CV: {job.cv_pdf or job.cv_tex}" + ("" if job.status == "cv_ready" else f"   [{job.history[-1].get('note', '')}]"))
    print(f"Link: {job.link}   (via {ATTRIBUTION.get(job.source, job.source)})")


def note_step(job, tracker):
    path = PROJECT_ROOT / job.note_path if job.note_path else None
    if not path or not path.exists():  # keep any edits made in an earlier review
        path = notes.write_note_file(job, tracker.app_dir(job))
    subject, body = notes.email_note(job)
    print("\n--- Recruiter note (short) ---\n" + notes.short_note(job))
    print(f"\n--- E-mail ---\nSubject: {subject}\n\n{body}\n")
    print(f"(Saved in {path}. Find the recruiter on the company page or the posting.)")
    while True:
        options = "[e] edit  [m] open e-mail draft  [d] I sent it  [k] skip note: " if job.recruiter_email \
            else "[e] edit  [d] I sent it  [k] skip note: "
        choice = _ask(options, "edmk" if job.recruiter_email else "edk")
        if choice == "e":
            _edit(path)
        elif choice == "m":
            webbrowser.open(notes.mailto_link(job, subject, body))
            print("Draft opened in your mail app. Attach the CV, read it, then send it yourself.")
        elif choice == "d":
            if _confirm("Did you send the note yourself?"):
                job.set_status("note_sent")
                tracker.save()
                return
        else:
            return


def cmd_review(args):
    tracker = tracker_from_args(args)
    statuses = ("applied",) if args.notes else ("cv_ready", "cv_needs_fix")
    queue = tracker.by_status(*statuses)
    if args.id:
        queue = [j for j in (tracker.find(i) for i in args.id) if j]
    if not queue:
        print("Nothing to review. Run `build` first." if not args.notes else "No applied job is waiting for a note.")
        return 0
    print(f"{len(queue)} job(s) to review. Nothing is submitted or sent for you.")
    for job in queue:
        print_card(job)
        if args.notes:
            note_step(job, tracker)
            continue
        while True:
            choice = _ask("[o] open job page  [a] I applied  [s] skip  [l] later  [q] quit: ", "oaslq")
            if choice == "o":
                webbrowser.open(job.link)
            elif choice == "a":
                if _confirm("Did you submit the application yourself?"):
                    job.set_status("applied")
                    tracker.save()
                    note_step(job, tracker)
                    break
            elif choice == "s":
                job.set_status("skipped", input("Reason (optional): ").strip())
                tracker.save()
                break
            elif choice == "l":
                break
            else:
                tracker.save()
                return 0
    tracker.save()
    return 0


# ------------------------------------------------------------------ list / show / status / export

def print_table(jobs):
    if not jobs:
        return
    print(f"\n{'id':<22} {'score':>5}  {'status':<12} {'type':<10} {'where':<22} role")
    for j in jobs:
        where = (j.location or j.work_mode)[:22]
        print(f"{j.id:<22} {j.match_score:>4}%  {j.status:<12} {j.job_type:<10} {where:<22} {j.title[:40]} | {j.company[:24]}")


def cmd_list(args):
    tracker = tracker_from_args(args)
    jobs = tracker.by_status(*(_csv(args.status) or []))
    print_table(jobs)
    print(f"\n{len(jobs)} job(s).")
    return 0


def cmd_show(args):
    tracker = tracker_from_args(args)
    job = tracker.find(args.id)
    if not job:
        print(f"No job with id {args.id}", file=sys.stderr)
        return 1
    print_card(job)
    for entry in job.history:
        print(f"  {entry['at']}  {entry['status']}  {entry.get('note', '')}")
    return 0


def cmd_status(args):
    tracker = tracker_from_args(args)
    job = tracker.find(args.id)
    if not job:
        print(f"No job with id {args.id}", file=sys.stderr)
        return 1
    job.set_status(args.status, args.note or "")
    if args.note:
        job.user_notes = (job.user_notes + " | " if job.user_notes else "") + args.note
    tracker.save()
    print(f"{job.title} at {job.company}: {args.status}")
    return 0


def cmd_export(args):
    tracker = tracker_from_args(args)
    out = Path(args.out)
    count = tracker.export_csv(out, _csv(args.status))
    print(f"Wrote {count} job(s) to {out}. In Google Sheets: File > Import > Upload, then 'Append to current sheet'.")
    return 0


def cmd_run(args):
    cmd_search(args)
    cmd_build(args)
    return cmd_review(args)


# ------------------------------------------------------------------ CLI

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", default="applications", help="Tracker folder (git-ignored). Default: applications/")
    sub = parser.add_subparsers(dest="command", required=True)

    def filter_args(p):
        p.add_argument("--filters", help="Filters JSON (default: config/job_filters.json, else the example)")
        p.add_argument("--keywords", help="Comma list, e.g. react,node.js,next.js")
        p.add_argument("--where", help="Comma list: worldwide, all, france, uk, usa, qatar, saudi arabia, uae, europe, gcc...")
        p.add_argument("--modes", help=f"Comma list of {', '.join(WORK_MODES)}")
        p.add_argument("--types", help=f"Comma list of {', '.join(JOB_TYPES)}")
        p.add_argument("--sources", help=f"Comma list of {', '.join(SOURCES)}")
        p.add_argument("--max-age", type=int, help="Only jobs posted in the last N days")
        p.add_argument("--min-score", type=int, help="Match gate (default 60)")
        p.add_argument("--include-restricted", action="store_true", help="Keep remote jobs not open to your country")
        p.add_argument("--include-senior", action="store_true", help="Keep senior/lead titles")

    def build_args(p):
        p.add_argument("--limit", type=int, help="Max CVs to build this run")
        p.add_argument("--outdir", default="output", help="CV output base folder (default output/)")
        p.add_argument("--no-compile", action="store_true", help="Write .tex only")
        p.add_argument("--tex-engine", help="Path to tectonic/xelatex/pdflatex")

    p = sub.add_parser("search", help="Find, filter, score and save jobs")
    filter_args(p)
    p.add_argument("--offline", action="store_true", help="Use cached responses only")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("build", help="Build tailored CVs for saved matches")
    filter_args(p)
    build_args(p)
    p.add_argument("--id", nargs="*", help="Build for these job ids only")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("review", help="Apply and note recruiters, one job at a time")
    p.add_argument("--id", nargs="*", help="Review these job ids only")
    p.add_argument("--notes", action="store_true", help="Only recruiter notes for jobs already applied to")
    p.set_defaults(func=cmd_review)

    p = sub.add_parser("run", help="search, then build, then review")
    filter_args(p)
    build_args(p)
    p.add_argument("--offline", action="store_true")
    p.set_defaults(func=cmd_run, id=None, notes=False)

    p = sub.add_parser("add", help="Save a job you found yourself (LinkedIn, Bayt, a company site...)")
    filter_args(p)
    p.add_argument("--url", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--company")
    p.add_argument("--location", help="e.g. 'Doha, Qatar' or 'Remote - worldwide'")
    p.add_argument("--mode", choices=WORK_MODES)
    p.add_argument("--type", choices=JOB_TYPES)
    p.add_argument("--description", help="Pasted job description")
    p.add_argument("--description-file", help="File holding the job description")
    p.add_argument("--recruiter-name")
    p.add_argument("--recruiter-email")
    p.add_argument("--source", default="manual", help="Where you found it (linkedin, bayt, company site...)")
    p.add_argument("--no-filters", action="store_true", help="Score it even if it fails the filters")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("import", help="Save jobs from a JSON list or CSV (url,title,company,location,description...)")
    filter_args(p)
    p.add_argument("file")
    p.add_argument("--no-filters", action="store_true")
    p.set_defaults(func=cmd_import)

    p = sub.add_parser("list", help="Show saved jobs")
    p.add_argument("--status", help=f"Comma list of {', '.join(STATUSES)}")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", help="Show one job and its history")
    p.add_argument("id")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("status", help="Record what happened (interview, rejected, offer...)")
    p.add_argument("id")
    p.add_argument("status", choices=STATUSES)
    p.add_argument("--note")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("export", help="Write a CSV for a spreadsheet")
    p.add_argument("--out", default="applications/jobs_export.csv")
    p.add_argument("--status", help="Only these statuses")
    p.set_defaults(func=cmd_export)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
