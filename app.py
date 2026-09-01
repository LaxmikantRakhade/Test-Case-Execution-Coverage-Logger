from flask import Flask, render_template, request, redirect, url_for, flash, Response
import sqlite3
import os
import csv
import io
from datetime import datetime

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_DIR = os.path.join(BASE_DIR, "database")
DATABASE = os.path.join(DATABASE_DIR, "testflow.db")

os.makedirs(DATABASE_DIR, exist_ok=True)


# ============================================================
# DATABASE
# ============================================================

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS suites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS test_cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            suite_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            priority TEXT DEFAULT 'Medium',
            status TEXT DEFAULT 'Not Run',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (suite_id)
                REFERENCES suites(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS test_steps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            test_case_id INTEGER NOT NULL,
            step_number INTEGER NOT NULL,
            action TEXT NOT NULL,
            expected_result TEXT NOT NULL,
            actual_result TEXT DEFAULT '',
            status TEXT DEFAULT 'Not Run',
            FOREIGN KEY (test_case_id)
                REFERENCES test_cases(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS executions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            test_case_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            executed_by TEXT DEFAULT 'Test Engineer',
            execution_time TEXT NOT NULL,
            comments TEXT DEFAULT '',
            FOREIGN KEY (test_case_id)
                REFERENCES test_cases(id)
                ON DELETE CASCADE
        );
    """)

    conn.commit()
    conn.close()


# ============================================================
# METRICS
# ============================================================

def calculate_metrics():
    conn = get_db()

    total = conn.execute(
        "SELECT COUNT(*) FROM test_cases"
    ).fetchone()[0]

    passed = conn.execute(
        "SELECT COUNT(*) FROM test_cases WHERE status = 'Passed'"
    ).fetchone()[0]

    failed = conn.execute(
        "SELECT COUNT(*) FROM test_cases WHERE status = 'Failed'"
    ).fetchone()[0]

    blocked = conn.execute(
        "SELECT COUNT(*) FROM test_cases WHERE status = 'Blocked'"
    ).fetchone()[0]

    not_run = conn.execute(
        "SELECT COUNT(*) FROM test_cases WHERE status = 'Not Run'"
    ).fetchone()[0]

    conn.close()

    executed = passed + failed + blocked

    coverage = round((executed / total) * 100, 1) if total else 0
    pass_rate = round((passed / total) * 100, 1) if total else 0
    fail_rate = round((failed / total) * 100, 1) if total else 0
    blocked_rate = round((blocked / total) * 100, 1) if total else 0
    not_run_rate = round((not_run / total) * 100, 1) if total else 0

    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "blocked": blocked,
        "not_run": not_run,
        "executed": executed,
        "coverage": coverage,
        "pass_rate": pass_rate,
        "fail_rate": fail_rate,
        "blocked_rate": blocked_rate,
        "not_run_rate": not_run_rate
    }


# ============================================================
# DASHBOARD
# ============================================================

@app.route("/")
def index():
    conn = get_db()

    metrics = calculate_metrics()

    recent = conn.execute("""
        SELECT
            tc.id,
            tc.title,
            tc.priority,
            tc.status,
            s.name AS suite_name
        FROM test_cases tc
        JOIN suites s ON tc.suite_id = s.id
        ORDER BY tc.updated_at DESC, tc.id DESC
        LIMIT 8
    """).fetchall()

    suite_count = conn.execute(
        "SELECT COUNT(*) FROM suites"
    ).fetchone()[0]

    conn.close()

    return render_template(
        "index.html",
        metrics=metrics,
        recent=recent,
        suite_count=suite_count
    )


# ============================================================
# SUITES
# ============================================================

@app.route("/suites")
def suites():
    conn = get_db()

    suites_data = conn.execute("""
        SELECT
            s.id,
            s.name,
            s.description,
            s.created_at,
            COUNT(tc.id) AS case_count
        FROM suites s
        LEFT JOIN test_cases tc
            ON s.id = tc.suite_id
        GROUP BY s.id
        ORDER BY s.id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "suites.html",
        suites=suites_data
    )


