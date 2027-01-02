# AI Resume Intelligence
## Student Implementation Guide and Project Report
Hosted mode (RESUME_DEMO=1) is guest-only. Login, registration and account history are available only in local academic mode. SQLite stores extracted resume text and results. Closing a tab does not erase them. Use Start over to remove the current guest analysis. A successful replacement upload also removes the previous guest analysis. Hosting storage can reset.


**Project type:** Final-year academic prototype  
**Implementation:** Python, Flask, SQLite, NLP and scikit-learn  
**Purpose:** Understand how each module works, how files connect, and how to run, modify, test and explain the system.

### Executive summary

AI Resume Intelligence is a web application that accepts a student's PDF or DOCX resume, converts its text into an editable structured profile, discovers explicit and possible transferable skills, suggests role matches, identifies missing skills and produces a personalised learning roadmap. A consolidated report can be downloaded as a PDF.

The goal is education and self-directed career exploration. Unlike an employer recruitment tool, it does not compare or reject candidates, predict job offers, or determine who should be hired. Students review the extracted profile and decide which inferred skills reflect their actual abilities.

The implementation deliberately avoids paid AI services and model downloads. It combines natural language processing (NLP) rules with scikit-learn's TF-IDF text representation and cosine similarity. It uses a small curated dataset with transparent weights. This makes the recommendation understandable and reproducible during a student demonstration.

### 1. Introduction and problem statement

Students often know the names of programming tools or subjects they have studied but may not know how those skills relate to different careers. Traditional resume reading also misses contextual abilities: creating a website may provide evidence of web development, and collaborating on a team project may provide evidence of teamwork. Such evidence does not establish proficiency automatically.

The application addresses four practical problems: manually interpreting inconsistent resumes, detecting evidence-backed skills, exploring career alternatives without opaque claims, and converting skill gaps into actionable practice. Every result must remain editable, explainable and limited to available data.

**Project objectives**

- Accept PDF and DOCX uploads, reject unsupported or unreadable files, and create a structured profile.
- Identify direct mentions of skills and separately propose transferable skills with the original supporting sentence.
- Recommend multiple career roles by combining skill coverage and textual relevance.
- Compare confirmed skills with a selected role's requirements, distinguishing missing and developing skills.
- Produce honest learning guidance and resume improvements in a downloadable report.
- Keep resume data local to the application and isolate records by account or guest session.

### 2. Functional scope and design decisions

The functional requirement document describes five core modules and eight main screens. The following concrete decisions resolve its open points for this version.

| Open point | Implemented decision |
|---|---|
| Supported formats | PDF and DOCX; maximum 8 MB, PDF maximum 30 pages; extract text, no OCR |
| Role dataset | Twelve locally curated roles with skill priorities and descriptions |
| ML/NLP approach | TF-IDF + cosine similarity, weighted confirmed-skill coverage; deterministic NLP evidence rules |
| Login | Guest flow and username/password registration; optional email |
| Report format | View in browser and download as PDF |
| Learning resources | Practice topics and exercises, not unverified course links |

The project is a runnable academic prototype, not a production recruiting system. No commercial resume dataset, hiring labels, pretrained large language model or external API is required. It is a content-based recommender rather than a supervised hiring classifier.

### 3. System architecture

The browser presents forms and pages. Flask receives requests, validates sessions and inputs, calls the appropriate analysis function and renders the result with Jinja HTML templates. SQLite stores records; JSON files hold the skill taxonomy and role knowledge. ReportLab transforms the reviewed result into a PDF.

```text
Student / job seeker
        |
        v
Browser: HTML forms + responsive CSS
        |
        v
Flask controller (web.py) --------> SQLite (db.py)
        |                          users + analyses
        |
        +--> Parsing (parsing.py) --> PDF/DOCX text + profile
        +--> Skills (skills.py) ----> evidence + skill states
        +--> Matching (matching.py) -> role ranking + gaps
        +--> Reporting (reporting.py) -> downloadable PDF
                ^
                |
         JSON role, skill, rule and roadmap data
```

**Three architectural layers**

1. Presentation layer: Jinja templates and CSS. This is what a student sees in the browser. It should contain display logic, not scoring logic.
2. Application layer: Flask routes orchestrate each request. The analysis modules contain reusable functions, so unit tests can check them without clicking through pages.
3. Data layer: SQLite is responsible for persistent user and analysis records; curated JSON files hold role descriptions, aliases, evidence rules and learning exercises.

