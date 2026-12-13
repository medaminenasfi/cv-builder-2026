# 📄 Automated LaTeX CV & Cover Letter Builder + Job Matcher Engine

An automated, ATS-optimized **application generation system** tailored for **Mohamed Amine Nasfi**.

The system maintains a single source of truth (SSOT) across dual career tracks, evaluates job descriptions with a 4-dimensional matching algorithm, and automatically renders and compiles single-page **CVs** and **cover letters** directly into **PDF** in either **English** or **French** — with matching visual identity.

---

## 🚀 Key Features

* **Dual-Track Specialization**:
  * **Track A — Full-Stack & DevOps**: React, Next.js, Node.js, Express, NestJS, TypeScript, PostgreSQL, MongoDB, Flutter, Docker, Nginx, Linux VPS, GitHub Actions CI/CD.
  * **Track B — IT Support & Systems/Network**: Windows 10/11 diagnostics, hardware assembly/maintenance, structured Ethernet cabling, IP CCTV deployment, router configuration, user support (L1/L2).
* **Automatic Language Adaptation**:
  * Detects the job description language and generates documents in **French** or **English** (`--lang fr` / `--lang en`).
  * Translates all section titles, summaries, subtitles, and highlights seamlessly.
* **CV + Cover Letter in One Identity**:
  * The cover-letter letterhead (name, accent line, contacts) reuses the CV header style — CV and letter read as one package.
  * Letter content is structured JSON (`objet`, `salutation`, `paragraphs`, `closing`) rendered to LaTeX and compiled like the CV.
* **Automatic Local PDF Compilation**:
  * The scripts auto-detect a LaTeX engine: `--tex-engine` flag → `TEX_ENGINE` env var → `bin/` → system `PATH` (`tectonic`, then `xelatex`, then `pdflatex`).
  * No cloud upload — nothing is sent anywhere. Tectonic itself still downloads LaTeX packages on first use, so the *first* run needs network unless a TeX distribution is already installed.
  * A missing engine or a failed compile prints the compiler output and exits with a non-zero status.
  * **Hard rule: CV PDFs must be exactly 1 page** — the generator fails the build if page count ≠ 1 (override with `--allow-multipage` only while trimming).
* **Type-First Results Layout (`output/`)**:
  * `output/cv/<name>/` for CVs, `output/cover_letter/<name>/` for letters — one subfolder per job application.
* **ATS-Optimized Templates**:
  * Custom `#2563EB` blue accent headers, compact single-page CV layout (9pt) on **A4** (same paper as the cover letter).
  * Cover letters are also checked to be exactly 1 page.
  * Safe Unicode mapping (`glyphtounicode`) + XeTeX `Ligatures=NoCommon` — no `ﬁ` ligatures, so extracted text stays searchable. Parser behaviour still varies per ATS vendor; verify each export with a text-extraction check.
* **Skills Ecosystem (`.agents/skills/`)**:
  * `cv-builder`: Industry standards from **Prospects UK**, **National Careers Service**, and **Harvard FAS**.
  * `job-matcher`: 4-dimension weighted compatibility scoring (0–100%), gap matrix, honest-gap rules.
  * `cv-orchestrator`: End-to-end pipeline automation (URL → score → CV PDF).
  * `cover-letter`: JD-targeted letter generation (EN + FR lettre de motivation); automatically included for TanitJobs applications, otherwise explicit request only.

---

## 📁 Repository Structure

