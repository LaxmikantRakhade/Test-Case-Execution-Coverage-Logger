# 🧪 Test Case Execution & Coverage Logger

A web-based test management platform for QA teams. Organise test cases into suites, execute them step by step, record results, and track coverage and pass rates on a live dashboard.

🔗 **Live demo:** https://test-case-execution-coverage-logger.onrender.com
*(Hosted on Render's free tier, so the first load can take up to a minute.)*

---

## ✨ Features

- **Test suites:** group related test cases together
- **Test cases** with title, description, priority and status (Passed / Failed / Blocked / Not Run)
- **Step-by-step execution:** add steps with an action and expected result, then record the actual result for each step during a run
- **Execution history:** every run is logged with its status, time and comments
- **Dashboard metrics:** total cases, test coverage %, pass rate, fail rate, blocked and not-run rates
- **Reports:** per-suite breakdown of results
- **Export:** download results as **CSV** or a printable **HTML report**

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python, Flask |
| Database | SQLite |
| Frontend | HTML (Jinja2 templates), CSS, JavaScript |
| Deployment | Gunicorn on Render |

---

## 🗄️ Database Design

```
suites ──< test_cases ──< test_steps
                 └──────< executions
```
Deleting a suite automatically removes its test cases, steps and executions (`ON DELETE CASCADE`).

---

## 🚀 Run Locally

```bash
pip install -r requirements.txt
python app.py
```
Then open http://127.0.0.1:5000

---

## 👤 Author

**Laxmikant Rakhade** · [LinkedIn](https://www.linkedin.com/in/laxmikant-rakhade2006/) · [GitHub](https://github.com/LaxmikantRakhade)
