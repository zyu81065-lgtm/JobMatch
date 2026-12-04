"""Job search and profile transactions. All values from clients are bound parameters."""
import hashlib
import math
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

LOCAL = timezone(timedelta(hours=8))


def now():
    return datetime.now(LOCAL).strftime('%Y-%m-%d %H:%M:%S')


def connect(path):
    db = sqlite3.connect(path.resolve().as_uri()+'?mode=rw', uri=True, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db


def rows(db, sql, args=()):
    return [dict(r) for r in db.execute(sql, args)]


def meta(db):
    def col(sql):
        return [r[0] for r in db.execute(sql)]
    return dict(jobs=col('SELECT count(*) FROM job_posting')[0],
                documents=col('SELECT count(*) FROM source_document')[0],
                snapshot=col('SELECT as_of_date FROM dataset_snapshot')[0],
                source_cities=col('SELECT name FROM city WHERE city_id IN (SELECT DISTINCT source_city_id FROM job_posting) ORDER BY name'),
                cities=col('SELECT name FROM city WHERE city_id IN (SELECT city_id FROM job_city UNION SELECT affiliation_id FROM job_posting) ORDER BY name'),
                pay=rows(db,'SELECT DISTINCT currency,period,label FROM pay_option WHERE comparable=1 ORDER BY currency,period,label'),
                skills=col('SELECT name FROM skill ORDER BY skill_id'),
                levels=col('SELECT name FROM education_level ORDER BY rank'))


def page_number(params):
    try:
        page = int(params.get('page','1'))
    except (ValueError, TypeError):
        raise ValueError('Enter a positive page number.')
    if not 1 <= page <= 100000:
        raise ValueError('Page number out of range.')
    return page


PAGE = 15
ACTIVE = """j.cancelled=0 AND (j.deadline IS NULL OR
    j.deadline||' '||coalesce(j.deadline_time,'23:59:59') >= :as_of)"""
MATCH = """SELECT js.job_id FROM resume_skill rs JOIN job_skill js USING(skill_id)
 JOIN job_posting j ON j.job_id=js.job_id JOIN resume r ON r.resume_id=rs.resume_id
 LEFT JOIN education_level need ON need.name=j.education_floor
 LEFT JOIN education_level have ON have.name=r.education
 WHERE rs.resume_id=:resume AND """ + ACTIVE + """
 AND (have.rank IS NULL OR need.rank IS NULL OR have.rank>=need.rank)
 AND (r.general_years IS NULL OR j.use_experience_floor=0 OR r.general_years>=j.experience_min_years)
 GROUP BY js.job_id"""


def card_rows(db, ids, as_of):
    if not ids:
        return []
    marks = ','.join('?' for _ in ids)
    sql = f"""SELECT l.job_id,l.title,l.employer,l.work_city,l.work_location,l.affiliation_city,
        l.source_city,l.salary,l.vacancies,l.published_at,l.department,l.recruitment_type,
        CASE WHEN c.closes_at < ? AND l.posting_status<>'已取消' THEN '已过所列截止日'
             ELSE l.posting_status END AS status
        FROM job_listing l JOIN job_card c USING(job_id) WHERE l.job_id IN ({marks})"""
    cards = {r['job_id']:r for r in rows(db,sql,[as_of]+ids)}
    return [cards[j] for j in ids]


def search(db, p, as_of=None):
    page = page_number(p)
    args = dict(as_of=as_of or now(),limit=PAGE,offset=(page-1)*PAGE)
    joins, conditions = [], []
    if p.get('history') != '1':
        conditions.append(ACTIVE)
    if p.get('q','').strip():
        args['q'] = p['q'].strip()[:200].lower()
        conditions.append('instr(lower(j.job_title_std),:q)>0')
    if p.get('org','').strip():
        args['org'] = p['org'].strip()[:200].lower()
        joins.append('LEFT JOIN employer e USING(employer_id)')
        conditions.append("""(instr(lower(j.department),:org)>0 OR
            instr(lower(coalesce(e.name,j.recruitment_group,j.source_employer_label)),:org)>0)""")
    if p.get('source'):
        args['source'] = p['source']
        conditions.append('j.source_city_id=(SELECT city_id FROM city WHERE name=:source)')
    order = 'j.published_at DESC,j.job_id'
    if p.get('city'):
        args['city'] = p['city']
        location = 'SELECT job_id,0 AS priority FROM job_city JOIN city USING(city_id) WHERE name=:city'
        if p.get('loose')=='1':
            location += """ UNION ALL SELECT a.job_id,1 FROM job_posting a JOIN city c ON c.city_id=a.affiliation_id
                WHERE c.name=:city AND a.work_location_raw IS NULL AND NOT EXISTS
                (SELECT 1 FROM job_city w WHERE w.job_id=a.job_id)"""
        joins.append('JOIN ('+location+') loc ON loc.job_id=j.job_id')
        order = 'loc.priority,'+order
    if p.get('education'):
        args['education'] = p['education']
        if not db.execute('SELECT 1 FROM education_level WHERE name=:education',args).fetchone():
            raise ValueError('Choose a listed education level.')
        conditions.append("""(j.education_floor IS NULL OR j.education_floor IN
            (SELECT name FROM education_level WHERE rank <=
            (SELECT rank FROM education_level WHERE name=:education)))""")
    if p.get('years','') != '':
        args['years'] = int(p['years'])
        if not 0 <= args['years'] <= 80:
            raise ValueError('Experience must be between 0 and 80 years.')
        conditions.append('(j.use_experience_floor=0 OR j.experience_min_years<=:years)')
    if p.get('employer_id'):
        args['eid'] = int(p['employer_id'])
        conditions.append('j.employer_id=:eid')
    with_pay = p.get('floor','') != ''
    if with_pay:
        floor = float(p['floor'])
        if not math.isfinite(floor) or floor < 0 or not all(p.get(k) for k in ('currency','period','label')):
            raise ValueError('Choose a pay option and enter a non-negative amount.')
        args.update(currency=p['currency'],period=p['period'],label=p['label'],floor=floor)
        joins.append("""JOIN (SELECT job_id,min(minimum) AS amount FROM pay_option
            WHERE comparable=1 AND currency=:currency AND period=:period AND label=:label
            GROUP BY job_id HAVING min(minimum)>=:floor) pay ON pay.job_id=j.job_id""")
        order = ('loc.priority,' if p.get('city') else '')+'pay.amount DESC,j.job_id'
    body = ' FROM job_posting j '+' '.join(joins)+' WHERE '+(' AND '.join(conditions) or '1')
    total = db.execute('SELECT count(*)'+body,args).fetchone()[0]
    extra = (',loc.priority' if p.get('city') else '')+(',pay.amount' if with_pay else '')
    selected = rows(db,'SELECT j.job_id'+extra+body+' ORDER BY '+order+' LIMIT :limit OFFSET :offset',args)
    cards = card_rows(db,[r['job_id'] for r in selected],args['as_of'])
    for card, hit in zip(cards,selected):
        card.update(hit)
    return dict(total=total,page=page,page_size=PAGE,items=cards)


def detail(db, job):
    r = db.execute("""SELECT l.*,j.source_job_code,j.education_raw,j.experience_raw,j.major_raw,
        j.working_hours_raw,c.job_title_raw,c.closes_at,p.basis FROM job_listing l
        JOIN job j USING(job_id) JOIN job_card c USING(job_id)
        LEFT JOIN job_pay_context p USING(job_id) WHERE l.job_id=?""",(job,)).fetchone()
    if r is None:
        raise LookupError('Job not found.')
    item = dict(r)
    if item['posting_status']!='已取消' and item['closes_at'] and item['closes_at']<now():
        item['posting_status']='已过所列截止日'
    item['sources']=rows(db,"""SELECT s.role,s.locator,d.title,d.entry_url,d.fetch_url,d.media_type,s.raw_json
        FROM job_source s JOIN source_document d USING(document_id) WHERE job_id=?
        ORDER BY (role='岗位原记录') DESC,source_record_id""",(job,))
    item['skills']=rows(db,'SELECT s.name,js.excerpt,js.evidence_field FROM job_skill js JOIN skill s USING(skill_id) WHERE job_id=? ORDER BY s.name',(job,))
    item['pay']=rows(db,'SELECT label,minimum,maximum,currency,period,comparable,excerpt FROM pay_option WHERE job_id=? ORDER BY position',(job,))
    item['labels']=rows(db,'SELECT kind,value FROM job_label WHERE job_id=? ORDER BY kind,value',(job,))
    return item


def employers(db,p):
    page = page_number(p)
    q = p.get('q','').strip()[:200]
    args = dict(q=q,limit=PAGE,offset=(page-1)*PAGE)
    where = ' WHERE instr(lower(e.name),lower(:q))>0' if q else ''
    total = db.execute('SELECT count(*) FROM employer e'+where,args).fetchone()[0]
    items = rows(db,"""SELECT e.employer_id,e.name,d.title,d.entry_url,d.fetch_url,count(*) AS posts,
        count(j.vacancy_count) AS known,sum(j.vacancy_count) AS vacancies FROM employer e
        JOIN source_document d USING(document_id) JOIN job_posting j USING(employer_id)"""+where+"""
        GROUP BY e.employer_id ORDER BY posts DESC,e.employer_id LIMIT :limit OFFSET :offset""",args)
    return dict(total=total,page=page,page_size=PAGE,items=items)


def key(token):
    if not isinstance(token,str) or len(token)!=43:
        raise LookupError('Match history entry not found.')
    return hashlib.sha256(token.encode()).hexdigest()


def create_run(db,p):
    skills, education, years = p.get('skills'), p.get('education') or None,p.get('years')
    if not isinstance(skills,list) or not skills or len(skills)>50 or not all(isinstance(x,str) for x in skills):
        raise ValueError('Select at least one skill.')
    vocab=dict(db.execute('SELECT name,skill_id FROM skill'))
    if any(s not in vocab for s in skills):
        raise ValueError('Choose a skill from the list.')
    if education and not db.execute('SELECT 1 FROM education_level WHERE name=?',(education,)).fetchone():
        raise ValueError('Choose a listed education level.')
    if years is not None and (type(years) is not int or not 0<=years<=80):
        raise ValueError('Enter a whole number from 0 to 80 for work experience.')
    token = secrets.token_urlsafe(32)
    digest, stamp = key(token),now()
    with db:
        rid=db.execute('INSERT INTO resume(education,general_years) VALUES(?,?)',(education,years)).lastrowid
        db.executemany('INSERT INTO resume_skill VALUES(?,?)',[(rid,vocab[s]) for s in set(skills)])
        db.execute('INSERT INTO match_run VALUES(?,?,?)',(digest,rid,stamp))
        db.execute('INSERT INTO match_item SELECT :key, hits.job_id FROM ('+MATCH+') hits',
                   dict(key=digest,resume=rid,as_of=stamp))
    return dict(token=token)


def matches(db, token, p):
    digest = key(token)
    run=db.execute('SELECT * FROM match_run JOIN resume USING(resume_id) WHERE run_key=?',(digest,)).fetchone()
    if not run:
        raise LookupError('Match history entry not found.')
    page = page_number(p)
    skills=[r[0] for r in db.execute('SELECT name FROM resume_skill JOIN skill USING(skill_id) WHERE resume_id=? ORDER BY name',(run['resume_id'],))]
    total=db.execute('SELECT count(*) FROM match_item WHERE run_key=?',(digest,)).fetchone()[0]
    selected=rows(db,"""SELECT m.job_id,count(*) AS score,f.verdict,f.note FROM match_item m
       JOIN job_skill js USING(job_id) JOIN resume_skill rs ON rs.skill_id=js.skill_id AND rs.resume_id=?
       LEFT JOIN feedback f ON f.run_key=m.run_key AND f.job_id=m.job_id WHERE m.run_key=?
       GROUP BY m.job_id ORDER BY score DESC,m.job_id LIMIT ? OFFSET ?""",(run['resume_id'],digest,PAGE,(page-1)*PAGE))
    ids=[r['job_id'] for r in selected]
    cards=card_rows(db,ids,run['matched_at'])
    evidence={}
    if ids:
        marks=','.join('?' for _ in ids)
        for r in rows(db,f"""SELECT js.job_id,s.name,js.evidence_field,js.excerpt FROM resume_skill rs
            JOIN job_skill js USING(skill_id) JOIN skill s USING(skill_id)
            WHERE rs.resume_id=? AND js.job_id IN ({marks}) ORDER BY s.name""",[run['resume_id']]+ids):
            evidence.setdefault(r['job_id'],[]).append(r)
    for card,r in zip(cards,selected):
        card.update(r,evidence=evidence[card['job_id']])
    return dict(total=total,page=page,page_size=PAGE,items=cards,skills=skills,education=run['education'],years=run['general_years'],created=run['matched_at'])


def feedback(db,token,p):
    digest=key(token)
    if p.get('verdict') not in ('合适','不合适') or not isinstance(p.get('note',''),str) or len(p.get('note',''))>500:
        raise ValueError('Choose a rating and keep the comment within 500 characters.')
    with db:
        if not db.execute('SELECT 1 FROM match_item WHERE run_key=? AND job_id=?',(digest,p.get('job_id'))).fetchone():
            raise LookupError('This job is not part of this match.')
        db.execute("""INSERT INTO feedback VALUES(?,?,?,?) ON CONFLICT(run_key,job_id)
            DO UPDATE SET verdict=excluded.verdict,note=excluded.note""",(digest,p['job_id'],p['verdict'],p.get('note','')))
    return dict(saved=True)


def forget(db,token):
    with db:
        deleted=db.execute('DELETE FROM resume WHERE resume_id=(SELECT resume_id FROM match_run WHERE run_key=?)',(key(token),))
        if not deleted.rowcount:
            raise LookupError('Match history entry not found.')
    return dict(deleted=True)
