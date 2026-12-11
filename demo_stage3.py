"""Stage 3 demo helpers. Run after init_db.py:  python demo_stage3.py

1. Shows how SQLite runs the app's queries (EXPLAIN QUERY PLAN), with and without the indexes.
2. Simulates two users to show why the report runs its two queries in one transaction.
"""
import sqlite3

DATABASE = 'job_tracker.db'

JOINS = """
    FROM applications a
    JOIN companies c  ON c.id  = a.company_id
    JOIN statuses s   ON s.id  = a.status_id
    JOIN job_types jt ON jt.id = a.job_type_id
"""

# The same queries the app runs (app.py), with sample filter values
QUERIES = {
    'Applications list':     f"SELECT a.id {JOINS} ORDER BY a.date_applied DESC",
    'Report: date range':    f"SELECT a.id {JOINS} WHERE a.date_applied >= '2026-09-01' "
                             f"AND a.date_applied <= '2026-09-30' ORDER BY a.date_applied DESC",
    'Report: salary range':  f"SELECT a.id {JOINS} WHERE a.salary >= 100000 "
                             f"AND a.salary <= 200000 ORDER BY a.date_applied DESC",
    'Report: company':       f"SELECT a.id {JOINS} WHERE a.company_id = 1 ORDER BY a.date_applied DESC",
    'Report: status':        f"SELECT a.id {JOINS} WHERE a.status_id = 1 ORDER BY a.date_applied DESC",
    'Report: job type':      f"SELECT a.id {JOINS} WHERE a.job_type_id = 1 ORDER BY a.date_applied DESC",
    'Dropdown: companies':   "SELECT id, name FROM companies ORDER BY name",
    'Dropdown: statuses':    "SELECT id, name FROM statuses ORDER BY id",
    'Dropdown: job types':   "SELECT id, name FROM job_types ORDER BY name",
}


def print_plans(db):
    for name, sql in QUERIES.items():
        print(f'  {name}')
        for row in db.execute('EXPLAIN QUERY PLAN ' + sql):
            print(f'      {row[3]}')


def index_demo():
    db = sqlite3.connect(DATABASE)
    indexes = db.execute("""
        SELECT name, sql FROM sqlite_master
        WHERE type = 'index' AND name LIKE 'idx_%'
    """).fetchall()

    print('=== Query plans WITH the indexes ===')
    print_plans(db)
    db.close()

    # Drop the indexes inside a transaction, look at the plans, then roll back
    # so the indexes come back exactly as they were.
    # (New connection: Python caches compiled statements per connection, and a cached
    # EXPLAIN would still show the old plan.)
    db = sqlite3.connect(DATABASE)
    db.execute('BEGIN')
    for name, _ in indexes:
        db.execute(f'DROP INDEX {name}')
    print('\n=== Query plans WITHOUT the indexes (SCAN = reads every row) ===')
    print_plans(db)
    db.rollback()
    db.close()


def transaction_demo():
    print('\n=== Report consistency: user A runs the report while user B adds an application ===')

    def run(in_transaction):
        user_a = sqlite3.connect(DATABASE)
        user_b = sqlite3.connect(DATABASE)
        if in_transaction:
            user_a.execute('BEGIN')
        rows = user_a.execute('SELECT COUNT(*) FROM applications').fetchone()[0]   # report rows
        user_b.execute("""INSERT INTO applications
                              (job_title, company_id, status_id, job_type_id, date_applied)
                          VALUES ('Demo Job', 1, 1, 1, '2026-12-01')""")
        user_b.commit()                                                           # B saves
        stats = user_a.execute('SELECT COUNT(*) FROM applications').fetchone()[0]  # report stats
        if in_transaction:
            user_a.commit()
        user_b.execute("DELETE FROM applications WHERE job_title = 'Demo Job'")    # clean up
        user_b.commit()
        user_a.close()
        user_b.close()
        label = 'one transaction ' if in_transaction else 'no transaction  '
        result = 'consistent' if rows == stats else 'MISMATCH'
        print(f'  {label}: table shows {rows} rows, stats say total = {stats}  -> {result}')

    run(in_transaction=False)
    run(in_transaction=True)


if __name__ == '__main__':
    index_demo()
    transaction_demo()
