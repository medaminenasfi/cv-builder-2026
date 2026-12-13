"""Offline tests for the job search & apply pipeline (scripts/jobflow, scripts/job_pipeline.py).

No network: every source is parsed from tests/fixtures/jobs. No PDF compilation.
"""

import builtins
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import job_pipeline  # noqa: E402
from jobflow import geo, notes, sources  # noqa: E402
from jobflow.config import FilterConfig, load_config  # noqa: E402
from jobflow.matching import enrich, filter_reason, min_years_required, score_job  # noqa: E402
from jobflow.models import Job  # noqa: E402
from jobflow.tailor import choose_track, tailor_profile  # noqa: E402
from jobflow.text import detect_language, find_skills, parse_date  # noqa: E402
from jobflow.tracker import Tracker  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "jobs"


def load(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


def cfg(**kw):
    base = {"max_age_days": 0, "work_modes": ["remote", "hybrid", "onsite"], "locations": ["all"]}
    base.update(kw)
    return FilterConfig(**base)


def prepared(job, config):
    enrich(job, config)
    reason = filter_reason(job, config)
    score_job(job, config)
    return reason


class SourceParsingTests(unittest.TestCase):
    def test_remotive(self):
        jobs = sources.parse_remotive(load("remotive.json"))
        self.assertEqual(len(jobs), 3)
        self.assertEqual(jobs[0].company, "Brightloop")
        self.assertEqual(jobs[0].job_type, "full_time")
        self.assertNotIn("<p>", jobs[0].description)
        self.assertEqual(jobs[2].places, ["usa"])

    def test_remoteok_skips_legal_notice(self):
        jobs = sources.parse_remoteok(load("remoteok.json"))
        self.assertEqual([j.title for j in jobs], ["Frontend Developer", "Java Developer"])
        self.assertTrue(jobs[0].apply_url.endswith("/apply"))
        self.assertEqual(jobs[0].job_type, "contract")

    def test_weworkremotely_rss_splits_company_and_title(self):
        jobs = sources.parse_rss((FIX / "weworkremotely.rss").read_text(encoding="utf-8"), "weworkremotely")
        self.assertEqual(jobs[0].company, "Nordwave")
        self.assertEqual(jobs[0].title, "Full-Stack Engineer (Node.js / React)")
        self.assertEqual(jobs[0].places, [])
        self.assertEqual(jobs[1].places, ["usa"])

    def test_jobicy_unescapes_title(self):
        job = sources.parse_jobicy(load("jobicy.json"))[0]
        self.assertEqual(job.title, "Web Developer (React & Node.js)")
        self.assertEqual(job.places, ["emea"])

    def test_himalayas_keeps_application_link_unchanged(self):
        job = sources.parse_himalayas(load("himalayas.json"))[0]
        self.assertTrue(job.apply_url.endswith("?utm_source=api"))
        self.assertEqual(job.link, job.apply_url)
        self.assertEqual(sorted(job.places), ["france", "uk"])

    def test_arbeitnow_onsite(self):
        job = sources.parse_arbeitnow(load("arbeitnow.json"))[0]
        self.assertEqual(job.work_mode, "onsite")
        self.assertEqual(job.places, ["germany"])

    def test_freelancer_is_freelance(self):
        job = sources.parse_freelancer(load("freelancer.json"))[0]
        self.assertEqual(job.job_type, "freelance")
        self.assertTrue(job.url.startswith("https://www.freelancer.com/projects/"))
        self.assertIn("USD", job.salary)

    def test_adzuna_detects_hybrid(self):
        job = sources.parse_adzuna(load("adzuna.json"), "uk")[0]
        self.assertEqual(job.work_mode, "hybrid")
        self.assertEqual(job.places, ["uk"])

    def test_manual_requires_url_and_title(self):
        with self.assertRaises(ValueError):
            sources.parse_manual([{"title": "No link"}])
        job = sources.parse_manual([{"url": "https://example.org/j/1", "title": "Dev", "location": "Doha, Qatar"}])[0]
        self.assertEqual(job.places, ["qatar"])
        self.assertEqual(job.work_mode, "onsite")


class GeoTests(unittest.TestCase):
    def test_place_aliases(self):
        self.assertEqual([geo.normalise_place(p) for p in ["UK", "KSA", "Dubai", "USA", "Worldwide", "all"]],
                         ["uk", "saudi arabia", "uae", "usa", "worldwide", "all"])

    def test_us_word_is_not_usa(self):
        self.assertEqual(geo.extract_places("Let us know"), [])
        self.assertEqual(geo.extract_places("USA Only"), ["usa"])

    def test_candidate_in_tunisia(self):
        self.assertTrue(geo.candidate_can_take(["emea"], "tunisia"))
        self.assertTrue(geo.candidate_can_take(["africa"], "tunisia"))
        self.assertFalse(geo.candidate_can_take(["usa"], "tunisia"))
        self.assertFalse(geo.candidate_can_take(["europe"], "tunisia"))

    def test_selection(self):
        self.assertTrue(geo.matches_selection(["europe"], False, ["france"]))
        self.assertTrue(geo.matches_selection([], True, ["worldwide"]))
        self.assertFalse(geo.matches_selection(["usa"], False, ["worldwide", "qatar"]))
        self.assertTrue(geo.matches_selection(["qatar"], False, ["gcc"]))

    def test_description_restrictions(self):
        text = "Candidates must be based in the United States. EU only."
        self.assertEqual(geo.description_restrictions(text), ["usa", "europe"])


class FilterAndScoreTests(unittest.TestCase):
    def test_good_junior_job_passes_and_gets_cv(self):
        job = sources.parse_remotive(load("remotive.json"))[0]
        self.assertEqual(prepared(job, cfg()), "")
        self.assertEqual(job.decision, "GENERATE CV")
        self.assertGreaterEqual(job.match_score, 80)
        self.assertEqual(job.recruiter_email, "jobs@brightloop.io")

    def test_senior_title_filtered(self):
        job = sources.parse_remotive(load("remotive.json"))[1]
        self.assertEqual(prepared(job, cfg()), "senior-level title")
        self.assertEqual(job.decision, "STOP")

    def test_us_only_remote_is_not_open_to_tunisia(self):
        job = sources.parse_remotive(load("remotive.json"))[2]
        self.assertIn("not open to tunisia", prepared(job, cfg()))
        job = sources.parse_remotive(load("remotive.json"))[2]
        self.assertEqual(prepared(job, cfg(only_jobs_open_to_candidate=False)), "")
        self.assertEqual(job.decision, "STOP")

    def test_location_selection(self):
        job = sources.parse_adzuna(load("adzuna.json"), "uk")[0]
        self.assertEqual(prepared(job, cfg(locations=["uk"])), "")
        job = sources.parse_adzuna(load("adzuna.json"), "uk")[0]
        self.assertEqual(prepared(job, cfg(locations=["qatar", "worldwide"])), "outside selected locations")

    def test_worldwide_includes_regions_open_to_candidate(self):
        job = sources.parse_jobicy(load("jobicy.json"))[0]  # EMEA
        self.assertEqual(prepared(job, cfg(locations=["worldwide"])), "")

    def test_work_mode_and_type_filters(self):
        job = sources.parse_adzuna(load("adzuna.json"), "uk")[0]
        self.assertEqual(prepared(job, cfg(work_modes=["remote"])), "work mode hybrid")
        job = sources.parse_freelancer(load("freelancer.json"))[0]
        self.assertEqual(prepared(job, cfg(job_types=["full_time"])), "job type freelance")

    def test_java_core_stack_is_disqualified(self):
        job = sources.parse_remoteok(load("remoteok.json"))[1]
        prepared(job, cfg(keywords=["developer"]))
        self.assertEqual(job.decision, "STOP")
        self.assertTrue(any("Java" in d for d in job.disqualifiers))

    def test_german_posting_is_disqualified(self):
        job = sources.parse_arbeitnow(load("arbeitnow.json"))[0]
        prepared(job, cfg())
        self.assertEqual(job.language, "de")
        self.assertEqual(job.decision, "STOP")

    def test_years(self):
        self.assertEqual(min_years_required("5+ years of experience with React"), 5)
        self.assertEqual(min_years_required("Founded 10 years ago. 2-3 years experience."), 2)
        self.assertEqual(min_years_required("no figure here"), 0)

    def test_skills_and_language(self):
        self.assertEqual(find_skills("Node.js and Next.js"), ["Next.js", "Node.js"])
        self.assertIn("Express", find_skills("Node/Express APIs"))
        self.assertNotIn("Express", find_skills("Please express your interest"))
        self.assertEqual(detect_language("Nous recherchons un développeur pour notre équipe et vous"), "fr")
        self.assertEqual(parse_date("Thu, 10 Dec 2026 12:00:00 +0000"), "2026-12-10T12:00:00+00:00")

    def test_config_rejects_unknown_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "f.json"
            path.write_text('{"keyword": ["react"]}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(str(path))

    def test_example_filters_load(self):
        config = load_config(str(ROOT / "config" / "job_filters.example.json"))
        self.assertIn("saudi arabia", config.locations)
        self.assertEqual(config.candidate_country, "tunisia")


class TailorAndNoteTests(unittest.TestCase):
    def setUp(self):
        self.master = json.loads((ROOT / "data" / "cv_master.json").read_text(encoding="utf-8"))
        self.job = sources.parse_remoteok(load("remoteok.json"))[0]
        prepared(self.job, cfg())

    def test_tailoring_only_reorders_existing_skills(self):
        data = tailor_profile(self.master, self.job, "fullstack", "en")
        content = data["profiles"]["tailored"]["en"]
        self.assertTrue(content["subtitle"].startswith("Front-End Developer | "))
        original = self.master["profiles"]["fullstack"]["en"]["skills"]

        def items(lines):
            return sorted(i.strip(" .") for line in lines for i in line["items"].split(","))

        self.assertEqual(items(content["skills"]), items(original))
        self.assertEqual(len(data["profiles"]["tailored"]["project_ids"]),
                         len(self.master["profiles"]["fullstack"]["project_ids"]))

    def test_track_choice(self):
        support = Job(source="manual", source_id="1", title="IT Support Technician", company="X", url="u",
                      description="Helpdesk, Windows 11, printers")
        self.assertEqual(choose_track(support), "it_support")
        self.assertEqual(choose_track(self.job), "fullstack")

    def test_short_note_fits_linkedin(self):
        note = notes.short_note(self.job)
        self.assertLessEqual(len(note), notes.LINKEDIN_NOTE_LIMIT)
        self.assertIn("Acme Studio", note)

    def test_french_note(self):
        self.job.language = "fr"
        self.assertTrue(notes.short_note(self.job).startswith("Bonjour"))

    def test_mailto_only_with_recruiter_email(self):
        subject, body = notes.email_note(self.job)
        self.assertEqual(notes.mailto_link(self.job, subject, body), "")
        self.job.recruiter_email = "hr@example.org"
        self.assertTrue(notes.mailto_link(self.job, subject, body).startswith("mailto:hr@example.org?subject="))


class TrackerTests(unittest.TestCase):
    def test_dedupe_save_and_reload(self):
        with tempfile.TemporaryDirectory() as tmp:
            tracker = Tracker(Path(tmp))
            job = sources.parse_remotive(load("remotive.json"))[0]
            self.assertTrue(tracker.add(job))
            self.assertFalse(tracker.add(sources.parse_remotive(load("remotive.json"))[0]))
            same_role = Job(source="manual", source_id="x", title=job.title, company=job.company, url="https://other")
            self.assertFalse(tracker.add(same_role))
            job.set_status("applied")
            tracker.save()
            again = Tracker(Path(tmp))
            self.assertEqual(again.find(job.id).status, "applied")
            header = (Path(tmp) / "jobs.csv").read_text(encoding="utf-8").splitlines()[0]
            self.assertTrue(header.startswith("captured,posted,company,role"))

    def test_unknown_status_rejected(self):
        job = Job(source="manual", source_id="1", title="t", company="c", url="u")
        with self.assertRaises(ValueError):
            job.set_status("sent_automatically")


class PipelineCliTests(unittest.TestCase):
    """search -> build (no compile) -> review, with sources patched to fixtures."""

    def run_cli(self, *argv, answers=()):
        answers = list(answers)
        out = io.StringIO()
        with mock.patch.object(builtins, "input", side_effect=lambda *_: answers.pop(0)), \
                mock.patch("webbrowser.open") as opened, redirect_stdout(out):
            code = job_pipeline.main(list(argv))
        return code, out.getvalue(), opened

    def test_end_to_end_never_sends(self):
        fixtures = {
            "remotive": lambda http, c: sources.parse_remotive(load("remotive.json")),
            "freelancer": lambda http, c: sources.parse_freelancer(load("freelancer.json")),
        }
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(job_pipeline.SOURCES, fixtures, clear=True):
            common = ["--data-dir", tmp]
            filt = ["--sources", "remotive,freelancer", "--where", "worldwide", "--max-age", "0"]
            code, out, _ = self.run_cli(*common, "search", *filt)
            self.assertEqual(code, 0)
            tracker = Tracker(Path(tmp))
            self.assertEqual(sorted(j.company for j in tracker.by_status("new")), ["Brightloop", "Freelancer.com client"])

            with mock.patch("job_pipeline.build_cv", return_value="") as build:
                self.run_cli(*common, "build", *filt, "--outdir", tmp, "--no-compile")
            self.assertEqual(build.call_count, 2)
            tracker = Tracker(Path(tmp))
            self.assertEqual(len(tracker.by_status("cv_ready")), 2)
            best = tracker.by_status("cv_ready")[0]
            self.assertTrue((Path(tmp) / best.id / "recruiter_note.md").exists())
            self.assertTrue((Path(tmp) / best.id / "job.md").exists())

            # Open the first job, confirm it was applied, send note yourself; skip the second.
            code, out, opened = self.run_cli(*common, "review", answers=["o", "a", "y", "d", "y", "s", "too far"])
            self.assertEqual(code, 0)
            self.assertEqual(opened.call_args_list[0].args[0], best.link)
            tracker = Tracker(Path(tmp))
            statuses = sorted(j.status for j in tracker.jobs.values() if j.status in ("note_sent", "skipped"))
            self.assertEqual(statuses, ["note_sent", "skipped"])

    def test_declining_confirmation_keeps_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            tracker = Tracker(Path(tmp))
            job = sources.parse_remotive(load("remotive.json"))[0]
            job.set_status("cv_ready")
            tracker.add(job)
            tracker.save()
            self.run_cli("--data-dir", tmp, "review", answers=["a", "n", "q"])
            self.assertEqual(Tracker(Path(tmp)).find(job.id).status, "cv_ready")


if __name__ == "__main__":
    unittest.main()