**Why this separation matters:** if the UI design changes, the scoring formula remains unchanged. If a new role is added to the JSON dataset, the existing route and template can display it without hardcoding a new page.

### 4. User workflow and screens

| Screen | What the student does | Result |
|---|---|---|
| Home | Choose a sample PDF or DOCX directly | Guest analysis without a history list |
| Login/registration | Create or access an account; or continue as guest | Authenticated or guest session |
| Resume upload | Select a PDF or DOCX | Validated text extraction |
| Review profile | Correct the name, contact details, and labelled sections | Reviewed structured profile |
| Skill discovery | Review explicit and inferred evidence; confirm, reject, edit or mark improvement | Skill states |
| Career recommendations | Inspect ranked roles and choose a target | Selected role |
| Skill gap and roadmap | Review available, missing, and developing skills | Prioritised practice plan |
| Guidance report | Review profile, evidence, scores, gaps and suggestions; download PDF | Candidate report |

**Important:** when a student edits the profile again, skill evidence is regenerated and the selected role is cleared. This prevents the application from presenting old recommendations as if they reflect the edited resume.

### 5. Module 1 — Resume parsing and profile creation

**Input:** PDF or DOCX file and filename.  
**Files:** `parsing.py`, `web.py`, `upload.html`, `review.html`.  
**Output:** dictionary with name, email, phone, education, skills, projects, experience, internships, certifications, activities and other text.

The upload route first checks for a file. The parser checks the extension, non-empty contents, byte size and file signature/structure. PyMuPDF reads selectable text from PDF pages. For DOCX, python-docx reads paragraphs and table text. The ZIP container is checked for unusually large expanded size. PDF passwords, image-only scans, malformed documents and excessive size produce readable errors.

Next, `parse_profile(text)` removes blank lines, identifies recognised section headings (including headings with inline content), and uses regular expressions to identify email and possible telephone strings. A simple heuristic chooses a possible candidate name. Content is grouped under headings. Anything that does not fit a recognised section remains under Other for review.

**Example input**

```text
Asha Demo
asha@example.invalid
Education
BSc Computer Science
Skills: Python, SQL, Excel
Projects
Built a college website.
```

**Example output**

```text
name: Asha Demo
education: BSc Computer Science
skills: Python, SQL, Excel
projects: Built a college website.
```

The user sees these fields in editable text areas. A side panel displays original extracted text so mistakes can be corrected. Name and heading recognition are heuristic; multi-column PDF reading order can be wrong. This is why review is a functional requirement, not a cosmetic step.

### 6. Module 2 — Hidden and transferable skill discovery

**Input:** reviewed profile dictionary.  
**Files:** `skills.py`, `data/skills.json`, `data/inference.json`, `skills.html`.  
**Output:** a list of skill records with canonical name, kind, original evidence, source section, reason and status.

Natural language processing is the computer-based analysis of human language. Here, the NLP approach is rule-based, which makes its decisions easy to inspect.

1. Skill aliases are loaded from `skills.json`; for example, MYSQL and PostgreSQL can match SQL, and sklearn can match scikit-learn.
2. Patterns use case-insensitive word boundaries so the word Java does not accidentally match JavaScript.
3. Direct skill names or aliases found in relevant resume sections are marked explicit and their supporting sentence is recorded.
4. Inference rules analyse project, experience, internship and activity descriptions. A phrase like "built a college website" may support Web development. "Collaborated with a team" may support Teamwork.
5. A possible skill is displayed as inferred only if no explicit mention already exists. Its initial status is unconfirmed.
6. Students review skill labels and assign Available, Needs improvement, Rejected, or Unconfirmed. They may correct a label to a known skill. Only available or needs-improvement statuses influence confirmed coverage.

| Candidate evidence | Skill | Kind | Default status |
|---|---|---|---|
| Python, SQL, Excel | Python; SQL; Excel | Explicit | Available, subject to review |
| Built a college website | Web development | Inferred | Unconfirmed |
| Collaborated with classmates | Teamwork | Inferred | Unconfirmed |
| Prepared reports | Possible Data visualization if matching action/context | Inferred | Unconfirmed |