@app.route("/add-suite", methods=["POST"])
def add_suite():
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()

    if not name:
        flash("Suite name is required.", "danger")
        return redirect(url_for("suites"))

    conn = get_db()

    conn.execute("""
        INSERT INTO suites
        (name, description, created_at)
        VALUES (?, ?, ?)
    """, (
        name,
        description,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))

    conn.commit()
    conn.close()

    flash("Test suite created successfully.", "success")

    return redirect(url_for("suites"))


@app.route("/delete-suite/<int:suite_id>", methods=["POST"])
def delete_suite(suite_id):
    conn = get_db()

    conn.execute(
        "DELETE FROM suites WHERE id = ?",
        (suite_id,)
    )

    conn.commit()
    conn.close()

    flash("Test suite deleted successfully.", "success")

    return redirect(url_for("suites"))


# ============================================================
# TEST CASES
# ============================================================

@app.route("/test-cases")
def test_cases():
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()
    priority = request.args.get("priority", "").strip()

    conn = get_db()

    query = """
        SELECT
            tc.*,
            s.name AS suite_name,
            COUNT(ts.id) AS step_count
        FROM test_cases tc
        JOIN suites s
            ON tc.suite_id = s.id
        LEFT JOIN test_steps ts
            ON tc.id = ts.test_case_id
        WHERE 1=1
    """

    params = []

    if search:
        query += """
            AND (
                tc.title LIKE ?
                OR tc.description LIKE ?
                OR s.name LIKE ?
            )
        """
        keyword = f"%{search}%"
        params.extend([keyword, keyword, keyword])

    if status:
        query += " AND tc.status = ?"
        params.append(status)

    if priority:
        query += " AND tc.priority = ?"
        params.append(priority)

    query += """
        GROUP BY tc.id
        ORDER BY tc.id DESC
    """

    cases = conn.execute(query, params).fetchall()

    suites_data = conn.execute("""
        SELECT *
        FROM suites
        ORDER BY name
    """).fetchall()

    conn.close()

    return render_template(
        "test_cases.html",
        cases=cases,
        suites=suites_data,
        search=search,
        selected_status=status,
        selected_priority=priority
    )


@app.route("/add-test-case", methods=["POST"])
def add_test_case():
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    priority = request.form.get("priority", "Medium")
    suite_id = request.form.get("suite_id")

    if not title:
        flash("Test case title is required.", "danger")
        return redirect(url_for("test_cases"))

    if not suite_id:
        flash("Please select a test suite.", "danger")
        return redirect(url_for("test_cases"))

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = get_db()

    conn.execute("""
        INSERT INTO test_cases
        (
            suite_id,
            title,
            description,
            priority,
            status,
            created_at,
            updated_at
        )
        VALUES (?, ?, ?, ?, 'Not Run', ?, ?)
    """, (
        suite_id,
        title,
        description,
        priority,
        now,
        now
    ))

    conn.commit()
    conn.close()

    flash("Test case created successfully.", "success")

    return redirect(url_for("test_cases"))


@app.route("/delete-test-case/<int:case_id>", methods=["POST"])
def delete_test_case(case_id):
    conn = get_db()

    conn.execute(
        "DELETE FROM test_cases WHERE id = ?",
        (case_id,)
    )

    conn.commit()
    conn.close()

    flash("Test case deleted successfully.", "success")

    return redirect(url_for("test_cases"))


# ============================================================
# EXECUTION
# ============================================================

@app.route("/execution/<int:case_id>")
def execution(case_id):
    conn = get_db()

    case = conn.execute("""
        SELECT
            tc.*,
            s.name AS suite_name
        FROM test_cases tc
        JOIN suites s
            ON tc.suite_id = s.id
        WHERE tc.id = ?
    """, (case_id,)).fetchone()

    if not case:
        conn.close()
        flash("Test case not found.", "danger")
        return redirect(url_for("test_cases"))

    steps = conn.execute("""
        SELECT *
        FROM test_steps
        WHERE test_case_id = ?
        ORDER BY step_number
    """, (case_id,)).fetchall()

    conn.close()

    return render_template(
        "execution.html",
        case=case,
        steps=steps
    )