```text
cv-builder/
├── data/
│   ├── cv_master.json                    # Bilingual master profile (JSON SSOT) — it_support + fullstack tracks
│   ├── tailored/                         # Per-posting tailored CV profiles (e.g. lip_belgique_web_dev.json)
│   └── letters/                          # Per-posting cover-letter content (e.g. socomec_support_it.json)
├── scripts/
│   ├── generate_cv.py                    # Renders LaTeX CV → compiles PDF (output/cv/<name>/)
│   ├── generate_cover_letter.py          # Renders LaTeX cover letter → compiles PDF (output/cover_letter/<name>/)
│   ├── job_pipeline.py                   # Job search → tailored CV → reviewed apply → recruiter note → tracker
│   └── jobflow/                          # Pipeline modules: sources, filters, matching, tailoring, notes, tracker
├── config/
│   └── job_filters.example.json          # Search filters (copy to config/job_filters.json)
├── applications/                         # Git-ignored: jobs.json, jobs.csv, one folder per job
├── bin/
│   └── tectonic.exe                      # Local only (git-ignored): download the Windows build here, or install Tectonic on PATH
├── output/                               # Type-first: one subfolder per job application
│   ├── cv/
│   │   ├── Mohamed_Amine_Nasfi_CV_LIP_WebDev_FR/
│   │   │   ├── Mohamed_Amine_Nasfi_CV_LIP_WebDev_FR.pdf
│   │   │   └── Mohamed_Amine_Nasfi_CV_LIP_WebDev_FR.tex
│   │   └── ...                           # every CV build creates its own named subfolder
│   └── cover_letter/
│       └── Socomec_Support_IT_FR/
│           ├── cover_letter_fr.pdf
│           ├── cover_letter_fr.tex
│           └── lettre_motivation_fr.md   # plain-text paste-ready version
├── MASTER_PROFILE.md                     # Comprehensive human-readable master profile
├── tests/
│   ├── test_generation.py                # Stdlib unittest: LaTeX escaping, language fallback, engine detection
│   ├── test_job_pipeline.py              # Offline tests for the job pipeline (fixtures, no network)
│   └── fixtures/jobs/                    # Sample responses from each job board
├── .agents/skills/
│   ├── cv-builder/                       # Harvard / Prospects / NCS career standards & templates
│   ├── job-matcher/                      # 4-tier match matrix & scoring rubric
│   ├── cv-orchestrator/                  # Master pipeline orchestration skill
│   └── cover-letter/                     # Letter method (5 sources), QA checklist, FR conventions
└── README.md                             # Documentation & user manual
```

---

## 🛠️ How to Use

### 0. Prerequisites