Inference is not factual proof. A student should reject a skill if the source sentence does not reflect their own work. The rules do not assume a website must have a database.

**Data structure example**

```text
name: Web development
kind: inferred
evidence: Built a college website.
source: projects
reason: Building a web interface may demonstrate web development.
status: unconfirmed
```

### 7. Module 3 — Intelligent career-role recommendation

**Input:** reviewed profile, accepted skill statuses and role dataset.  
**Files:** `matching.py`, `data/roles.json`, `recommendations.html`.  
**Output:** roles sorted by a 0–100 suitability indicator with matching skills, skill gaps and explanation.

**A. Knowledge dataset**

Twelve roles are included: Data Analyst, Business Analyst, Frontend Developer, Backend Developer, Full Stack Developer, Machine Learning Engineer, Data Engineer, Digital Marketing Analyst, Software QA Engineer, UI/UX Designer, Cybersecurity Analyst and Project Coordinator. Each has a short description and weighted required skills. Weight 3 indicates a core skill, 2 a useful competency, and 1 a supporting competency.

This dataset is curated for demonstration and is not a market survey. Its coverage and skill weights should be validated with domain experts before relying on it for wider use.

**B. Weighted skill coverage**

For a role with required weights w, the candidate skill value v is 1 if available, 0.5 if needs improvement, and 0 if missing, rejected or unconfirmed.

Coverage = sum(weight × value) / sum(weight)

Suppose an illustrative role requires Python (weight 3), SQL (3) and Power BI (2). The candidate confirms Python, marks SQL as needing improvement and has not confirmed Power BI.

Coverage = (3 × 1 + 3 × 0.5 + 2 × 0) / (3 + 3 + 2) = 4.5 / 8 = 0.5625.

**C. TF-IDF**

A computer needs numerical features before comparing text. Term Frequency-Inverse Document Frequency assigns a weight to each word or phrase. Terms appearing frequently in one role but less often across all roles become more distinctive.

TF-IDF uses word and two-word features. The role descriptions and required skill names form the corpus. The candidate text contains accepted skill names and non-contact sections such as education, projects, experience, internships and certifications. Name, email and phone fields are not included in the ranking document. Contact-like text in narrative fields should be removed during review.

The vectorizer is fitted to role text, then transforms the candidate profile into the same feature space. This is feature extraction and content matching, not training a supervised predictive model on labelled employment outcomes.

**D. Cosine similarity**

Cosine similarity measures the angle between two vectors (their direction) rather than merely their length.

Cosine similarity = (candidate vector dot role vector) / (candidate length × role length).

With TF-IDF nonnegative vectors, the value generally lies between 0 and 1. A score near zero indicates little overlapping vocabulary. A value near one indicates similar weighted words. It does not understand every synonym or prove suitability.

**E. Final score and ranking**

Suitability indicator = round(100 × (0.80 × coverage + 0.20 × cosine similarity)).

For the example coverage 0.5625 and illustrative similarity 0.40, the score is round(100 × (0.45 + 0.08)) = 53. A UI score of 53 means 53 on this project's guide scale, not a 53% chance of employment.

The application ranks roles by score, then coverage, then alphabetical role name for deterministic ties. It shows the top six and makes all twelve roles selectable. Text containing unconfirmed evidence may influence the text-similarity component, but it does not count as a confirmed matched skill.

### 8. Module 4 — Skill gap analysis and learning roadmap

**Input:** selected role and confirmed skill states.  
**Files:** `matching.py`, `data/roadmap.json`, `gap.html`.  
**Output:** available, missing and needs-improvement categories plus ordered practice activities.

The system compares the selected role's skill keys with the reviewed skill states. Available skills have been accepted by the user. Skills marked Needs improvement are partial strengths. Rejected, unconfirmed or absent skills appear as missing. The roadmap excludes available skills and prioritises remaining skills by the role's weight (highest first, alphabetical on ties).

| Target Data Analyst requirement | Example state |
|---|---|
| Python | Available |
| SQL | Available |
| Excel | Available |
| Statistics | Needs improvement |
| Power BI | Missing |

An example roadmap begins with core gaps such as statistics and data visualisation: practise descriptive statistics on a small dataset, then design clear charts. A secondary Power BI goal may involve importing data, modelling relationships, creating measures and building a demo dashboard. These are practical topics, not claims about course access, job readiness or fixed completion time.