@app.route("/add-step/<int:case_id>", methods=["POST"])
def add_step(case_id):
    action = request.form.get("action", "").strip()
    expected_result = request.form.get("expected_result", "").strip()

    if not action or not expected_result:
        flash(
            "Action and expected result are required.",
            "danger"
        )
        return redirect(
            url_for("execution", case_id=case_id)
        )

    conn = get_db()

    exists = conn.execute(
        "SELECT id FROM test_cases WHERE id = ?",
        (case_id,)
    ).fetchone()

    if not exists:
        conn.close()
        flash("Test case not found.", "danger")
        return redirect(url_for("test_cases"))

    last_step = conn.execute("""
        SELECT MAX(step_number)
        FROM test_steps
        WHERE test_case_id = ?
    """, (case_id,)).fetchone()[0]

    next_step = (last_step or 0) + 1

    conn.execute("""
        INSERT INTO test_steps
        (
            test_case_id,
            step_number,
            action,
            expected_result,
            actual_result,
            status
        )
        VALUES (?, ?, ?, ?, '', 'Not Run')
    """, (
        case_id,
        next_step,
        action,
        expected_result
    ))

    conn.commit()
    conn.close()

    flash(
        f"Step {next_step} added successfully.",
        "success"
    )

    return redirect(
        url_for("execution", case_id=case_id)
    )


