"""Read-only access-path comparison, full integrity checks and an isolated rollback."""
import json
import platform
import sqlite3
import statistics
import sys
import time
from pathlib import Path

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import service


def run():
    db=sqlite3.connect((root/'data/jobmatch.sqlite3').as_uri()+'?mode=ro',uri=True)
    result=dict(python=platform.python_version(),sqlite=sqlite3.sqlite_version,system=platform.system(),machine=platform.machine())
    result['integrity']=db.execute('PRAGMA integrity_check').fetchone()[0]
    result['foreign_key_violations']=len(db.execute('PRAGMA foreign_key_check').fetchall())
    result['jobs_without_exactly_one_original']=db.execute("""SELECT count(*) FROM job_posting j WHERE
        (SELECT count(*) FROM job_source s WHERE s.job_id=j.job_id AND role='岗位原记录')<>1""").fetchone()[0]
    assert result['integrity']=='ok' and not result['foreign_key_violations'] and not result['jobs_without_exactly_one_original']
    city=db.execute("SELECT city_id FROM city WHERE name='北京'").fetchone()[0]
    baseline=None
    for name,hint in [('scan','NOT INDEXED'),('planner','')]:
        q='SELECT job_id FROM job_posting '+hint+' WHERE source_city_id=? ORDER BY job_id LIMIT 30'
        ids=db.execute(q,(city,)).fetchall()
        if baseline is None:baseline=ids
        assert ids==baseline and len(ids)==30
        samples=[]
        for _ in range(31):
            start=time.perf_counter_ns();db.execute(q,(city,)).fetchall()
            samples.append((time.perf_counter_ns()-start)/1e6)
        result[name]=dict(plan=[r[-1] for r in db.execute('EXPLAIN QUERY PLAN '+q,(city,))],
                          median_ms=round(statistics.median(samples),4),runs=len(samples),rows=len(ids))
    db.row_factory=sqlite3.Row
    args=dict(floor='10000',currency='HKD',period='月',label='常规薪资')
    result['snapshot_pay_query']=service.search(db,args,'2026-11-28 12:00:00')['total']
    assert result['snapshot_pay_query']==41
    db.close()
    db=sqlite3.connect(':memory:')
    db.executescript((root/'db/schema.sql').read_text(encoding='utf-8'))
    try:
        with db:
            rid=db.execute('INSERT INTO resume DEFAULT VALUES').lastrowid
            db.execute('INSERT INTO resume_skill VALUES(?,?)',(rid,-1))
    except sqlite3.IntegrityError:pass
    else:raise AssertionError('无效外键被接受')
    result['after_failed_transaction']=db.execute('SELECT count(*) FROM resume').fetchone()[0]
    assert result['after_failed_transaction']==0
    db.close()
    return result


if __name__=='__main__':print(json.dumps(run(),ensure_ascii=False,indent=2))