### 9. Module 5 — Explainable guidance and resume improvement

**Input:** reviewed profile, role rankings and chosen role gap.  
**Files:** `matching.py`, `reporting.py`, `report.html`.  
**Output:** guidance, resume improvement suggestions and downloadable PDF.

The report combines reviewed education and experience, explicit and inferred evidence and user status, the top five recommendations, the selected role's gaps, prioritised exercises and suggestions. It explains how to present real project contributions, verified outcomes and clear section headings. It does not rewrite a resume by inventing projects or credentials. For example, instead of adding "increased sales by 25%," it suggests documenting an actual measurable outcome only when it is available and verifiable.

ReportLab creates the PDF in memory. The browser receives an attachment response with filename `career-guidance-report.pdf`. The report is generated on demand from the current stored analysis rather than saved as a separate public file.

### 10. Full project structure and why each file exists

**Root files**

| File | Purpose and naming rationale |
|---|---|
| app.py | Conventional Python entry point. Imports create_app and starts the local Flask server. |
| requirements.txt | Lists runtime packages so another student can recreate the environment. |
| requirements-dev.txt | Adds test tools; production runtime does not require pytest. |
| .gitignore | Excludes databases, session secrets, caches, virtual environments and local settings from version control. |
| README.md | GitHub's project introduction, quick start, demo and limitations. |

**Application package**

| File | Purpose and naming rationale |
|---|---|
| resume_app/__init__.py | Defines the package, enabling imports such as resume_app.parsing. |
| resume_app/web.py | Web controller: routes, forms, session handling, validation and page transitions. |
| resume_app/db.py | Database schema, connections and cleanup. Its short name reflects database duties. |
| resume_app/parsing.py | Validates uploaded documents, extracts text and structures profile sections. |
| resume_app/skills.py | Recognises explicit skill names and proposes evidence-based transferable skills. |
| resume_app/matching.py | Role scoring, skill-gap calculation and learning suggestions; kept separate from the UI. |
| resume_app/reporting.py | PDF presentation, section formatting and report generation. |
| data/roles.json | Career titles, descriptions and weighted requirements. |
| data/skills.json | Canonical skill names and aliases. |
| data/inference.json | Transparent regex patterns, mapped skill names and explanations. |
| data/roadmap.json | One practical learning activity for each supported role skill. |

**Frontend templates**

| File | Purpose |
|---|---|
| base.html | Shared HTML shell, navigation, CSS link and messages. Every page extends it. |
| steps.html | Reusable six-step progress navigation shown across analysis pages. |
| dashboard.html | Optional signed-in local archive at /account. |
| auth.html | Shared registration and sign-in form. |
| home.html and upload.html | Both include resume_form.html for direct upload. |
| static/fresh.js | Return home when browser history restores a prior page. |
| review.html | Editable structured profile and original extracted text. |
| skills.html | Skill evidence cards and status controls. |
| recommendations.html | Role cards, suitability scores, explanations and target-role selector. |
| gap.html | Available, missing and developing skill groups with roadmap. |
| report.html | Consolidated guidance screen and PDF download link. |
| error.html | Consistent friendly error screen. |
| static/style.css | Responsive layout, colors, form styles, progress bars and accessible focus states. |

**Tests, examples and documentation**

| File | Purpose |
|---|---|
| tests/test_system.py | Unit and integration tests covering parsing, inference, scoring, uploads, complete workflows and owner isolation. |
| examples/make_sample.py | Generates fictional PDF and DOCX resumes. |
| examples/sample_resume.pdf | Safe synthetic PDF for demonstrations. |
| examples/sample_resume.docx | Safe synthetic DOCX for demonstrations. |
| examples/evaluate_demo.py | Eight deliberately synthetic role-ranking cases. |
| examples/sample_career_report.pdf | Real candidate PDF output generated from the fictional demo profile. |
| docs/evaluation.txt | Recorded synthetic check results. |
| docs/test_results.txt | Output captured from the final pytest run. |
| docs/build_guide_pdf.py | Regenerates the printable report from this versioned Markdown guide. |
| docs/STUDENT_GUIDE.md | This readable technical guide. |
| docs/Implementation_Report.pdf | Printable version of this guide. |

### 11. Database and route design

SQLite is a lightweight relational database. No separate database server is needed. Two tables are created automatically when the app starts.

