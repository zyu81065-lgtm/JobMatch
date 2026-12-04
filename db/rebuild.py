"""单一数据输入的重建：python3 rebuild.py 业务基础大表.csv 新业务库.sqlite3"""
import argparse
import csv
import json
import sqlite3
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
csv.field_size_limit(1 << 27)

# 原子列按业务含义命名；只有本身一对多的事实才使用数组。
JOB_FIELDS = """job_id source_job_code department job_title_original_variant job_title_std
job_grade recruitment_type vacancy_count vacancy_min vacancy_max vacancy_note work_location_raw
benefits_raw duties_raw requirements_raw education_raw education_floor
major_raw experience_raw experience_min_years experience_kind use_experience_floor working_hours_raw
published_at deadline deadline_time open_deadline cancelled""".split()
HEADERS = JOB_FIELDS + """source_city org_kind org_name employer_id affiliation_city work_cities
place_and_work_labels pay skill_evidence source_records""".split()


def pack(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def insert(db, table, values):
    cols = ','.join(values)
    marks = ','.join('?' for _ in values)
    return db.execute(f'INSERT INTO {table} ({cols}) VALUES ({marks})', tuple(values.values()))


def load(db, file):
    employers, documents, cities = {}, {}, {}
    skills = dict(db.execute('SELECT name,skill_id FROM skill'))

    def intern_city(name):
        if name is None:
            return None
        if name not in cities:
            cities[name] = db.execute('INSERT INTO city(name) VALUES(?)', (name,)).lastrowid
        return cities[name]

    def remember(table, cache, key, values):
        if key in cache:
            if values != cache[key]:
                raise ValueError(f'{table} 的同一标识存在冲突：{key}')
        else:
            insert(db, table, values)
            cache[key] = values

    with file.open(encoding='utf-8-sig', newline='') as fp:
        reader = csv.DictReader(fp)
        if reader.fieldnames != HEADERS:
            raise ValueError('输入应为自足业务基础大表，列名不匹配。')
        for row in reader:
            record = {k:row[k] or None for k in JOB_FIELDS}
            job = row['job_id']
            record['source_city_id'] = intern_city(row['source_city'] or None)
            sources = json.loads(row['source_records'])
            originals = [s for s in sources if s['role']=='岗位原记录']
            if len(originals)!=1:
                raise ValueError(f'{job} 需要恰好一条原记录。')
            for source in sources:
                doc = source['document']
                remember('source_document', documents, doc['document_id'], doc)
            kind = row['org_kind']
            name = row['org_name']
            if bool(kind)!=bool(name) or kind not in ('','已确认单位','招录分组','来源单位栏'):
                raise ValueError(f'{job} 单位类型不完整。')
            if (kind=='已确认单位')!=bool(row['employer_id']):
                raise ValueError(f'{job} 单位身份与标识不一致。')
            if kind=='已确认单位':
                eid = int(row['employer_id'])
                doc_id = originals[0]['document']['document_id']
                remember('employer', employers, eid, dict(employer_id=eid, document_id=doc_id, name=name))
                record['employer_id'] = eid
            elif kind=='招录分组':
                record['recruitment_group'] = name
            elif kind=='来源单位栏':
                record['source_employer_label'] = name
            record['affiliation_id'] = intern_city(row['affiliation_city'] or None)
            insert(db, 'job_posting', record)
            for source in sources:
                db.execute('INSERT INTO job_source VALUES(?,?,?,?,?,?)',
                           (source['source_record_id'], job, source['document']['document_id'],
                            source['locator'], source['role'], pack(source['content'])))
            for city in json.loads(row['work_cities']):
                db.execute('INSERT INTO job_city VALUES(?,?)',(job,intern_city(city)))
            for label in json.loads(row['place_and_work_labels']):
                db.execute('INSERT INTO job_label VALUES(?,?,?)',(job,label['kind'],label['value']))
            pay = json.loads(row['pay'])
            if pay:
                if not pay['options']:
                    raise ValueError(f'{job} 有待遇描述却缺少方案。')
                if pay.get('basis') or pay.get('display_override'):
                    insert(db, 'job_pay_context', dict(job_id=job, basis=pay.get('basis'),
                                                       display_override=pay.get('display_override')))
                for pos, opt in enumerate(pay['options'], 1):
                    db.execute('INSERT INTO pay_option VALUES(?,?,?,?,?,?,?,?,?)',
                               (job,pos,opt['label'],opt['excerpt'],opt['minimum'],
                                opt['maximum'],opt['currency'],opt['period'],opt['comparable']))
            for hit in json.loads(row['skill_evidence']):
                db.execute('INSERT INTO job_skill VALUES(?,?,?,?)',
                           (job,skills[hit['name']],hit['evidence_field'],hit['excerpt']))


def rebuild(file, target):
    if target.exists():
        raise FileExistsError(f'输出库已存在，请指定新的文件名：{target}')
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp)/'snapshot.sqlite3'
        db = sqlite3.connect(stage)
        try:
            db.executescript((HERE/'schema.sql').read_text(encoding='utf-8'))
            with db:
                load(db, file)
                if db.execute('PRAGMA foreign_key_check').fetchone() or db.execute('PRAGMA integrity_check').fetchone()!=('ok',):
                    raise ValueError('关系完整性检查失败。')
                assert db.execute('SELECT COUNT(*) FROM job').fetchone()==db.execute('SELECT COUNT(*) FROM job_card').fetchone()
                db.execute('ANALYZE')
        finally:
            db.close()
        # 输出只创建一次，避免在同时构建时替换他人的数据库。
        import os
        os.link(stage,target)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv',type=Path)
    parser.add_argument('database',type=Path)
    args=parser.parse_args()
    rebuild(args.csv,args.database)
