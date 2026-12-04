# Release 说明（粘贴到 GitHub Releases）

**Tag:** `v1.0-snapshot-2026-11-28`

**标题:** JobMatch data snapshot, 28 November 2026

**正文:**

This release carries the two data files that are too large for the repository. The source code, schema,
import script and tests are in the repository itself.

| Asset | Size | Place at |
|---|---|---|
| `jobs.csv` | 约 170 MB | `data/jobs.csv` |
| `jobmatch.sqlite3` | 约 164 MB | `data/jobmatch.sqlite3` |

Both files describe the same snapshot dated 28 November 2026. `jobmatch.sqlite3` was rebuilt from
`jobs.csv` with `db/rebuild.py`; `docs/baseline.json` records the row counts of that rebuild.

After downloading, start the application with `python3 app.py --open` and open http://127.0.0.1:8765.