| Table | Main fields | Meaning |
|---|---|---|
| users | id, username, display_name, email, password_hash, created_at | Basic account profile with hashed password |
| analyses | id, owner, filename, file_type, raw_text, profile_json, skills_json, target_role, created_at, updated_at | One resume-analysis record, restricted to its owner |

```text
User 1 --------< Analysis 1
       --------< Analysis 2
Guest session -- one current analysis
```

The owner field is a string with a user ID or a unique guest identifier. Each query for an analysis includes both its ID and owner, preventing another session from opening the record simply by guessing an ID. Registering or signing in claims only the analyses belonging to the current guest browser session. Logging out clears the session. Guest data cannot be reopened from a different browser session unless previously claimed by an account.

**One guest resume at a time**

The application inserts the new analysis and removes older rows for the same guest in a single transaction after successful parsing. A failed file does not replace a valid analysis. Each upload has a new random ID and form token. The application checks ownership on every analysis request and also checks the current session ID for the analysis in hosted demo mode. The new profile starts without reviewed skills or a selected role. The job comparison is computed per submission. The report and its PDF use the selected analysis only.

Start over clears the guest session and deletes that guest's stored analysis. Registered records remain in the database. Returning home alone hides the results without deleting them. Closing a tab is not a deletion request. Pages use no-store headers and the browser history guard returns restored pages to the home screen. Previously downloaded files remain on the device. Use fictional data and save your report before leaving because hosted storage may reset.

The file is not kept as a binary attachment after parsing. Its extracted text and profile remain in the local database. Candidate skills and selected role are stored as JSON or text; suggested roles and reports are computed when requested. This keeps the prototype simple and reduces duplicate data.

| Method and route | Function |
|---|---|
| GET / | Guest-first upload website |
| POST /start-over | Reset the current analysis and return home |
| GET /account | Optional signed-in local archive outside hosted demo mode |
| GET, POST /register | Register account |
| GET, POST /login | Sign in |
| POST /logout | Clear session |
| GET, POST /upload | Validate file, extract profile and save |
| GET, POST /analysis/:id/review | Read or edit profile; generate skills |
| GET, POST /analysis/:id/skills | Review skill evidence and statuses |
| GET, POST /analysis/:id/recommendations | Rank roles or save a selected role |
| GET /analysis/:id/gap | Show gap and roadmap |
| GET /analysis/:id/report | Show consolidated guidance |
| GET /analysis/:id/report.pdf | Download candidate report |
| POST /analysis/:id/delete | Delete an owned analysis page and record |

### 12. Security and responsible AI

- Uploaded files are constrained by type, size, PDF page count and DOCX expanded size; malformed or unreadable documents return understandable errors.
- File names are sanitized. The original binary is not saved; the browser does not supply arbitrary server paths.
- Account passwords are hashed with Werkzeug, never stored as plaintext.
- SQL values are parameterized, and all analysis reads, updates and deletion are scoped to the current session owner.
- Form submissions have a CSRF token. Cookies use HTTP-only and SameSite settings. Secure cookies must be enabled if deployed over HTTPS.
- Jinja escapes user text in HTML; a restrictive content security policy reduces script injection risk. Sensitive pages are marked no-store.
- The application sends no candidate text to external AI services.
- The database is local and not encrypted by this prototype. Database and secret files are excluded from the source repository. Do not share them.
- Students must be able to review and correct extracted and inferred information. Scores are not hiring predictions, and the system is not suitable for candidate screening or automated employment decisions.
- Before public deployment add robust login rate limiting, HTTPS, a production WSGI server, administrator/user data-deletion processes, consent notice, reliable retention policy, monitoring, backups and independent security and privacy review.

### 13. Installation and demonstration

**Prerequisites:** Windows, macOS or Linux; Python 3.11 or 3.12; a terminal; a modern browser. Internet is needed to install Python packages, but the analysis runs locally afterward.

On Windows PowerShell, from the extracted project folder:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000/ in the browser. On Linux/macOS use python3 and .venv/bin/python. When done press Ctrl+C in the terminal. On first run, Flask creates the instance folder and database.

**Five-minute demonstration script**