@app.route("/run-execution/<int:case_id>", methods=["POST"])
def run_execution(case_id):
    conn = get_db()

    steps = conn.execute("""
        SELECT *
        FROM test_steps
        WHERE test_case_id = ?
        ORDER BY step_number
    """, (case_id,)).fetchall()

    if not steps:
        conn.close()

        flash(
            "Add at least one test step before execution.",
            "warning"
        )

        return redirect(
            url_for("execution", case_id=case_id)
        )

    statuses = []

    for step in steps:

        step_id = step["id"]

        actual_result = request.form.get(
            f"actual_{step_id}",
            ""
        ).strip()

        status = request.form.get(
            f"step_status_{step_id}",
            "Not Run"
        )

        allowed = {
            "Passed",
            "Failed",
            "Blocked",
            "Not Run"
        }

        if status not in allowed:
            status = "Not Run"

        conn.execute("""
            UPDATE test_steps
            SET
                actual_result = ?,
                status = ?
            WHERE id = ?
        """, (
            actual_result,
            status,
            step_id
        ))

        statuses.append(status)

    if any(s == "Failed" for s in statuses):
        final_status = "Failed"

    elif any(s == "Blocked" for s in statuses):
        final_status = "Blocked"

    elif all(s == "Passed" for s in statuses):
        final_status = "Passed"

    else:
        final_status = "Not Run"

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn.execute("""
        UPDATE test_cases
        SET
            status = ?,
            updated_at = ?
        WHERE id = ?
    """, (
        final_status,
        now,
        case_id
    ))

    executed_by = request.form.get(
        "executed_by",
        "Test Engineer"
    ).strip() or "Test Engineer"

    comments = request.form.get(
        "comments",
        ""
    ).strip()

    conn.execute("""
        INSERT INTO executions
        (
            test_case_id,
            status,
            executed_by,
            execution_time,
            comments
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        case_id,
        final_status,
        executed_by,
        now,
        comments
    ))

    conn.commit()
    conn.close()

    if final_status == "Passed":
        category = "success"
    elif final_status == "Failed":
        category = "danger"
    else:
        category = "warning"

    flash(
        f"Execution completed. Final status: {final_status}",
        category
    )

    return redirect(
        url_for("execution", case_id=case_id)
    )


# ============================================================
# REPORTS
# ============================================================

@app.route("/reports")
def reports():
    conn = get_db()

    metrics = calculate_metrics()

    executions = conn.execute("""
        SELECT
            e.*,
            tc.title AS test_title,
            s.name AS suite_name
        FROM executions e
        JOIN test_cases tc
            ON e.test_case_id = tc.id
        JOIN suites s
            ON tc.suite_id = s.id
        ORDER BY e.id DESC
    """).fetchall()

    suite_metrics = conn.execute("""
        SELECT
            s.name,
            COUNT(tc.id) AS total,
            SUM(CASE WHEN tc.status = 'Passed' THEN 1 ELSE 0 END) AS passed,
            SUM(CASE WHEN tc.status = 'Failed' THEN 1 ELSE 0 END) AS failed,
            SUM(CASE WHEN tc.status = 'Blocked' THEN 1 ELSE 0 END) AS blocked
        FROM suites s
        LEFT JOIN test_cases tc
            ON s.id = tc.suite_id
        GROUP BY s.id
        ORDER BY s.name
    """).fetchall()

    conn.close()

    return render_template(
        "reports.html",
        metrics=metrics,
        executions=executions,
        suite_metrics=suite_metrics
    )


# ============================================================
# CSV DOWNLOAD
# ============================================================

@app.route("/download/csv")
def download_csv():
    conn = get_db()

    rows = conn.execute("""
        SELECT
            e.id,
            tc.id AS test_case_id,
            tc.title,
            s.name AS suite_name,
            tc.priority,
            e.status,
            e.executed_by,
            e.execution_time,
            e.comments
        FROM executions e
        JOIN test_cases tc
            ON e.test_case_id = tc.id
        JOIN suites s
            ON tc.suite_id = s.id
        ORDER BY e.id DESC
    """).fetchall()

    conn.close()

    output = io.StringIO()

    writer = csv.writer(output)

    writer.writerow([
        "Execution ID",
        "Test Case ID",
        "Test Case",
        "Suite",
        "Priority",
        "Status",
        "Executed By",
        "Execution Time",
        "Comments"
    ])

    for row in rows:
        writer.writerow([
            row["id"],
            f"TC-{row['test_case_id']:03d}",
            row["title"],
            row["suite_name"],
            row["priority"],
            row["status"],
            row["executed_by"],
            row["execution_time"],
            row["comments"] or ""
        ])

    response = Response(
        output.getvalue(),
        mimetype="text/csv"
    )

    response.headers["Content-Disposition"] = (
        "attachment; filename=testflow-report.csv"
    )

    return response


# ============================================================
# HTML REPORT DOWNLOAD
# ============================================================

@app.route("/download/report")
def download_report():
    conn = get_db()

    metrics = calculate_metrics()

    executions = conn.execute("""
        SELECT
            e.*,
            tc.title AS test_title,
            s.name AS suite_name
        FROM executions e
        JOIN test_cases tc
            ON e.test_case_id = tc.id
        JOIN suites s
            ON tc.suite_id = s.id
        ORDER BY e.id DESC
    """).fetchall()

    conn.close()

    html = render_template(
        "print_report.html",
        metrics=metrics,
        executions=executions,
        generated_at=datetime.now().strftime(
            "%d %B %Y, %I:%M %p"
        )
    )

    response = Response(
        html,
        mimetype="text/html"
    )

    response.headers["Content-Disposition"] = (
        "attachment; filename=testflow-report.html"
    )

    return response


# ============================================================
# SETTINGS
# ============================================================

@app.route("/settings")
def settings():
    return render_template("settings.html")


# ============================================================
# START APPLICATION
# ============================================================

init_db()


if __name__ == "__main__":

    print("")
    print("=" * 60)
    print("                 TESTFLOW")
    print("       Test Management & Execution Platform")
    print("=" * 60)
    print("")
    print("Application: http://127.0.0.1:5000")
    print("")
    print("=" * 60)

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )
