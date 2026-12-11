# Job Application Tracker

A Flask web application for tracking job applications, built for CS348 (Information Systems) at Purdue University, Fall 2026.

**Live app:** http://104.197.24.242 (hosted on Google Cloud, see [Deployment](#deployment-google-cloud))

## Tech Stack

| Component | Technology |
|-----------|------------|
| Backend | Python 3 / Flask |
| Database | SQLite, accessed with Python's built-in sqlite3 module (plain SQL, no ORM) |
| Frontend | Jinja2 templates, HTML/CSS |

## Project Structure

```
cs348-job-application-db/
├── schema.sql             # Tables, constraints, and sample data
├── init_db.py             # Creates job_tracker.db from schema.sql
├── app.py                 # Routes: add/edit/delete (Req 1) and the report (Req 2)
├── demo_stage3.py         # Shows query plans with/without indexes and the transaction demo
├── templates/             # HTML pages (Jinja2)
├── static/style.css
└── requirements.txt
```

## Setup

Requires Python 3.9+.

```powershell
git clone https://github.com/lzapas/cs348-job-application-db.git
cd cs348-job-application-db

python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate

pip install -r requirements.txt
python init_db.py              # creates job_tracker.db with sample data
```

Rerun python init_db.py at any time to reset the database to the sample data.

## Running

```powershell
python app.py
```

Then open http://localhost:5000. Run it from the project folder so it finds job_tracker.db.

## Features

- **Applications** (/applications): add, edit, and delete applications. The company, status, and job type dropdowns are read from the database.
- **Report** (/report): filter by date range, salary range, company, status, and job type. Shows the matching applications plus a count, average/min/max salary, and the share that heard back.
- **SQL injection protection**: every value from the user is passed to sqlite3 as a parameter (? or :name), never inserted into the SQL text.

## Database Design

The tables are created by [schema.sql](schema.sql), which init_db.py runs.

```
companies (id PK, name UNIQUE)
statuses  (id PK, name UNIQUE)
job_types (id PK, name UNIQUE)

applications (id PK, job_title, company_id FK→companies.id, status_id FK→statuses.id,
              job_type_id FK→job_types.id, salary, date_applied, notes)
```

### `applications` (main table)
One row per job application. The add/edit/delete pages (Requirement 1) work on this table, and the report (Requirement 2) filters it.

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PRIMARY KEY | Assigned automatically |
| job_title | TEXT | NOT NULL | |
| company_id | INTEGER | NOT NULL, FK → companies.id | |
| status_id | INTEGER | NOT NULL, FK → statuses.id | |
| job_type_id | INTEGER | NOT NULL, FK → job_types.id | |
| salary | INTEGER | CHECK (salary >= 0), nullable | Annual USD; NULL when the posting lists no pay |
| date_applied | TEXT | NOT NULL | YYYY-MM-DD, which sorts and compares correctly as text |
| notes | TEXT | nullable | |

### Lookup tables: companies, statuses, job_types
Each has id INTEGER PRIMARY KEY and name TEXT NOT NULL UNIQUE.

- **companies**: one row per employer, so a company's name is stored once instead of being repeated on every application.
- **statuses**: Applied, Phone Screen, Interview, Offer, Rejected, Withdrawn. They're inserted in pipeline order, so ORDER BY id gives pipeline order.
- **job_types**: Internship, Full-time, Part-time, Co-op.

Why separate tables instead of a text column on applications:
- No typos or inconsistent values (e.g. "Rejected" vs "Rejectd").
- A name is changed in one row, not on every application.
- The form dropdowns and report filters are built from these tables.

### Relationships