1. Open the home page. No sign-in is needed.
2. Upload the fictional example resume. Explain PDF versus DOCX extraction and the importance of editable fields.
3. Show explicit Python, SQL and Excel evidence. Show an inferred Web development or Teamwork suggestion and explain that it must be confirmed or rejected.
4. Confirm the skills that are true for the fictional example, continue, and show the role cards.
5. Choose Data Analyst. Explain one missing or developing skill and its high-priority practice activity.
6. Explain the score as a weighted formula, not a hiring probability.
7. Download the PDF and check the reviewed profile and plan.
8. Select Start over and upload a different fictional resume. Check that old links no longer work.

### 14. Testing methodology and observed results

Automated tests run using pytest. Synthetic resumes are created directly in tests so no private data is needed. Tests exercise pure functions as well as the complete Flask request/response path: uploading a file, reviewing the profile, changing skill statuses, viewing ranked roles, choosing a target, creating a PDF, revisiting and deleting the record.

| Test area | Expected behaviour | Observed |
|---|---|---|
| PDF and DOCX parsing | Read text and populate known sections | Passed |
| Bad, unsupported, oversized, blank inputs | Reject with useful errors | Passed |
| Explicit and inferred evidence | Preserve original sentence and distinguish kinds | Passed |
| Alias boundaries | Java not confused with JavaScript | Passed |
| Weighted coverage, role ranking and gap | Correct arithmetic, ordered roles and status categories | Passed |
| Full workflow + report | Submit forms and generate valid readable PDF | Passed |
| Owner isolation and deletion | Another session cannot open PDF/record; deletion removes record | Passed |
| Account creation and login | Hash password; claim guest records; restore account analyses | Passed |
| Form CSRF | Wrong token rejected | Passed |
| Identity fields excluded | Name/email changes don't change model result | Passed |

**Recorded test suite:** 27 tests passed with Python 3.12 on Linux, including five job comparison cases. The automated tests use synthetic data and a Flask test client.

**Synthetic ML/NLP sanity checks:** eight authored example profiles were intentionally constructed around eight roles. All eight expected roles ranked first and appeared in the top three (8/8). This verifies that the implementation behaves as designed for these examples. Because the examples and dataset were curated together, this is not a statistically meaningful held-out accuracy result.