| Requirement | Notes |
| :--- | :--- |
| Python 3.9+ | Standard library only — no `pip install` step. Use `python` on Windows, `python3` on Linux/macOS. |
| A LaTeX engine | **Windows**: put [`tectonic.exe`](https://github.com/tectonic-typesetting/tectonic/releases) in `bin/` (not committed — it is 50 MB) or on `PATH`. **Linux/macOS**: install [Tectonic](https://tectonic-typesetting.github.io), or use an existing TeX distribution (`xelatex` / `pdflatex`) — the scripts search `PATH` automatically. |

Override detection with `--tex-engine /path/to/tectonic` or `TEX_ENGINE=/path/to/tectonic`.
Generation without a compiler is fine: pass `--no-compile` and only the `.tex` is written.

### 1. Generating CVs (CLI)

Run from the project root:

```powershell
# 🇫🇷 French — IT Support & Maintenance CV
python scripts/generate_cv.py --track it_support --lang fr

# 🇬🇧 English — Full-Stack Developer & DevOps CV
python scripts/generate_cv.py --track fullstack --lang en

# 🎯 Tailored CV from a per-posting profile (data/tailored/*.json)
python scripts/generate_cv.py --input data/tailored/lip_belgique_web_dev.json --track tailored --lang fr --output Mohamed_Amine_Nasfi_CV_LIP_WebDev_FR

# One-command tailoring: reuse a master track and override only what changes for the job.
# No per-offer JSON file is written; overrides apply in memory.
python scripts/generate_cv.py --track it_support --lang fr \
  --output Mohamed_Amine_Nasfi_CV_<Company>_<Role>_FR \
  --subtitle "Technicien Systèmes & Réseaux N1/N2 | Parc informatique · Support utilisateurs" \
  --summary "Résumé orienté sur l'offre..." \
  --exp exp_ortho exp_freelance_web exp_pfe exp_gct \
  --projects proj_rental

# Optional: reorder/rewrite the skill block from a JSON array of {"category", "items"}
python scripts/generate_cv.py --track it_support --lang fr --skills-file data/skills/<role>.json
```

**CV flags**

| Flag | Short | Default | Description |
| :--- | :---: | :---: | :--- |
| `--input` | `-i` | `data/cv_master.json` | Source JSON file. |
| `--track` | `-t` | `it_support` | `it_support`, `fullstack`, or `tailored`. |
| `--lang` | `-l` | `fr` | `fr` or `en`. |
| `--output` | `-o` | Auto-named | Custom filename (without folder → lands in `output/cv/<name>/`). |
| `--outdir` | | `output` | Base output folder (subfolders `cv/` auto-created). |
| `--no-compile` | | off | Write the `.tex` only, skip the PDF. |
| `--tex-engine` | | auto-detect | Path to `tectonic`, `xelatex` or `pdflatex`. |
| `--allow-multipage` | | off | Debug only. By default a CV PDF that is not **exactly 1 page** fails the build. |

### 2. Generating Cover Letters (CLI)

Letter content lives in `data/letters/<name>.json`:

```json
{
  "personal_info": { "name": "...", "phone": "...", "email": "...", "location": { "fr": "...", "en": "..." } },
  "letters": {
    "fr": {
      "subtitle": "Technicien Support IT | Développeur Full-Stack",
      "company": "Socomec Group",
      "company_address": "ZI Chebedda, 1135 Ben Arous, Tunisie",
      "place": "Gabès",
      "objet": "Candidature au poste de Technicien support IT – Site de Ben Arous (offre n° 117)",
      "salutation": "Madame, Monsieur,",
      "paragraphs": [ "...", "..." ],
      "closing": "Dans l'attente de votre retour, je vous prie d'agréer, Madame, Monsieur, l'expression de mes salutations distinguées."
    }
  }
}
```

Generate the PDF (date line auto-inserted in the letter's language):

```powershell
python scripts/generate_cover_letter.py --input data/letters/socomec_support_it.json --lang fr --name Socomec_Support_IT_FR
```

**Letter flags**

| Flag | Short | Default | Description |
| :--- | :---: | :---: | :--- |
| `--input` | `-i` | *(required)* | Letter JSON file in `data/letters/`. |
| `--lang` | `-l` | `fr` | `fr` or `en` (falls back to `fr` content if the key is missing). |
| `--name` | `-n` | Input file stem | Subfolder name under `output/cover_letter/`. |
| `--outdir` | | `output` | Base output folder. |
| `--no-compile` | | off | Write the `.tex` only, skip the PDF. |
| `--tex-engine` | | auto-detect | Path to `tectonic`, `xelatex` or `pdflatex`. |

### 3. Paste-Ready Markdown

Every letter also ships as a `.md` next to its PDF (portals with plain-text boxes). Letters follow the
`cover-letter` skill: 3–4 paragraphs, ≤ 400 words, the JD's own vocabulary, top-2 requirements matched with
numbered proofs, one honest gap bridge, formule de politesse for French.

### 4. Running the tests

```bash
python3 -m unittest discover -s tests
```

Covers LaTeX escaping, the French fallback warning, section rendering, repo-relative paths and engine detection,
plus the job pipeline (`tests/test_job_pipeline.py`): every source parsed from saved samples, location and
eligibility rules, filters, scoring, CV tailoring, note length, the tracker and the search → build → review
flow. No network calls and no PDF compilation — that needs a LaTeX engine on the machine.

---

## 🔎 Job Search & Apply Pipeline

One command line runs the whole path, one job at a time:

```
search & capture  →  filter  →  match score  →  tailored 1-page CV  →  you apply  →  recruiter note  →  saved with link & status
 (public job APIs)   (where,     (same 4         (generate_cv.py)      (job page      (draft you      (applications/jobs.csv)
                     remote,      dimensions                             opens; you     edit & send)
                     freelance)   as job-matcher)                        confirm)
```

**Nothing is submitted or sent for you.** The pipeline finds jobs, builds the CV and writes the
recruiter note. For each job it opens the posting (or a pre-filled e-mail in your own mail app);
you apply and send yourself, then confirm, and the tracker records it. There is no bulk-apply mode.

### Quick start

```bash
cp config/job_filters.example.json config/job_filters.json   # then edit your filters
python3 scripts/job_pipeline.py search      # fetch, filter, score, save
python3 scripts/job_pipeline.py build       # tailored CV (+ note) for each job above the match gate
python3 scripts/job_pipeline.py review      # one job at a time: open it, apply, note the recruiter
# or all three:
python3 scripts/job_pipeline.py run
```

Standard library only, like the CV scripts. PDFs need a LaTeX engine (see Prerequisites);
without one, `build` writes the `.tex` and marks the job `cv_needs_fix`.

### Filters

Set them in `config/job_filters.json`, or override any of them on the command line:

```bash
# Remote or freelance, open worldwide, React/Node
python3 scripts/job_pipeline.py search --where worldwide --types full_time,contract,freelance --keywords react,node.js,next.js

# On-site or hybrid in the Gulf and France as well as remote
python3 scripts/job_pipeline.py search --where worldwide,france,uk,usa,qatar,"saudi arabia",uae --modes remote,hybrid,onsite

# Freelance projects only
python3 scripts/job_pipeline.py search --types freelance --sources freelancer,remotive,remoteok
```

| Setting | CLI flag | Default | Meaning |
| :--- | :--- | :--- | :--- |
| `keywords` | `--keywords` | react, next.js, node.js… | A job must mention at least one. |
| `exclude_keywords` | | | Drop jobs whose title or tags contain these. |
| `locations` | `--where` | `worldwide` | `worldwide` (remote jobs you can take from where you live: no limit, or a region that includes your country such as EMEA or Africa), `all` (no filter), a country (`france`, `uk`, `usa`, `qatar`, `saudi arabia`/`ksa`, `uae`/`dubai`, `kuwait`…) or a region (`europe`, `gcc`, `mena`, `africa`, `emea`…). Mix them freely. |
| `work_modes` | `--modes` | `remote` | `remote`, `hybrid`, `onsite`. |
| `job_types` | `--types` | all | `full_time`, `part_time`, `contract`, `freelance`, `internship`, `temporary`. |
| `max_age_days` | `--max-age` | 14 | Only recent postings (0 = no limit). |
| `max_years_experience`, `exclude_senior` | `--include-senior` | 3, true | Drop senior/lead titles and posts asking for more years. |
| `only_jobs_open_to_candidate` | `--include-restricted` | true | Drop **remote** jobs limited to places you can't work from ("US only", "EU only", a UTC window that excludes UTC+1). On-site jobs abroad are kept and flagged "relocation / work permit". |
| `candidate_country`, `candidate_utc_offset` | | tunisia, 1 | Where you live, for the eligibility check. |
| `languages` | | en, fr | Posting languages to keep (German-language postings are flagged). |
| `min_match_score` | `--min-score` | 60 | The match gate: below it, or with a hard disqualifier, no CV is built. |
| `sources` | `--sources` | all below | Which boards to query. |
| `rss_feeds` | | | Extra job RSS feeds, only from sites that allow it. |

### Where jobs come from

Only official APIs and public feeds are used, each called politely (identified user agent,
pause between calls, responses cached so repeat runs don't hit the site again).

| Source | Covers | Terms to respect |
| :--- | :--- | :--- |
| Remotive API | Remote, worldwide or region-limited | Link back to the Remotive job and name Remotive; at most ~4 calls a day (cached 6 h); jobs arrive 24 h late. |
| Remote OK API | Remote | Link back to the job on Remote OK and name it as the source. |
| We Work Remotely RSS | Remote dev, devops | Public RSS feeds. |
| Jobicy API | Remote | Keep Jobicy as the source and its job URL; no automated polling more than once an hour (cached 1 h). |
| Himalayas API | Remote, entry/mid level | Apply through `applicationLink` unchanged; credit Himalayas; optional `HIMALAYAS_API_KEY` for higher limits. |
| Arbeitnow API | Europe (mostly Germany), remote and on-site | Free public API. |
| Freelancer.com API | Freelance projects worldwide | Public project search; bidding stays your own step on freelancer.com. |
| Adzuna API | On-site/hybrid in the UK, France, USA and ~15 more countries (no Gulf) | Needs a free key: set `ADZUNA_APP_ID` and `ADZUNA_APP_KEY`. |

Jobs are kept in your private tracker only; don't republish them (Remotive and Himalayas forbid passing their jobs to other boards).

**Not fetched automatically**: LinkedIn (its User Agreement forbids bots and automated
access, including automated messages and connection requests), Indeed, Upwork and Gulf boards
such as Bayt, GulfTalent and Naukrigulf, which offer no public job API. Add jobs you find there
yourself and they go through the same filters, score, CV and note:

```bash
python3 scripts/job_pipeline.py add --url "https://…" --title "Junior React Developer" \
  --company "Acme" --location "Doha, Qatar" --mode onsite --description-file jd.txt --source bayt
python3 scripts/job_pipeline.py import my_jobs.csv     # or .json; columns: url,title,company,location,description,…
```

For LinkedIn, Easy Apply and the recruiter note stay manual: `review` gives you the CV and a
note under LinkedIn's 300-character connection-note limit to paste.

### Match score and tailored CV

`search` scores each job on the job-matcher rubric's four dimensions (hard skills 40, experience 25,
DevOps & methods 20, language & logistics 15). Skills come only from `data/cv_master.json`'s
skill lines, project stacks and experience bullets, so "currently learning" items don't count.
Hard disqualifiers (senior role, Java/.NET/… as the core stack, remote limited to another country,
a German-language posting) stop the job whatever the score. The score is a keyword estimate:
read `applications/<job-id>/job.md` before applying, or run the `job-matcher` skill on the posting.

`build` then makes a one-page CV with `generate_cv.py` in the posting's language (EN/FR):
the subtitle names the role and the matching skills you have, each skill line puts the job's
skills first, and the most relevant projects are picked. It only re-orders and selects what the
master profile says; it never adds a skill or a number. The tailored profile is saved as
`applications/<job-id>/tailored_cv.json`, so you can edit it and rebuild:

```bash
python3 scripts/generate_cv.py --input applications/<job-id>/tailored_cv.json --track tailored --lang en --output <name>
```

### Review: apply and note the recruiter

`review` shows each job with its score, matches, gaps, eligibility, CV path and link:

* `o` opens the job page in your browser · `a` you applied (asks you to confirm) · `s` skip with a reason · `l` later · `q` quit
* after `a`: the recruiter note (short version for LinkedIn, e-mail version). `e` edits it, `m` opens
  it as a draft in your mail app when the posting gives an address (attach the CV and send it
  yourself), `d` records that you sent it.
* `review --notes` comes back to applied jobs that still need a note.

### The saved list

Every job is saved in `applications/jobs.json` and `applications/jobs.csv` with date captured,
posting date, company, role, location, work mode, type, eligibility, source, **link**, score, status,
applied date, note date and CV path. `applications/<job-id>/` holds `job.md`, `tailored_cv.json`
and `recruiter_note.md`. The folder is git-ignored so a public repository never publishes your job hunt.

```bash
python3 scripts/job_pipeline.py list --status cv_ready,applied
python3 scripts/job_pipeline.py show <job-id>
python3 scripts/job_pipeline.py status <job-id> interview --note "Call on Monday"
python3 scripts/job_pipeline.py export --out applications/for_sheet.csv --status applied,note_sent,interview
```

To add them to a Google Sheet (such as an Applications sheet): File › Import › Upload the CSV › Append to current sheet.

Statuses: `new` → `cv_ready` (or `cv_needs_fix`, `below_match`) → `applied` → `note_sent` → `interview` / `offer` / `rejected`; also `skipped` and `closed`.

---

## 🤖 How the AI Agent Workflow Works

Whenever you provide a **job posting URL**:

```
┌────────────────────────────────────────────────────────┐
│ 1. Fetch & Analyze the Job Description                 │
│    • Handles site blocks (Hellowork direct, WTTJ /     │
│      LinkedIn / Indeed via browser or mirrors)         │
│    • Extracts must-haves, keywords, stack, language    │
├────────────────────────────────────────────────────────┤
│ 2. Job-Matcher Compatibility Score (0 - 100%)          │
│    • Weighted across 4 dimensions:                     │
│      - Hard Skills & Stack (40%)                       │
│      - Experience Level (25%)                          │
│      - DevOps, Systems & Methodologies (20%)           │
│      - Language & Logistics (15%)                      │
│    • Flags 🟢 Direct Matches, 🟡 Bridges, 🔴 Gaps      │
│    • Tier 3 (<60%) or hard disqualifier → honest       │
│      advice, NO CV built                               │
├────────────────────────────────────────────────────────┤
│ 3. Automated CV Adaptation & PDF Generation            │
│    • Customizes subtitle and summary hook              │
│    • Selects the top 2-3 portfolio projects            │
│    • Re-orders skills to maximize ATS match            │
│    • data/tailored/<job>.json → generate_cv.py         │
│    • → output/cv/<name>/<name>.pdf (+ score report)    │
└────────────────────────────────────────────────────────┘
```

For every job URL or pasted job description, the **Job Fit & Gap Assessment is
shown first**. The response starts with a visible verdict:

```text
🎯 MATCH: 78% — 🟡 COMPETITIVE
🚦 DECISION: ✅ GENERATE CV
```

The assessment includes the source, detected role/language/location, weighted
score, 🟢 direct matches, 🟡 transferable matches, 🔴 hard gaps, and 🟠
logistical risks. Scores below 60%, hard disqualifiers, inaccessible URLs, or
incomplete descriptions stop the pipeline. In those cases, no CV, letter,
tailored JSON, or application output is created. For an inaccessible URL, paste
the full job description to continue.

Only a `✅ GENERATE CV` decision permits profile tailoring and PDF generation.
The final response repeats the score and decision, selected track and
experiences, hard gaps, PDF path, language, and verified one-page result.

This match gate is the **N1 workflow rule**: no fallback profile, generic CV,
or transferable-skills CV may bypass it.

**Cover letters are normally a separate, explicit step.** The exception is a
TanitJobs application: when the user asks to apply to a TanitJobs offer, the
workflow automatically creates a short, targeted letter after the match
assessment and CV build. For other sources, ask for "cover letter" /
"lettre de motivation" and the `cover-letter` skill runs:

```
JD + tailored profile → match table (top 2-3) → company research (1 value + 1 topical)
→ data/letters/<job>.json → generate_cover_letter.py → output/cover_letter/<name>/
```

TanitJobs letters use the same flow but are intentionally concise (about
150–250 words / three short paragraphs). They are returned directly as
paste-ready text only; no cover-letter PDF or LaTeX file is generated for
this automatic TanitJobs letter.

---

## 📑 Core Standards Enforced

**CV**
1. **Title**: The candidate's **Full Name** is always the title; never written as "CV" or "Resume".
2. **Third-Person Narrative**: Strictly zero first-person pronouns (`I`, `me`, `je`, `moi`).
3. **Harvard Action Verbs**: Every bullet begins with a dynamic power verb (*Spearheaded, Diagnosed, Engineered*).
4. **Quantified Impact (STAR)**: Bullets contain measurable metrics (e.g. `\textbf{70\%}`).
5. **Privacy & Fair Hiring**: Excludes date of birth, photo, gender, marital status, and nationality.

**Cover letter**
6. **Honesty**: real numbers only, gaps bridged truthfully, never invented skills or metrics.
7. **One page**: ≤ ~400 words, recipient named when findable (FR default `Madame, Monsieur,`).
8. **JD vocabulary**: reuse the posting's exact terms (human readers + ATS keyword match).

**Verification (every PDF, both types)**
9. Single page · ligature-free (`U+FB01` absent) · JD-keyword extraction against the text layer ·
   no first-person pronouns in CVs.
