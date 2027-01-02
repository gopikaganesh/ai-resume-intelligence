"""Synthetic tests: no actual student resumes are included."""
import io
import re

import fitz
import pytest
from docx import Document
from resume_app.web import create_app
from resume_app.parsing import extract_text, parse_profile, ResumeError, MAX_FILE_BYTES
from resume_app.skills import discover
from resume_app.matching import rank_roles, skill_gap, ROLES, weighted_coverage

SAMPLE = [
    "Asha Demo", "asha@example.invalid", "+91 9000000000", "Education", "BSc Computer Science",
    "Skills: Python, SQL, Excel", "Projects", "Created reports and analysed a sample dataset.",
    "Collaborated with a team to build a college website.", "Certifications", "Introductory analytics course",
]


def docx_bytes(lines=SAMPLE):
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def pdf_bytes(lines=SAMPLE):
    doc = fitz.open()
    page = doc.new_page()
    for i, line in enumerate(lines):
        page.insert_text((65, 65 + 18*i), line, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture()
def app(tmp_path):
    return create_app({"TESTING": True, "SECRET_KEY": "test-only-key", "DATABASE": str(tmp_path / "test.sqlite3")})


@pytest.fixture()
def client(app):
    return app.test_client()


def token(client):
    with client.session_transaction() as s:
        return s["csrf"]


def post(client, path, data=None, **kwargs):
    return client.post(path, data={**(data or {}), "csrf_token": token(client)}, **kwargs)


def upload(client, filename="sample.docx", data=None):
    client.get("/")
    return post(client, "/upload", {"resume": (io.BytesIO(data if data is not None else docx_bytes()), filename)}, content_type="multipart/form-data")


def complete_analysis(client):
    response = upload(client)
    assert response.status_code == 302
    review_url = response.headers["Location"]
    assert b"Asha Demo" in client.get(review_url).data
    profile = parse_profile("\n".join(SAMPLE))
    response = post(client, review_url, profile)
    skill_url = response.headers["Location"]
    page = client.get(skill_url)
    assert b"Possible transferable skills" in page.data
    skills = discover(profile)
    form = {f"status_{i}": "available" if s["name"] == "Web development" else s["status"] for i,s in enumerate(skills)}
    response = post(client, skill_url, form)
    role_url = response.headers["Location"]
    assert b"Data Analyst" in client.get(role_url).data
    response = post(client, role_url, {"role": "Data Analyst"})
    gap_url = response.headers["Location"]
    assert b"Power BI" in client.get(gap_url).data
    report_url = gap_url.replace("/gap", "/report")
    result = client.get(report_url)
    assert b"Your career guidance report" in result.data and b"Web development" in result.data
    return review_url, report_url


@pytest.mark.parametrize("filename,data", [("test.pdf", pdf_bytes()), ("test.docx", docx_bytes())])
def test_parse_supported_formats(filename, data):
    profile = parse_profile(extract_text(filename, data))
    assert profile["name"] == "Asha Demo"
    assert profile["email"] == "asha@example.invalid"
    assert "Python" in profile["skills"]
    assert "college website" in profile["projects"]
    assert "Computer Science" in profile["education"]


@pytest.mark.parametrize("filename,data", [("wrong.txt", b"hello"), ("bad.pdf", b"not a pdf"), ("bad.docx", b"bad"), ("empty.docx", b""), ("blank.pdf", pdf_bytes([""]))])
def test_invalid_files(filename, data):
    with pytest.raises(ResumeError):
        extract_text(filename, data)


def test_max_upload():
    with pytest.raises(ResumeError):
        extract_text("large.pdf", b"x" * (MAX_FILE_BYTES + 1))


def test_inference_has_evidence_and_unconfirmed():
    profile = parse_profile("\n".join(SAMPLE))
    skills = {s["name"]: s for s in discover(profile)}
    assert skills["Python"]["kind"] == "explicit"
    assert skills["Web development"]["kind"] == "inferred"
    assert skills["Web development"]["status"] == "unconfirmed"
    assert "college website" in skills["Web development"]["evidence"]
    assert "Teamwork" in skills
    assert "Database design" not in skills  # A website alone does not prove a database.


def test_alias_boundaries():
    skills = {s["name"] for s in discover({"skills": "JavaScript, C++, SQL, Python"})}
    assert {"JavaScript", "C++", "SQL", "Python"} <= skills
    assert "Java" not in skills


def test_weighted_coverage_and_gap():
    assert weighted_coverage({"Python": 3, "SQL": 1}, {"Python":"available", "SQL":"needs_improvement"}) == .875
    skills = [{"name":"Python", "status":"available"}, {"name":"SQL", "status":"needs_improvement"},
              {"name":"Power BI", "status":"unconfirmed"}, {"name":"Excel", "status":"rejected"}]
    gap = skill_gap("Data Analyst", skills)
    assert "Python" in [s["skill"] for s in gap["available"]]
    assert "SQL" in [s["skill"] for s in gap["improving"]]
    assert {"Power BI","Excel"} <= {s["skill"] for s in gap["missing"]}


def test_rank_and_dataset():
    profile = {"skills":"Excel SQL Python Statistics Power BI Data visualization Communication"}
    skills = discover(profile)
    ranked = rank_roles(profile, skills)
    assert len(ranked) == len(ROLES)
    assert ranked[0]["name"] == "Data Analyst"
    assert 0 <= ranked[0]["score"] <= 100
    assert ranked[0]["coverage"] == 100
    assert "Excel" in ranked[0]["matches"]


def test_full_guest_flow_and_pdf(client):
    _, report_url = complete_analysis(client)
    output = client.get(report_url + ".pdf")
    assert output.status_code == 200
    assert output.mimetype == "application/pdf"
    with fitz.open(stream=output.data, filetype="pdf") as report:
        text = " ".join(p.get_text() for p in report)
    assert "Data Analyst" in text
    assert "resume" in text.lower()
    assert "Power BI" in text
    assert b"sample.docx" not in client.get("/").data


def test_pdf_upload_ui(client):
    response = upload(client, "demo.pdf", pdf_bytes())
    assert response.status_code == 302
    assert b"Python" in client.get(response.headers["Location"]).data


def test_file_error_ui(client):
    response = upload(client, "bad.pdf", b"no")
    assert response.status_code == 200
    assert b"valid PDF" in response.data


def test_isolation_and_deletion(app, client):
    review_url, report_url = complete_analysis(client)
    intruder = app.test_client()
    assert intruder.get(review_url).status_code == 404
    assert intruder.get(report_url + ".pdf").status_code == 404
    delete_url = review_url.replace("/review", "/delete")
    assert post(client, delete_url).status_code == 302
    assert client.get(report_url).status_code == 404


def test_csrf(client):
    client.get("/")
    assert client.post("/logout", data={"csrf_token":"wrong"}).status_code == 400


def test_register_login_and_guest_claim(app, client):
    review_url, _ = complete_analysis(client)
    assert post(client, "/register", {"username":"asha", "name":"Asha Demo", "password":"strong-pass", "email":""}).status_code == 302
    assert client.get(review_url).status_code == 200
    assert post(client, "/logout").status_code == 302
    assert client.get(review_url).status_code == 404
    assert post(client, "/login", {"username":"asha", "password":"strong-pass"}).status_code == 302
    assert client.get(review_url).status_code == 200
    with app.app_context():
        from resume_app.db import get_db
        user = get_db().execute("SELECT password_hash FROM users WHERE username='asha'").fetchone()
        assert user["password_hash"] != "strong-pass"


def test_rank_no_identifiers_enter_model():
    roles_a = rank_roles({"name":"A", "email":"example@example.invalid"}, [])
    roles_b = rank_roles({"name":"Different", "email":"other@example.invalid"}, [])
    assert roles_a == roles_b


def test_job_aliases_and_review_states():
    from resume_app.job_match import compare_job
    skills = [{"name": name, "status": state, "evidence": name + " proof"} for name, state in
              [("SQL", "available"), ("Excel", "needs_improvement"),
               ("Java", "rejected"), ("Python", "unconfirmed")]]
    result = compare_job("MySQL SQL spreadsheet Java Python Docker", skills)
    assert (result["count"], result["total"], result["percent"]) == (1, 5, 20)
    groups = result["groups"]
    assert groups["Confirmed matches"][0]["mention"] == "MySQL"
    assert groups["Needs improvement"][0]["evidence"] == "Excel proof"
    gaps = groups["Missing or not confirmed"]
    assert {g["status"] for g in gaps} == {"missing", "unconfirmed", "rejected"}
    assert all(not g["evidence"] and g["next"] for g in gaps)
    assert compare_job("ZorbSQL", skills)["percent"] is None
    assert compare_job("x" * 700 + " SQL", skills)["count"] == 1


def test_job_route(client, app):
    review, report = complete_analysis(client)
    job = review.replace("/review", "/job")
    for page in ("skills", "recommendations", "report"):
        assert job.encode() in client.get(report.replace("report", page)).data
    assert client.get(job).status_code == 200
    assert client.post(job, data={"description": "SQL"}).status_code == 400
    result = post(client, job, {"description": "<script>test</script> PostgreSQL and Docker"})
    assert result.status_code == 200 and b"1 of 2 (50.0%)" in result.data
    assert b"Resume evidence" in result.data and b"Python, SQL, Excel" in result.data
    assert b"&lt;script&gt;" in result.data and b"<script>" not in result.data
    assert b"Docker &middot; missing" in result.data and b"<mark>PostgreSQL</mark>" in result.data
    assert result.headers["Cache-Control"] == "no-store"
    assert b"PostgreSQL" not in client.get(job).data
    assert b"No known skills" in post(client, job, {"description": "Zorbium"}).data
    other = app.test_client()
    other.get("/")
    assert other.get(job).status_code == 404
    assert post(other, job, {"description": "SQL"}).status_code == 404


@pytest.mark.parametrize("text", ["", "   ", "x" * 12001])
def test_job_invalid_input(client, text):
    review = upload(client).headers["Location"]
    job = review.replace("/review", "/job")
    assert client.get(job).headers["Location"] == review
    post(client, review, {"skills": "Python"})
    assert post(client, job, {"description": text}).status_code == 400


def test_demo_input_notices(app, client):
    app.config["RESUME_DEMO"] = True
    for path in ("/", "/upload"):
        page = client.get(path).data
        assert b"Public demo only" not in page
        assert b"Demo data may reset" in page
    home = client.get("/").data
    assert b'name="resume"' in home and b"Dashboard" not in home and b"Sign in" not in home
    for path in ("/register", "/login", "/account"):
        assert client.get(path).location == "/"


def test_two_guest_resumes_are_independent(app, client):
    app.config["RESUME_DEMO"] = True
    first, old_report = complete_analysis(client)
    old_token = token(client)
    assert b"Python, SQL, Excel" in post(client, first.replace("/review", "/job"),
                                         {"description": "Python OldPosting"}).data
    assert upload(client, "broken.pdf", b"invalid").status_code == 200
    assert client.get(first).status_code == 200
    lines = ["Robin Example", "Education", "BSc Computing", "Skills: Linux, Docker",
             "Projects", "Built GreenBox containers with Docker."]
    new = upload(client, "new.pdf", pdf_bytes(lines)).headers["Location"]
    assert new != first and old_token != token(client)
    for suffix in ("review", "skills", "recommendations", "job", "gap", "report", "report.pdf"):
        assert client.get(first.replace("review", suffix)).status_code == 404
    assert client.post(new, data={"csrf_token": old_token}).status_code == 400
    review = client.get(new)
    assert b"Robin Example" in review.data and b"GreenBox" in review.data
    skills = post(client, new, parse_profile("\n".join(lines))).headers["Location"]
    roles = post(client, skills).headers["Location"]
    job = new.replace("review", "job")
    result = post(client, job, {"description": "Docker and Figma"})
    assert b"1 of 2 (50.0%)" in result.data and b"Linux, Docker" in result.data
    gap = post(client, roles, {"role": "Data Analyst"}).headers["Location"]
    report = gap.replace("/gap", "/report")
    for response in (review, client.get(skills), client.get(roles), result, client.get(gap), client.get(report)):
        assert response.status_code == 200 and response.headers["Cache-Control"] == "no-store"
        for stale in (b"Asha Demo", b"asha@example.invalid", b"Python, SQL, Excel", b"OldPosting", b"sample.docx"):
            assert stale not in response.data
    pdf = client.get(report + ".pdf")
    with fitz.open(stream=pdf.data, filetype="pdf") as doc:
        text = " ".join(page.get_text() for page in doc)
    assert "Robin Example" in text and "GreenBox" in text
    assert "Asha Demo" not in text and "Python, SQL, Excel" not in text
    other = app.test_client()
    their = upload(other).headers["Location"]
    assert client.get(their).status_code == 404
    for path in (new, job, report, report + ".pdf"):
        assert other.get(path).status_code == 404
    assert client.post("/start-over").status_code == 400
    assert post(client, "/start-over").status_code == 303
    assert client.get(report + ".pdf").status_code == 404
    assert other.get(their).status_code == 200


def test_start_over_preserves_registered_records(app, client):
    client.get("/")
    post(client, "/register", {"username": "teststudent", "name": "Demo", "password": "example-pass"})
    first = upload(client).headers["Location"]
    second = upload(client).headers["Location"]
    post(client, "/start-over")
    assert client.get(first).status_code == client.get(second).status_code == 200
    assert b"sample.docx" in client.get("/account").data
    assert b"sample.docx" not in client.get("/").data