To reproduce:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m examples.evaluate_demo
```

For a future evaluation, collect consented, anonymised and independently labelled resumes with multiple appropriate roles; split before tuning; compare against a skill-only baseline; report top-k recall, precision or ranking metrics and limitations. Evaluate parser accuracy field by field and inferred skill precision by human review. Assess errors across diverse resume formats and backgrounds. Do not report the synthetic sanity-check percentage as real-world accuracy.

### 14A. Resume vs. job description

After saving your skill review, choose **Match a job description** on the skills, career roles or report page. Paste a public posting without personal information and select **Compare skills**. The comparison is optional and does not change the original six-step workflow.

Coverage is the percentage of distinct recognized job skills marked available in your saved review. A posting that mentions Python, MySQL and Docker has three recognized skills, because MySQL maps to SQL. If Python and SQL are available and Docker is missing, coverage is 2/3 (66.7%). Check the highlighted wording and your resume evidence before deciding what to practise. The app cannot distinguish required, optional and negated mentions reliably. Unknown requirements can be missed. Coverage does not predict an ATS result or a hiring decision.

**Trace a comparison through the code**

- resume_app/templates/steps.html links to the comparison from steps 3 through 6. Save any skill changes before following the link.
- resume_app/web.py handles GET and POST on /analysis/<id>/job. The owner lookup blocks other sessions. The global CSRF check protects submissions. The route redirects incomplete profiles, rejects blank or oversized descriptions and returns an uncached page. The pasted text stays in the request and response, outside SQLite and session cookies.
- resume_app/job_match.py searches the entire description with the case-insensitive alias patterns in skills.py and data/skills.json. It takes the first occurrence per canonical skill and up to 65 characters on either side. Different patterns may overlap. Results use saved profile evidence, including user corrections, without inferring additional job skills.
- resume_app/templates/job.html escapes the job text and highlights each matched alias. Available and needs-improvement entries show their saved evidence. Only available skills count in the numerator. Missing, rejected and unconfirmed items retain separate labels. Practice suggestions come from data/roadmap.json or a basic exercise. No known skills means no percentage.
- tests/test_system.py checks deduplication, unknown terms, long lines, status handling, navigation, escaping, CSRF, owner isolation, blank and oversized input and a complete comparison. Run python -m pytest -q to repeat the checks.

### 15. Extending the project

**Add a role:** edit data/roles.json with its name, description and skill weights. Ensure every new skill is present in skills.json and has a roadmap activity. Restart the app and add a synthetic test. The new role will appear in the target selector.

**Add an alias:** find a skill in skills.json, add a precise alias and write tests for false positives (e.g. Java versus JavaScript). Avoid ambiguous terms.

**Add an inference rule:** add a regex and human-readable reason to inference.json; test both positive and negative examples. A rule must provide actual context, never merely guess a skill from a job title.

**Change score weights:** update the 0.80/0.20 weighting in matching.py, update explanatory UI/README/report text, and rerun evaluation. Do not tune weights using the same cases that are later reported as performance evidence.

**Improve this prototype:** support OCR for scanned PDFs, improve layout-aware parsing, introduce a larger validated dataset, optionally use a semantic embedding model with consent and comparable evaluation, and introduce production-grade authentication and data governance.

### 16. Troubleshooting and viva preparation

| Problem | Likely cause and solution |
|---|---|
| Python not recognised | Install Python and reopen the terminal; on Windows try py --version. |
| ModuleNotFoundError | Install requirements using the same virtual-environment Python executable used to run app.py. |
| Port 5000 in use | Close the previous app or choose another local port using Flask's CLI. |
| File has no readable text | Export to a text-based PDF/DOCX; scanned PDF needs OCR first. |
| Skills missing or inaccurate | Review the extracted profile; improve aliases/rules using real evidence. |
| Role not shown in top six | Use the full target-role dropdown; if a role is outside this dataset, add a validated role record. |
| Analysis gone after browser change | Guest data is tied to the original browser session; download the PDF before leaving. |
| Need to reset local demo | Select Start over to remove the guest analysis; for complete local reset, stop server and back up then remove instance/ only if you intentionally want to erase all demo accounts and records. |

**Viva questions with concise answers**

1. What problem does this system solve? It helps students understand resume evidence, explore related careers and identify what to learn next.
2. Why use Flask? It provides simple Python routes, Jinja templates and session-based web functionality without a complex stack.
3. What is the difference between explicit and inferred skills? Explicit skills or aliases appear directly in the text. Inferred skills are context-based possibilities requiring confirmation.
4. Where does machine learning appear? Scikit-learn creates TF-IDF text vectors from the role corpus and uses cosine similarity for content-based role retrieval. There is no supervised hiring model.
5. What is TF-IDF? A numerical representation that gives distinctive words or phrases greater weight across documents.
6. What is cosine similarity? A measure of alignment between vectors, independent of their raw magnitude.
7. Why combine two scores? Weighted confirmed evidence is transparent and dominates the result; text relevance helps distinguish roles with related language.
8. Why not use accuracy from the eight demo profiles as a research result? They were authored around the curated dataset, are few in number and are not an independent held-out sample.
9. Why SQLite? It is easy to install, portable and suitable for a single-machine educational prototype.
10. How is data protected? Owner-scoped queries, hashed passwords, CSRF protection, upload validation and local-only processing. More safeguards are needed for production.
11. Is AI generating new resume claims? No; suggestions only advise organisation, genuine responsibilities, and verified measurable outcomes.
12. What if the resume is a scanned PDF? The current parser cannot OCR images and returns a helpful error.
13. How is learning personalised? The candidate selects a target role; its weighted missing or developing skills are used to order practice topics.
14. Can the system replace a career counsellor or predict hiring? No. It is an explainable, limited educational tool that helps with exploration.

### 17. Conclusion

The implementation covers the five FRD modules from upload through downloadable guidance. It uses understandable rules, a small role dataset and reproducible similarity calculations so students can explain the system rather than treat AI as a black box. The primary contribution is a complete user-controlled workflow with explicit evidence, traceable recommendations and personalised skill development. Future work should focus on independent validation, broader dataset coverage, robust document handling and secure deployment.

**References for students:** read the official documentation for Python, Flask, scikit-learn's TfidfVectorizer and cosine_similarity, SQLite, PyMuPDF, python-docx and ReportLab. The local JSON dataset and the synthetic test resumes are authored for this demonstration. No real candidate data or employer outcomes are used.
