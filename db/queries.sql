-- 1 城市搜索。严格模式 include_affiliation=0，宽松模式=1。实际工作地优先，含全国或按项目分配的记录不会被重标为属地明确。include_history=1 可浏览历史。
WITH hits(job_id,priority) AS (
 SELECT jc.job_id,0 FROM city c JOIN job_city jc USING(city_id) WHERE c.name=:city
 UNION ALL
 SELECT j.job_id,1 FROM city c JOIN job j ON j.affiliation_id=c.city_id
 WHERE :include_affiliation=1 AND c.name=:city AND j.work_location_raw IS NULL
 AND NOT EXISTS(SELECT 1 FROM job_city w WHERE w.job_id=j.job_id)
)
SELECT v.*,CASE WHEN v.posting_status='已取消' THEN '已取消'
 WHEN v.closes_at<:as_of THEN '已过所列截止日' ELSE v.posting_status END AS status_at_query,
 CASE h.priority WHEN 0 THEN '实际工作地' ELSE '岗位归属地，工作地点未注明' END AS location_basis
FROM hits h JOIN job_card v USING(job_id)
WHERE :include_history=1 OR (v.posting_status='招聘状态未核实' AND (v.closes_at IS NULL OR v.closes_at>=:as_of))
ORDER BY h.priority,v.job_id LIMIT :limit OFFSET :offset;

-- 2 简历匹配，分数表示命中的词典技能数。未提供的简历条件不作排除，只有可比的一般经验和教育门槛可以硬过滤。
WITH hits AS (
 SELECT js.job_id,COUNT(*) AS matched_skills FROM resume_skill rs
 JOIN job_skill js USING(skill_id) WHERE rs.resume_id=:resume_id GROUP BY js.job_id
)
SELECT v.*,h.matched_skills,j.education_raw,j.experience_raw,j.major_raw
FROM hits h JOIN job j USING(job_id) JOIN job_card v USING(job_id)
JOIN resume r ON r.resume_id=:resume_id
LEFT JOIN education_level need ON need.name=j.education_floor LEFT JOIN education_level have ON have.name=r.education
WHERE v.posting_status='招聘状态未核实' AND (v.closes_at IS NULL OR v.closes_at>=:as_of)
AND (have.rank IS NULL OR need.rank IS NULL OR have.rank>=need.rank)
AND (r.general_years IS NULL OR j.experience_floor IS NULL OR r.general_years>=j.experience_floor)
ORDER BY h.matched_skills DESC,j.job_id LIMIT :limit;

-- 3 同币种、同周期、同方案语境，按确定的最低薪资检索；每个岗位只显示一次。
WITH ranked AS (
 SELECT job_id,MIN(minimum) AS salary_floor FROM pay_option
 WHERE comparable=1 AND currency=:currency AND period=:period AND label=:label
 GROUP BY job_id HAVING MIN(minimum)>=:floor
)
SELECT v.*,p.salary_floor FROM ranked p JOIN job_card v USING(job_id)
WHERE v.posting_status='招聘状态未核实' AND (v.closes_at IS NULL OR v.closes_at>=:as_of)
ORDER BY p.salary_floor DESC,v.job_id LIMIT :limit;

-- 4 展示简历实际命中的原文。
SELECT s.name,js.evidence_field,js.excerpt FROM job_skill js JOIN skill s USING(skill_id)
JOIN resume_skill rs USING(skill_id) WHERE js.job_id=:job_id AND rs.resume_id=:resume_id ORDER BY s.name;

-- 5 岗位详情的全部来源、原表定位与原文。
SELECT s.role,s.locator,d.title,d.media_type,d.entry_url,d.fetch_url,s.raw_json
FROM job_source s JOIN source_document d USING(document_id) WHERE s.job_id=:job_id
ORDER BY (s.role='岗位原记录') DESC,s.source_record_id;

-- 6 按原文件内有依据的用人单位统计，同时展示宿主来源。
SELECT e.name,d.title,COUNT(*) AS posts,COUNT(j.vacancy_count) AS known_counts,SUM(j.vacancy_count) AS known_vacancies
FROM job j JOIN employer e USING(employer_id) JOIN source_document d ON d.document_id=e.document_id
GROUP BY e.employer_id,e.name,d.title ORDER BY posts DESC,e.employer_id LIMIT :limit;
