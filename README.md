# AI Resume Intelligence

Hosted mode (RESUME_DEMO=1) is guest-only. Login, registration and account history are available only in local academic mode. SQLite stores extracted resume text and results. Closing a tab does not erase them. Use Start over to remove the current guest analysis. A successful replacement upload also removes the previous guest analysis. Hosting storage can reset.

A Python web application for students and job seekers to understand their resumes, discover transferable skills, explore career roles and learn what to develop next.

**Educational guidance only:** this is not an employer screening or hiring system. Suitability scores are similarity indicators, not probabilities of receiving a job.

## Resume vs. job description

After saving your skill review, choose **Match a job description** on the skills, career roles or report page. Paste a public posting without personal information and select **Compare skills**. The comparison is optional and does not change the original six-step workflow.

Coverage is the percentage of distinct recognized job skills marked available in your saved review. A posting that mentions Python, MySQL and Docker has three recognized skills, because MySQL maps to SQL. If Python and SQL are available and Docker is missing, coverage is 2/3 (66.7%). Check the highlighted wording and your resume evidence before deciding what to practise. The app cannot distinguish required, optional and negated mentions reliably. Unknown requirements can be missed. Coverage does not predict an ATS result or a hiring decision.

The server compares up to 12,000 characters without storing the posting or calling an external model. See resume_app/job_match.py and the student guide for the implementation.

## Run it in 5 minutes (Windows)

Install Python 3.11 or 3.12. Open PowerShell in this project folder.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000/ in your browser. Stop the server with Ctrl+C.

### Linux / macOS

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

## Try the demo

1. Choose a fictional resume directly on the home page. No account is required.
2. Select **Analyze my resume** to try the PDF or DOCX in `examples/`.
3. Correct the extracted information and save your review.
4. Confirm, reject or mark skills as needing improvement. Inferred skills start unconfirmed.
5. Explore suggested roles and choose a target role, such as Data Analyst.
6. View gaps, practice activities and guidance; download the candidate PDF.
7. Download the PDF before selecting **Start over**. Returning home hides the analysis. Starting over or completing another upload removes the previous guest analysis. Demo storage may reset.

The public website shows no history. The optional local account routes are `/register`, `/login` and `/account`. Registered records survive starting over in the same database. Hosted demo mode limits access to the current analysis and hides the account archive.

## Technology

- Python, Flask, HTML/Jinja, responsive CSS
- PyMuPDF and python-docx for document extraction
- Rule-based NLP with a curated skills alias/evidence dataset
- scikit-learn TF-IDF and cosine similarity for content-based role ranking
- SQLite to store owner-scoped profiles and analyses
- ReportLab to generate the candidate guidance PDF

No paid AI API, model download or external resume processing is required.

## Project map

```text
app.py                      # entry point
resume_app/
  web.py                    # routes, account and analysis workflows
  db.py                     # SQLite schema and connection
  parsing.py                # PDF/DOCX extraction and profile structuring
  skills.py                 # explicit and inferred skill evidence
  matching.py               # TF-IDF ranking, gaps and roadmap
  reporting.py              # candidate PDF report
  data/
    roles.json              # 12 curated career profiles and weights
    skills.json             # skill names and aliases
    inference.json          # evidence patterns and explanations
    roadmap.json            # practice topics by skill
  templates/                # HTML screens
  static/style.css          # interface styles
tests/test_system.py         # automated functionality/privacy checks
examples/                   # fictional resume samples and demo evaluation
docs/                       # detailed implementation report and test evidence
requirements.txt            # runtime libraries
requirements-dev.txt        # test dependencies
```

See **[Student Implementation Guide](docs/STUDENT_GUIDE.md)** for the architecture, every important file, module algorithms, data model, diagrams and workflow explanation, troubleshooting, and viva questions.

## Test

Install development requirements in the same environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m examples.evaluate_demo
```

On Linux/macOS use `.venv/bin/python` instead.

## Important limitations and privacy

The dataset is author-curated for educational demonstrations, not a labour-market or employer dataset. Rule-based section extraction can make mistakes; scanned images require OCR outside this version. TF-IDF mostly matches words and short phrases, rather than deep semantic meaning. Synthetic checks demonstrate implementation behaviour, not generalisation or hiring accuracy.

The original file is not retained, but extracted text, reviewed details and skill decisions are stored locally in `instance/resume.sqlite3`. Do not upload another person's resume without permission. The app is a local academic prototype, not a production service. Before public deployment use HTTPS, production WSGI, robust rate limiting, larger validated datasets, retention controls, privacy review and security testing. The `instance/` folder is intentionally ignored by Git.
