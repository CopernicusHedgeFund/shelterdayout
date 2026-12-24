#!/usr/bin/env python3
"""Turn out/charities.db into SQL files for Cloudflare D1 (wrangler d1 execute --file). Tables are rebuilt under new names
and swapped in at the end, so the live site keeps reading the old tables until the new ones are complete."""
import sqlite3, sys, os
src = sys.argv[1]; outdir = sys.argv[2]; os.makedirs(outdir, exist_ok=True)
c = sqlite3.connect(src)
TABLES = ["charity", "city_counts", "state_counts", "cause_counts"]
part, lines, size, n = 0, [], 0, 0
def flush():
    global part, lines, size
    if lines:
        open(f"{outdir}/part{part:04d}.sql", "w").write("\n".join(lines) + "\n"); part += 1; lines, size = [], 0
def q(v):
    if v is None: return "NULL"
    if isinstance(v, (int, float)): return repr(v)
    return "'" + str(v).replace("'", "''") + "'"
head = []
for t in TABLES:
    ddl = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()[0]
    head.append(f"DROP TABLE IF EXISTS new_{t};")
    head.append(ddl.replace(f"CREATE TABLE {t}", f"CREATE TABLE new_{t}", 1).replace("\n", " ") + ";")
open(f"{outdir}/0_schema.sql", "w").write("\n".join(head) + "\n")
for t in TABLES:
    cols = [r[1] for r in c.execute(f"PRAGMA table_info({t})")]
    batch = []
    for row in c.execute(f"SELECT * FROM {t}"):
        batch.append("(" + ",".join(q(v) for v in row) + ")"); n += 1
        if len(batch) == 200:
            s = f"INSERT INTO new_{t} ({','.join(cols)}) VALUES " + ",".join(batch) + ";"; lines.append(s); size += len(s); batch = []
            if size > 40_000_000: flush()
    if batch: lines.append(f"INSERT INTO new_{t} ({','.join(cols)}) VALUES " + ",".join(batch) + ";")
flush()
swap = []
for t in TABLES:
    swap += [f"DROP TABLE IF EXISTS {t};", f"ALTER TABLE new_{t} RENAME TO {t};"]
for r in c.execute("SELECT sql FROM sqlite_master WHERE type='index' AND sql IS NOT NULL"):
    swap.append(r[0] + ";")
open(f"{outdir}/zz_swap.sql", "w").write("\n".join(swap) + "\n")
print("rows", n, "parts", part)
