"""Flask controller: upload → review → discover → recommend → gap → report."""
import json
import os
import secrets
import sqlite3
from pathlib import Path
from flask import Flask, abort, flash, redirect, render_template, request, send_file, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from . import db
from .parsing import FIELDS, MAX_FILE_BYTES, ResumeError, extract_text, parse_profile
from .skills import discover, ALIASES
from .job_match import compare_job, LIMIT
from .matching import ROLES, ROLE_BY_NAME, rank_roles, skill_gap, resume_suggestions
from .reporting import create_pdf, DISCLAIMER

PROFILE_FIELDS = ("name", "email", "phone", *FIELDS, "other")
STATUSES = ("available", "needs_improvement", "rejected", "unconfirmed")


def _local_secret(instance_path):
    file = Path(instance_path) / "secret.key"
    try:
        fd = os.open(file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return file.read_text().strip()
    with os.fdopen(fd, "w") as out:
        key = secrets.token_hex(32)
        out.write(key)
    return key


def create_app(config=None):
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, mode=0o700, exist_ok=True)
    app.config.update(RESUME_DEMO=os.environ.get("RESUME_DEMO") == "1",
                      SECRET_KEY=os.environ.get("RESUME_SECRET_KEY") or _local_secret(app.instance_path),
                      DATABASE=str(Path(app.instance_path) / "resume.sqlite3"),
                      MAX_CONTENT_LENGTH=MAX_FILE_BYTES + 512 * 1024,
                      MAX_FORM_MEMORY_SIZE=256*1024, SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=os.environ.get("RESUME_HTTPS") == "1")
    if config:
        app.config.update(config)
    db.init_app(app)
    with app.app_context():
        db.init_db()

    @app.before_request
    def protect():
        if app.config["RESUME_DEMO"]:
            if not session.get("owner", "").startswith("guest:"):
                session.clear()
            if request.endpoint in {"register", "login", "account"}:
                return redirect(url_for("dashboard"), code=303)
        if "owner" not in session:
            session["owner"] = "guest:" + secrets.token_hex(24)
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(32)
        if request.method == "POST" and not secrets.compare_digest(request.form.get("csrf_token", ""), session["csrf"]):
            abort(400, "Invalid or expired form. Refresh and try again.")

    @app.after_request
    def security(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self'; img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
        return response

    @app.context_processor
    def common():
        return {"csrf_token": session.get("csrf"), "display_name": session.get("display_name"), "disclaimer": DISCLAIMER}

    def owned(analysis_id):
        if app.config["RESUME_DEMO"] and session.get("current") != analysis_id:
            abort(404)
        row = db.get_db().execute("SELECT * FROM analyses WHERE id = ? AND owner = ?", (analysis_id, session["owner"])).fetchone()
        if row is None:
            abort(404)
        result = dict(row)
        result["profile"] = json.loads(result["profile_json"])
        result["skills"] = json.loads(result["skills_json"]) if result["skills_json"] else None
        return result

    def update(analysis_id, **changes):
        allowed = {"profile_json", "skills_json", "target_role"}
        if not changes or not set(changes) <= allowed:
            raise ValueError("Invalid analysis update")
        names = ", ".join(f"{key} = ?" for key in changes)
        conn = db.get_db()
        conn.execute(f"UPDATE analyses SET {names}, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND owner = ?",
                     (*changes.values(), analysis_id, session["owner"]))
        conn.commit()

    def log_in(user):
        current = session.get("current")
        # Claim only records belonging to this browser's guest session.
        if session["owner"].startswith("guest:"):
            conn = db.get_db()
            conn.execute("UPDATE analyses SET owner = ? WHERE owner = ?", (f"user:{user['id']}", session["owner"]))
            conn.commit()
        session.clear()
        session["owner"] = f"user:{user['id']}"
        session["current"] = current
        session["display_name"] = user["display_name"]
        session["csrf"] = secrets.token_hex(32)

    @app.route("/")
    def dashboard():
        return render_template("home.html")

    @app.post("/start-over")
    def start_over():
        if session["owner"].startswith("guest:"):
            conn = db.get_db()
            conn.execute("DELETE FROM analyses WHERE owner = ?", (session["owner"],))
            conn.commit()
            session.clear()
        else:
            session.pop("current", None)
            session["csrf"] = secrets.token_hex(32)
        return redirect(url_for("dashboard"), code=303)

    @app.get("/account")
    def account():
        if app.config["RESUME_DEMO"] or not session.get("display_name"):
            return redirect(url_for("dashboard"))
        records = db.get_db().execute("SELECT id, filename, created_at, skills_json IS NOT NULL AS reviewed, target_role FROM analyses WHERE owner = ? ORDER BY created_at DESC, rowid DESC", (session["owner"],)).fetchall()
        return render_template("dashboard.html", records=records)

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()[:254]
            password = request.form.get("password", "")
            if not username or len(username) > 60 or not name or len(name) > 120 or not 8 <= len(password) <= 128:
                flash("Enter a name, username (up to 60 characters) and password (8–128 characters).")
            elif email and ("@" not in email or len(email) > 254):
                flash("Enter a valid email or leave it blank.")
            else:
                conn = db.get_db()
                try:
                    cursor = conn.execute("INSERT INTO users(username, display_name, email, password_hash) VALUES(?,?,?,?)",
                                          (username, name, email or None, generate_password_hash(password)))
                    conn.commit()
                    user = conn.execute("SELECT * FROM users WHERE id = ?", (cursor.lastrowid,)).fetchone()
                    log_in(user)
                    return redirect(url_for("dashboard"))
                except sqlite3.IntegrityError:
                    flash("That username is already used.")
        return render_template("auth.html", registration=True)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            username = request.form.get("username", "").strip()[:60]
            password = request.form.get("password", "")[:128]
            user = db.get_db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
            if user and check_password_hash(user["password_hash"], password):
                log_in(user)
                return redirect(url_for("dashboard"))
            flash("Username or password is incorrect.")
        return render_template("auth.html", registration=False)

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("dashboard"))

    @app.route("/upload", methods=["GET", "POST"])
    def upload():
        if request.method == "POST":
            file = request.files.get("resume")
            if not file or not file.filename:
                flash("Choose a PDF or DOCX resume.")
            else:
                filename = secure_filename(file.filename)
                try:
                    raw_text = extract_text(filename, file.stream.read(MAX_FILE_BYTES + 1))
                    profile = parse_profile(raw_text)
                    conn = db.get_db()
                    # Random IDs avoid reusing stale URLs after deletion or a storage reset.
                    analysis_id = secrets.randbits(62) + 1
                    conn.execute("INSERT INTO analyses(id, owner, filename, file_type, raw_text, profile_json) VALUES(?,?,?,?,?,?)",
                                       (analysis_id, session["owner"], filename, Path(filename).suffix.lower(), raw_text, json.dumps(profile)))
                    # Replace only this guest's data, atomically with the successful insert.
                    if session["owner"].startswith("guest:"):
                        conn.execute("DELETE FROM analyses WHERE owner = ? AND id <> ?",
                                     (session["owner"], analysis_id))
                    conn.commit()
                    session["current"] = analysis_id
                    session["csrf"] = secrets.token_hex(32)
                    return redirect(url_for("review", analysis_id=analysis_id))
                except ResumeError as exc:
                    flash(str(exc))
        return render_template("upload.html")

    @app.route("/analysis/<int:analysis_id>/review", methods=["GET", "POST"])
    def review(analysis_id):
        item = owned(analysis_id)
        if request.method == "POST":
            profile = {k: request.form.get(k, "").strip()[:12000] for k in PROFILE_FIELDS}
            skills = discover(profile)
            update(analysis_id, profile_json=json.dumps(profile), skills_json=json.dumps(skills), target_role=None)
            return redirect(url_for("skill_review", analysis_id=analysis_id))
        return render_template("review.html", item=item, fields=PROFILE_FIELDS)

    @app.route("/analysis/<int:analysis_id>/skills", methods=["GET", "POST"])
    def skill_review(analysis_id):
        item = owned(analysis_id)
        if item["skills"] is None:
            return redirect(url_for("review", analysis_id=analysis_id))
        skills = item["skills"]
        if request.method == "POST":
            for index, skill in enumerate(skills):
                status = request.form.get(f"status_{index}", skill["status"])
                if status in STATUSES:
                    skill["status"] = status
                name = request.form.get(f"name_{index}", skill["name"]).strip()
                canonical = next((s for s in ALIASES if s.casefold() == name.casefold()), None)
                if canonical and canonical != skill["name"]:
                    skill["name"] = canonical
                    skill["reason"] += " Candidate corrected the skill label."
                elif name != skill["name"] and name:
                    flash("Skill labels must match a known skill. Unknown labels were left unchanged.")
            # Enforce one status per canonical skill, preferentially explicit.
            dedup = {}
            for skill in skills:
                if skill["name"] not in dedup or (dedup[skill["name"]]["kind"] == "inferred" and skill["kind"] == "explicit"):
                    dedup[skill["name"]] = skill
            update(analysis_id, skills_json=json.dumps(list(dedup.values())), target_role=None)
            return redirect(url_for("recommendations", analysis_id=analysis_id))
        return render_template("skills.html", item=item, skills=skills, aliases=sorted(ALIASES), statuses=STATUSES)

    @app.route("/analysis/<int:analysis_id>/recommendations", methods=["GET", "POST"])
    def recommendations(analysis_id):
        item = owned(analysis_id)
        if item["skills"] is None:
            return redirect(url_for("review", analysis_id=analysis_id))
        if request.method == "POST":
            role = request.form.get("role")
            if role not in ROLE_BY_NAME:
                flash("Select a career role from the dataset.")
            else:
                update(analysis_id, target_role=role)
                return redirect(url_for("gap", analysis_id=analysis_id))
        ranked = rank_roles(item["profile"], item["skills"])
        return render_template("recommendations.html", item=item, ranked=ranked, roles=sorted(ROLE_BY_NAME))

    @app.route("/analysis/<int:analysis_id>/job", methods=["GET", "POST"])
    def job_match(analysis_id):
        item = owned(analysis_id)
        if item["skills"] is None:
            return redirect(url_for("review", analysis_id=analysis_id))
        text, result, error = "", None, None
        if request.method == "POST":
            text = request.form.get("description", "").replace("\r\n", "\n")
            if len(text) > LIMIT:
                error = f"Shorten the description to {LIMIT:,} characters or fewer."
                text = ""
            elif not text.strip():
                error = "Paste a job description before comparing."
            else:
                result = compare_job(text, item["skills"])
        return render_template("job.html", item=item, result=result, description=text,
                               limit=LIMIT, error=error), 400 if error else 200

    @app.get("/analysis/<int:analysis_id>/gap")
    def gap(analysis_id):
        item = owned(analysis_id)
        if item["skills"] is None or item["target_role"] not in ROLE_BY_NAME:
            return redirect(url_for("recommendations", analysis_id=analysis_id))
        return render_template("gap.html", item=item, gap=skill_gap(item["target_role"], item["skills"]))

    def report_data(item):
        gap_data = skill_gap(item["target_role"], item["skills"])
        return rank_roles(item["profile"], item["skills"]), gap_data, resume_suggestions(item["profile"], gap_data)

    @app.get("/analysis/<int:analysis_id>/report")
    def report(analysis_id):
        item = owned(analysis_id)
        if item["skills"] is None or item["target_role"] not in ROLE_BY_NAME:
            return redirect(url_for("recommendations", analysis_id=analysis_id))
        ranked, gap_data, suggestions = report_data(item)
        return render_template("report.html", item=item, ranked=ranked, gap=gap_data, suggestions=suggestions)

    @app.get("/analysis/<int:analysis_id>/report.pdf")
    def download(analysis_id):
        item = owned(analysis_id)
        if item["skills"] is None or item["target_role"] not in ROLE_BY_NAME:
            return redirect(url_for("recommendations", analysis_id=analysis_id))
        ranked, gap_data, suggestions = report_data(item)
        pdf = create_pdf(item["profile"], item["skills"], ranked, gap_data, suggestions)
        return send_file(pdf, mimetype="application/pdf", as_attachment=True, download_name=f"career-guidance-{analysis_id}.pdf")

    @app.post("/analysis/<int:analysis_id>/delete")
    def delete(analysis_id):
        owned(analysis_id)
        conn = db.get_db()
        conn.execute("DELETE FROM analyses WHERE id = ? AND owner = ?", (analysis_id, session["owner"]))
        conn.commit()
        flash("Analysis removed.")
        return redirect(url_for("dashboard"))

    @app.errorhandler(413)
    def too_large(error):
        return render_template("error.html", message="The file exceeds the 8 MB upload limit."), 413

    @app.errorhandler(400)
    @app.errorhandler(404)
    def bad_request(error):
        return render_template("error.html", message="This page is unavailable or the form has expired. Return home and try again."), error.code

    return app
