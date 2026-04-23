import sqlite3
conn = sqlite3.connect('openmdr_store.db')
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cur.fetchall()
print('Tables:', tables)
for table in tables:
    tname = table[0]
    cur.execute(f"SELECT COUNT(*) FROM {tname}")
    count = cur.fetchone()[0]
    print(f"  {tname}: {count} records")
    cur.execute(f"SELECT * FROM {tname} LIMIT 2")
    rows = cur.fetchall()
    for row in rows:
        print(f"    {str(row)[:200]}")
conn.close()