| Relationship | Cardinality | On delete |
|---|---|---|
| companies → applications | 1 : many | Restricted (a company with applications can't be deleted) |
| statuses → applications | 1 : many | Restricted |
| job_types → applications | 1 : many | Restricted |

SQLite only enforces foreign keys when PRAGMA foreign_keys = ON is run on each connection. schema.sql runs it for the setup script, and get_db() in app.py runs it for every web request.

## Indexes

Already indexed by SQLite with no extra work:
- id INTEGER PRIMARY KEY on every table: edit/delete pages (WHERE id = ?), every join to a lookup table, and the statuses dropdown (ORDER BY id).
- name ... UNIQUE on companies and job_types: an automatic index that serves the dropdowns (ORDER BY name) as a covering index.

Added in schema.sql, all on applications:

| Index | Supports |
|---|---|
| idx_applications_date_applied | Applications list (ORDER BY date_applied DESC, no sort step); report date range filter |
| idx_applications_salary | Report salary range filter |
| idx_applications_company_id | Report company filter; foreign key check when a company is deleted |
| idx_applications_status_id | Report status filter; foreign key check when a status is deleted |
| idx_applications_job_type_id | Report job type filter; foreign key check when a job type is deleted |

Run python demo_stage3.py to see each query's plan with and without these indexes.

## Transactions and Concurrency

- **Writes** (add/edit/delete): sqlite3 begins a transaction automatically before each INSERT/UPDATE/DELETE. commit() saves it; on an error rollback() undoes it, so a failed save never leaves partial changes.
- **Report**: the rows query and the statistics query run inside one explicit transaction (BEGIN ... commit()), so both read the same snapshot. Without it, another user's save between the two queries could make the totals disagree with the table (demo_stage3.py shows this).
- **Isolation level**: SQLite transactions are always SERIALIZABLE; there is no weaker level to choose. It allows one writer at a time (a second writer waits up to 5 seconds, the sqlite3 default timeout).
- **WAL mode** (init_db.py): readers see a snapshot and don't block the writer, and the writer doesn't block readers.

## Deployment (Google Cloud)

Live at **http://104.197.24.242**. The app and its SQLite database run together on one Google Cloud Compute Engine VM (e2-micro, Debian 12). `deploy_gcp.sh` sets it up:

- **gunicorn** runs the Flask app as a service (restarts on crash and on reboot), listening only on 127.0.0.1.
- **nginx** takes requests on port 80 and passes them to gunicorn.
- The app runs as a separate `jobtracker` user with no login shell, not as root.
- SQLite is a file on the VM's disk, so there is no database port open to the internet.
- Flask's debug mode is never used on the server, and security updates install automatically.

To deploy: create the VM with HTTP traffic allowed, open SSH from the Google Cloud console, then run:

```bash
curl -O https://raw.githubusercontent.com/lzapas/cs348-job-application-db/main/deploy_gcp.sh
bash deploy_gcp.sh
```

Running it again pulls the latest code and restarts the app, keeping the data.

## AI Usage

**Tool used:** Claude Code (the AI coding assistant, in the VS Code extension). No other AI tools were used.

**What it helped with:**
- Working out what each project stage required from the assignment documents.
- Writing the code step by step with me: the Flask routes, the SQL queries, the templates, and init_db.py.
- Stage 2: rebuilding the app from SQLAlchemy into plain SQL so every query is visible and easy to explain.
- Stage 3: choosing indexes from the queries the app actually runs, adding the report transaction and WAL mode, and writing demo_stage3.py.
- Extra credit: writing deploy_gcp.sh and testing it in a Debian 12 Docker container before running it on Google Cloud.
- Explaining concepts as we went (prepared statements, indexes and query plans, transactions and isolation levels).

**What I decided:** the app idea, the tables (including separate lookup tables for companies, statuses and job types), and what the report filters on and calculates.

**How I verified the output:**
- After each step I ran the app, tested the feature in the browser, and read through the code until I understood it.
- Checked with EXPLAIN QUERY PLAN that each index is actually used, and that the queries fall back to full table scans without them.
- Tried SQL injection inputs myself (in a job title and in the report URL) and confirmed they were stored or compared as plain values.
- Example of a mistake that was caught: the first version of demo_stage3.py printed the same query plans with and without the indexes. The output didn't make sense, and the cause turned out to be sqlite3 reusing a cached query plan, so the script was fixed to use a new connection.

## Project Stages

| Stage | Scope | Status |
|-------|-------|--------|
| 1 | Stack installed, Hello World page, demo video | Complete |
| 2 | Add/edit/delete interface and filtered report | Complete |
| 3 | SQL injection, indexes, transactions, AI usage | Complete |
| Extra credit | Deploy the app and database to a cloud provider | Complete (Google Cloud) |

## Author

Lukas Zapasnikas, Purdue University Computer Science
