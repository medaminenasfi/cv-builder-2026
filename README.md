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
│   ├── cv_master.json                    # Generated JSON copy of MASTER_PROFILE.md (never edit by hand)
│   ├── tailored/                         # Per-posting CVs: only what differs from the master, laid over it
│   ├── skills/                           # Optional skill blocks for --skills-file
│   └── letters/                          # Per-posting cover-letter content (e.g. socomec_support_it.json)
├── scripts/
│   ├── generate_cv.py                    # Renders LaTeX CV → compiles PDF (output/cv/<name>/)
│   └── generate_cover_letter.py          # Renders LaTeX cover letter → compiles PDF (output/cover_letter/<name>/)
│   └── profile_md.py                     # Reads MASTER_PROFILE.md; writes the data/cv_master.json copy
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
├── MASTER_PROFILE.md                     # THE single source: rules & evidence (Part 1) + CV data read by the generator (Part 2)
├── tests/
│   └── test_generation.py                # Stdlib unittest: LaTeX escaping, language fallback, engine detection
├── .agents/skills/
│   ├── cv-builder/                       # Harvard / Prospects / NCS career standards & templates
│   ├── job-matcher/                      # 4-tier match matrix & scoring rubric
│   ├── cv-orchestrator/                  # Master pipeline orchestration skill
│   └── cover-letter/                     # Letter method (5 sources), QA checklist, FR conventions
└── README.md                             # Documentation & user manual
```

---

## 🗂️ Where your profile lives (one file)

Edit **only [`MASTER_PROFILE.md`](MASTER_PROFILE.md)**:

* **Part 1 — Rules & Evidence**: what may and may not be claimed, skills evidence, certifications, matching strategy.
* **Part 2 — CV Data** (after the `<!-- CV-DATA:START -->` line): experiences, projects, education, certifications, languages and the ready-made tracks (`it_support`, `fullstack`, `tailored`). `generate_cv.py` reads it directly, so a change there shows up in the next build.

Part 2 format, by example:

```markdown
### exp_gct
- company: Groupe Chimique Tunisien (GCT)
- note: Stack confirmed PHP + SQL.        (note / repo / more_highlights are never printed)
- en.title: Web Developer --- Intern
- en.highlights:
  - Engineered internal data automation tool (PHP, SQL)...
```

Per-job files in `data/tailored/` hold **only what differs** (usually `profiles.tailored`); everything else comes from the master. A record with the same id replaces the master's one for that CV only. Old tailored files set `show_certifications: no` so they rebuild exactly as sent.

`data/cv_master.json` is a generated copy for tools; refresh it with `python scripts/profile_md.py` (a test fails if it is stale).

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
| `--input` | `-i` | master only | Tailored JSON laid over `MASTER_PROFILE.md` (only what differs for one job). |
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

Covers LaTeX escaping, the French fallback warning, section rendering, repo-relative paths and engine detection.
No PDF compilation is exercised — that needs a LaTeX engine on the machine.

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
