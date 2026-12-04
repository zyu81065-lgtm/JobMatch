PRAGMA foreign_keys = ON;
BEGIN;
-- 本次数据发布日；快照状态与查询时刻分开，避免隔日重建改变历史结果。
CREATE TABLE dataset_snapshot(singleton INTEGER PRIMARY KEY CHECK(singleton=1), as_of_date TEXT NOT NULL);
INSERT INTO dataset_snapshot VALUES(1,'2026-11-28');
CREATE TABLE source_document(
 document_id INTEGER PRIMARY KEY, source_file TEXT NOT NULL, fetch_url TEXT NOT NULL,
 entry_url TEXT, sha256 TEXT NOT NULL CHECK(length(sha256)=64), title TEXT NOT NULL,
 media_type TEXT NOT NULL, UNIQUE(source_file,fetch_url,sha256)
);
-- 一份来源文档内被明确标为用人单位的名称；未核对跨来源法定实体前不合并。
CREATE TABLE employer(
 employer_id INTEGER PRIMARY KEY, document_id INTEGER NOT NULL REFERENCES source_document,
 name TEXT NOT NULL, UNIQUE(document_id,name)
);
CREATE TABLE city(city_id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE education_level(name TEXT PRIMARY KEY NOT NULL, rank INTEGER NOT NULL UNIQUE) WITHOUT ROWID;
CREATE TABLE job_posting(
 job_id TEXT PRIMARY KEY NOT NULL, source_city_id INTEGER NOT NULL REFERENCES city,
 source_job_code TEXT, employer_id INTEGER REFERENCES employer, source_employer_label TEXT, recruitment_group TEXT, department TEXT,
 job_title_original_variant TEXT, job_title_std TEXT NOT NULL, job_grade TEXT, recruitment_type TEXT,
 vacancy_count INTEGER CHECK(vacancy_count>=0), vacancy_min INTEGER, vacancy_max INTEGER, vacancy_note TEXT,
 work_location_raw TEXT, affiliation_id INTEGER REFERENCES city,
 benefits_raw TEXT, duties_raw TEXT, requirements_raw TEXT,
 education_raw TEXT, education_floor TEXT REFERENCES education_level, major_raw TEXT, experience_raw TEXT,
 experience_min_years INTEGER CHECK(experience_min_years>=0), experience_kind TEXT NOT NULL,
 use_experience_floor INTEGER NOT NULL CHECK(use_experience_floor IN (0,1)), working_hours_raw TEXT,
 published_at TEXT, deadline TEXT, deadline_time TEXT, open_deadline INTEGER NOT NULL CHECK(open_deadline IN (0,1)),
 cancelled INTEGER NOT NULL CHECK(cancelled IN (0,1)),
 CHECK ((employer_id IS NOT NULL)+(source_employer_label IS NOT NULL)+(recruitment_group IS NOT NULL)<=1),
 CHECK (job_title_original_variant IS NULL OR job_title_original_variant<>job_title_std),
 CHECK (vacancy_note IS NULL OR vacancy_note IN ('若干','按需','不限','待核')),
 CHECK ((vacancy_count IS NOT NULL)+(vacancy_min IS NOT NULL)+(vacancy_note IS NOT NULL)<=1),
 CHECK ((vacancy_min IS NULL)=(vacancy_max IS NULL)),
 CHECK (vacancy_min>=0 AND vacancy_max>=vacancy_min),
 CHECK (cancelled=0 OR vacancy_count IS 0),
 CHECK (deadline_time IS NULL OR deadline IS NOT NULL),
 CHECK (open_deadline=0 OR deadline IS NULL),
 CHECK (vacancy_count IS NULL OR typeof(vacancy_count)='integer'),
 CHECK (vacancy_min IS NULL OR (typeof(vacancy_min)='integer' AND typeof(vacancy_max)='integer')),
 CHECK (experience_min_years IS NULL OR typeof(experience_min_years)='integer'),
 CHECK (use_experience_floor=0 OR (experience_min_years IS NOT NULL AND experience_kind='一般年限'))
);
CREATE TABLE job_city(
 job_id TEXT NOT NULL REFERENCES job_posting ON DELETE CASCADE, city_id INTEGER NOT NULL REFERENCES city,
 PRIMARY KEY(job_id,city_id)
) WITHOUT ROWID;
-- 省份、区县和用工形式为来源标签；多地原文未明确对应时，不推断上下级配对。
CREATE TABLE job_label(
 job_id TEXT NOT NULL REFERENCES job_posting ON DELETE CASCADE, kind TEXT NOT NULL CHECK(kind IN ('省份','区县','用工形式')),
 value TEXT NOT NULL, PRIMARY KEY(job_id,kind,value)
) WITHOUT ROWID;
CREATE TABLE job_source(
 source_record_id TEXT PRIMARY KEY NOT NULL, job_id TEXT NOT NULL REFERENCES job_posting ON DELETE CASCADE,
 document_id INTEGER NOT NULL REFERENCES source_document, locator TEXT NOT NULL,
 role TEXT NOT NULL, raw_json TEXT NOT NULL CHECK(json_valid(raw_json))
);
CREATE UNIQUE INDEX one_original ON job_source(job_id) WHERE role='岗位原记录';
CREATE INDEX sources_for_job ON job_source(job_id,role);
CREATE TABLE pay_option(
 job_id TEXT NOT NULL REFERENCES job_posting ON DELETE CASCADE, position INTEGER NOT NULL CHECK(position>0),
 label TEXT NOT NULL, excerpt TEXT NOT NULL, minimum REAL, maximum REAL, currency TEXT, period TEXT,
 comparable INTEGER NOT NULL CHECK(comparable IN (0,1)),
 CHECK(minimum IS NULL OR typeof(minimum)='real'),
 CHECK(maximum IS NULL OR typeof(maximum)='real'),
 CHECK(minimum>=0 AND maximum>=minimum),
 CHECK(comparable=0 OR (minimum IS NOT NULL AND maximum IS NOT NULL AND currency IS NOT NULL AND period IS NOT NULL AND minimum>0)),
 PRIMARY KEY(job_id,position)
) WITHOUT ROWID;
CREATE TABLE skill(skill_id INTEGER PRIMARY KEY,name TEXT NOT NULL UNIQUE);
CREATE TABLE job_skill(
 job_id TEXT NOT NULL REFERENCES job_posting ON DELETE CASCADE,skill_id INTEGER NOT NULL REFERENCES skill,
 evidence_field TEXT NOT NULL,excerpt TEXT NOT NULL,PRIMARY KEY(job_id,skill_id)
) WITHOUT ROWID;
CREATE TABLE resume(resume_id INTEGER PRIMARY KEY,education TEXT REFERENCES education_level,
 general_years INTEGER CHECK(general_years>=0));
CREATE TABLE resume_skill(resume_id INTEGER NOT NULL REFERENCES resume ON DELETE CASCADE,
 skill_id INTEGER NOT NULL REFERENCES skill, PRIMARY KEY(resume_id,skill_id)) WITHOUT ROWID;

CREATE INDEX actual_city_lookup ON job_city(city_id,job_id);
CREATE INDEX affiliation_lookup ON job_posting(affiliation_id,job_id) WHERE work_location_raw IS NULL;
CREATE INDEX source_city_lookup ON job_posting(source_city_id,job_id);
CREATE INDEX comparable_pay ON pay_option(currency,period,label,minimum DESC,job_id) WHERE comparable=1;
CREATE INDEX skill_lookup ON job_skill(skill_id,job_id);
CREATE INDEX employer_lookup ON job_posting(employer_id) WHERE employer_id IS NOT NULL;
CREATE TABLE job_pay_context(
 job_id TEXT PRIMARY KEY NOT NULL REFERENCES job_posting ON DELETE CASCADE,
 basis TEXT, display_override TEXT,
 CHECK (basis IS NOT NULL OR display_override IS NOT NULL)
) WITHOUT ROWID;

CREATE VIEW job AS
 SELECT j.*,
 CASE WHEN vacancy_count IS NOT NULL THEN '定数' WHEN vacancy_min IS NOT NULL THEN '区间'
      ELSE coalesce(vacancy_note,'未注明') END AS vacancy_kind,
 CASE WHEN use_experience_floor=1 THEN experience_min_years END AS experience_floor,
 CASE WHEN deadline IS NOT NULL THEN '指定截止日' WHEN open_deadline=1 THEN '无固定截止' ELSE '未注明' END AS deadline_kind,
 CASE WHEN cancelled=1 THEN '已取消' WHEN deadline < (SELECT as_of_date FROM dataset_snapshot WHERE singleton=1)
      THEN '已过所列截止日' ELSE '招聘状态未核实' END AS posting_status
 FROM job_posting j;

CREATE VIEW job_card AS
 SELECT j.job_id,j.job_title_std,coalesce(j.job_title_original_variant,j.job_title_std) AS job_title_raw,j.job_grade,j.department,e.name AS employer,
 j.recruitment_group,j.source_employer_label,
 j.work_location_raw, a.name AS affiliation_city,b.name AS source_city,coalesce(pc.display_override,first_pay.excerpt) AS salary_raw,j.deadline,j.deadline_time,j.posting_status,
 CASE WHEN j.deadline IS NULL THEN NULL ELSE j.deadline || ' ' || COALESCE(j.deadline_time,'23:59:59') END AS closes_at,
 d.entry_url AS source_entry_url,d.fetch_url AS source_url,s.locator AS source_locator
 FROM job j JOIN city b ON b.city_id=j.source_city_id
 LEFT JOIN job_pay_context pc ON pc.job_id=j.job_id
 LEFT JOIN pay_option first_pay ON first_pay.job_id=j.job_id AND first_pay.position=1 LEFT JOIN employer e USING(employer_id)
 LEFT JOIN city a ON a.city_id=j.affiliation_id JOIN job_source s ON s.job_id=j.job_id AND s.role='岗位原记录'
 JOIN source_document d ON d.document_id=s.document_id;
-- 一行一个可浏览岗位。数值薪资筛选、硬性资格匹配与原件详情继续使用各自的关联表。
CREATE VIEW job_listing AS
SELECT j.job_id, j.job_title_std AS title,
       CASE WHEN c.employer IS NOT NULL THEN c.employer
            WHEN c.recruitment_group IS NOT NULL THEN '招录分组：' || c.recruitment_group
            WHEN c.source_employer_label IS NOT NULL THEN '来源单位栏：' || c.source_employer_label
       END AS employer,
       j.department, j.job_grade, j.recruitment_type,
       (SELECT group_concat(name,'、') FROM (
           SELECT city.name FROM job_city jc JOIN city USING(city_id)
           WHERE jc.job_id=j.job_id ORDER BY city.name
       )) AS work_city,
       c.affiliation_city, j.work_location_raw AS work_location, c.source_city,
       c.salary_raw AS salary, j.benefits_raw AS benefits,
       CASE j.vacancy_kind WHEN '定数' THEN CAST(j.vacancy_count AS TEXT)
            WHEN '区间' THEN j.vacancy_min || '–' || j.vacancy_max
            WHEN '未注明' THEN NULL ELSE j.vacancy_kind END AS vacancies,
       j.duties_raw AS duties,
       NULLIF(trim(
           coalesce(j.requirements_raw,'')
           || CASE WHEN j.education_raw IS NOT NULL AND instr(coalesce(j.requirements_raw,''),j.education_raw)=0
                   THEN char(10)||j.education_raw ELSE '' END
           || CASE WHEN j.major_raw IS NOT NULL AND instr(coalesce(j.requirements_raw,''),j.major_raw)=0
                   THEN char(10)||j.major_raw ELSE '' END
           || CASE WHEN j.experience_raw IS NOT NULL AND instr(coalesce(j.requirements_raw,''),j.experience_raw)=0
                   THEN char(10)||j.experience_raw ELSE '' END
,
           char(10)), '') AS requirements,
       j.published_at,
       CASE WHEN j.deadline IS NOT NULL THEN j.deadline||coalesce(' '||j.deadline_time,'')
            WHEN j.deadline_kind='无固定截止' THEN j.deadline_kind END AS deadline,
       j.posting_status, c.source_url, c.source_entry_url, c.source_locator
FROM job j JOIN job_card c ON c.job_id=j.job_id;

-- 应用的技能词典与学历顺序；不包含岗位或简历记录。
INSERT INTO skill(skill_id,name) VALUES (1,'SQL'),(2,'Python'),(3,'Excel'),(4,'AutoCAD'),(5,'Java'),(6,'财务分析'),(7,'数据分析'),(8,'项目管理'),(9,'机械制图'),(10,'公文写作'),(11,'平面设计'),(12,'视频剪辑');
INSERT INTO education_level(name,rank) VALUES ('小学',0),('初中',1),('高中',2),('大专',3),('本科',4),('硕士',5),('博士',6);
COMMIT;

BEGIN;
-- One immutable, confirmed resume per run. Only the digest of its private access key is persisted.
CREATE TABLE match_run (
    run_key TEXT PRIMARY KEY NOT NULL CHECK(length(run_key)=64),
    resume_id INTEGER NOT NULL UNIQUE REFERENCES resume ON DELETE CASCADE,
    matched_at TEXT NOT NULL
) WITHOUT ROWID;
CREATE TABLE match_item (
    run_key TEXT NOT NULL REFERENCES match_run ON DELETE CASCADE,
    job_id TEXT NOT NULL REFERENCES job_posting,
    PRIMARY KEY(run_key,job_id)
) WITHOUT ROWID;
CREATE TABLE feedback (
    run_key TEXT NOT NULL, job_id TEXT NOT NULL,
    verdict TEXT NOT NULL CHECK(verdict IN ('合适','不合适')), note TEXT NOT NULL CHECK(length(note)<=500),
    PRIMARY KEY(run_key,job_id),
    FOREIGN KEY(run_key,job_id) REFERENCES match_item ON DELETE CASCADE
) WITHOUT ROWID;
CREATE INDEX latest_posts ON job_posting(published_at DESC,job_id);
COMMIT;
