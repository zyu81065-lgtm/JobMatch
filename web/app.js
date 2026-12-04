"use strict";
const $ = id => document.getElementById(id);
const fmt = value => Number(value).toLocaleString("en-US");
const el = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
function action(label, handler, cls) {
  const b = el("button", label, cls);
  b.type = "button";
  b.addEventListener("click", () => safe(handler));
  return b;
}
function message(e) { $("global").textContent = e.message || String(e); }
async function safe(fn) {
  try { $("global").textContent = ""; await fn(); } catch (e) { message(e); }
}
async function api(path, options = {}) {
  const res = await fetch(path, options);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Request failed.");
  return data;
}
function json(method, data, token) {
  const headers = {"Content-Type":"application/json"};
  if (token) headers.Authorization = "Bearer " + token;
  return {method, headers, body: JSON.stringify(data)};
}
function options(select, values, blank) {
  select.replaceChildren();
  if (blank !== undefined) select.add(new Option(blank, ""));
  values.forEach(x => select.add(new Option(labelFor(x), x)));
}
function paragraph(text, cls) { return el("p", text, cls); }
function readable(text, limit) {
  const value = String(text || "").trim().replace(/\s+/g, " ");
  return value.length > limit ? value.slice(0, limit) + "…" : value;
}
function sourceLink(label, url) {
  try {
    const u = new URL(url);
    if (!["http:","https:"].includes(u.protocol)) return null;
    const a = el("a",label);
    a.href = u.href; a.target = "_blank"; a.rel = "noopener noreferrer";
    return a;
  } catch { return null; }
}
let meta, query = {}, orgQuery = "", employerName = "", token = "", activeTab = "";
let localRuns = [];
try { localRuns = JSON.parse(localStorage.getItem("jm.runs") || "[]"); } catch { localRuns = []; }
if (!Array.isArray(localRuns)) localRuns = [];
function saveHistory() { localStorage.setItem("jm.runs", JSON.stringify(localRuns)); }
const revision = {jobs:0, match:0, orgs:0, detail:0, parse:0};
function nav() {
  const tab = location.hash.slice(1);
  activeTab = ["match","orgs"].includes(tab) ? tab : "jobs";
  ["jobs","match","orgs"].forEach(id => { $(id).hidden = id !== activeTab; });
  document.querySelectorAll("nav a").forEach(a => {
    if (a.hash === "#" + activeTab) a.setAttribute("aria-current","page"); else a.removeAttribute("aria-current");
  });
  if (activeTab === "jobs") return listJobs();
  if (activeTab === "orgs") return listOrgs();
  return listMatches();
}
function pager(data, load) {
  const bar = el("div",undefined,"pager");
  const count = Math.max(1, Math.ceil(data.total / data.page_size));
  const prev = action("Previous", () => load(data.page-1));
  const next = action("Next", () => load(data.page+1));
  prev.disabled = data.page <= 1; next.disabled = data.page >= count;
  bar.append(prev, el("span",data.page+" / "+count,"meta"),next);
  return bar;
}
function jobCard(j) {
  const box = el("div",undefined,"panel");
  const head = el("div",undefined,"headrow");
  head.append(action(j.title || "Job details",() => showDetail(j.job_id),"jobtitle"));
  if (j.amount != null) {
    head.append(el("span","From "+fmt(j.amount)+" "+query.currency+" / "+labelFor(query.period),"pay"));
  } else if (j.salary) {
    head.append(el("span",readable(j.salary,45),"pay"));
  }
  box.append(head,paragraph(employerLabel(j.employer) || j.department || "Employer not listed"));
  const locationText = cityNames(j.work_city) || j.work_location;
  const attrs = [locationText ? "Work location · "+readable(locationText,64) : "Work location not stated",
                 "Source city · "+labelFor(j.source_city), j.published_at && "Posted "+j.published_at,
                 j.vacancies && "Openings · "+labelFor(j.vacancies)];
  box.append(paragraph(attrs.filter(Boolean).join("   |   "),"meta"));
  if (j.priority === 1) box.append(el("span","Listed under "+labelFor(j.affiliation_city)+" · work location unknown","pill"));
  if (j.status !== "招聘状态未核实") box.append(el("span",labelFor(j.status),"attention"));
  return box;
}
function sections(node,title,body) {
  if (!body) return;
  const section = el("section"); section.append(el("h3",title), paragraph(body,"snippet")); node.append(section);
}
async function showDetail(id) {
  const seq = ++revision.detail;
  const body = $("detail");
  body.replaceChildren(paragraph("Loading job details…"));
  if (!$("drawer").open) $("drawer").showModal();
  let j;
  try { j = await api("/api/job?"+new URLSearchParams({id})); }
  catch(e) { if(seq===revision.detail) body.replaceChildren(paragraph(e.message)); return; }
  if (seq !== revision.detail) return;
  body.replaceChildren(el("h2",j.title),paragraph(employerLabel(j.employer) || "Employer not listed"),paragraph(labelFor(j.posting_status)+" · "+j.job_id,"meta"));
  const facts = [
    ["Original title",j.job_title_raw!==j.title && j.job_title_raw], ["Department",j.department],
    ["Grade",j.job_grade], ["Recruitment category",labelFor(j.recruitment_type)], ["Work city",cityNames(j.work_city)],
    ["Location as posted",j.work_location], ["City listed for this job",labelFor(j.affiliation_city)],
    ["Source city",labelFor(j.source_city)], ["Openings",labelFor(j.vacancies)], ["Posted",j.published_at],
    ["Deadline",labelFor(j.deadline)], ["Working hours",j.working_hours_raw],
    ["Other details",j.labels.map(x=>labelFor(x.kind)+" · "+labelFor(x.value)).join(", ")]
  ];
  const basic=el("section"); basic.append(el("h3","Posting details"));
  for(const [label,value] of facts) if(value) basic.append(paragraph(label+" · "+value));
  body.append(basic);
  sections(body,"Pay as posted",j.salary || "Not stated in the posting"); sections(body,"Benefits",j.benefits);
  const comparable=j.pay.filter(p=>p.comparable);
  if(comparable.length) sections(body,"Comparable pay options",comparable.map(p=>labelFor(p.label)+" · "+fmt(p.minimum)+"–"+fmt(p.maximum)+" "+p.currency+" / "+labelFor(p.period)).join("\n"));
  sections(body,"Pay basis",labelFor(j.basis)); sections(body,"Responsibilities",j.duties || "Not stated in the posting");
  sections(body,"Requirements",j.requirements || "Not stated in the posting");
  if(j.skills.length) sections(body,"Skills and supporting text",j.skills.map(s=>labelFor(s.name)+" · "+labelFor(s.evidence_field)+"\n"+s.excerpt).join("\n\n"));
  const sources=el("section"); sources.append(el("h3","Sources and revisions"));
  if (j.source_job_code) sources.append(paragraph("Job code in the original posting · "+j.source_job_code,"meta"));
  for(const s of j.sources) {
    const d=el("div",undefined,"source"); d.append(el("strong",labelFor(s.role)+" · "+s.title),paragraph(s.locator,"meta"));
    for(const link of [sourceLink("Source page",s.entry_url),sourceLink("Open source file · "+labelFor(s.media_type),s.fetch_url)]) if(link)d.append(link);
    const raw=el("details"); raw.append(el("summary","View original record"));
    let content=s.raw_json; try { content=JSON.stringify(JSON.parse(content),null,2); } catch {}
    raw.append(el("pre",content)); d.append(raw); sources.append(d);
  }
  body.append(sources);
}
function renderResults(root, data, noun, row, load) {
  root.replaceChildren(paragraph(fmt(data.total)+" "+noun,"count"));
  if (!data.items.length) root.append(paragraph("No results. Try changing your filters.","empty"));
  data.items.forEach(j=>root.append(row(j)));
  if(data.total>data.page_size) root.append(pager(data,load));
}
async function listJobs(page=1) {
  const seq=++revision.jobs;
  const root=$("jobsList"); root.replaceChildren(paragraph("Searching jobs…","meta"));
  const data=await api("/api/jobs?"+new URLSearchParams({...query,page}));
  if(seq!==revision.jobs)return;
  $("employerChip").replaceChildren();
  if(query.employer_id) $("employerChip").append(action("Clear employer filter · "+employerName,()=>{delete query.employer_id;return listJobs();},"plain"));
  renderResults(root,data,"postings",jobCard,listJobs);
}
async function listOrgs(page=1) {
  const seq=++revision.orgs;
  const data=await api("/api/employers?"+new URLSearchParams({q:orgQuery,page}));
  if(seq!==revision.orgs)return;
  renderResults($("orgList"),data,"employer records",e=>{
    const n=el("div",undefined,"org");
    n.append(action(e.name,()=>{
      $("filters").reset(); $("filters").elements.history.checked=true;
      query={employer_id:e.employer_id,history:"1"}; employerName=e.name; location.hash="jobs";
    },"jobtitle"),paragraph(fmt(e.posts)+" postings · "+(e.known ? fmt(e.vacancies)+" openings across "+fmt(e.known)+" postings with an exact count" : "Exact vacancy count not stated")),
    paragraph(e.title,"meta"));
    const l=sourceLink("Open source document",e.entry_url || e.fetch_url); if(l)n.append(l);
    return n;
  },listOrgs);
}
function profile(data) {
  const selected=new Set(data.skills);
  document.querySelectorAll("#skillSet input").forEach(i=>i.checked=selected.has(i.value));
  $("edu").value=data.education||""; $("years").value=data.years??"";
}
async function parseInput(load) {
  const seq=++revision.parse;
  $("matchSubmit").disabled=true;
  $("parseStatus").textContent="Reading your resume…";
  try {
    const data=await load();
    if(seq!==revision.parse)return;
    profile(data);
    $("parseStatus").textContent=data.skills.length?"Skills found: "+data.skills.length+". Review your selections before matching.":"No listed skills found. Select your skills below.";
  } catch(e) {
    if(seq===revision.parse) $("parseStatus").textContent=e.message;
  } finally { if(seq===revision.parse)$("matchSubmit").disabled=false; }
}
function matchCard(j) {
  const box=jobCard(j);
  const reasons=el("details"); reasons.append(el("summary","Matched skills ("+j.score+") · "+j.evidence.map(x=>labelFor(x.name)).join(", ")));
  j.evidence.forEach(e=>reasons.append(paragraph(labelFor(e.name)+" · "+labelFor(e.evidence_field)+" — "+e.excerpt,"snippet")));
  box.append(reasons);
  const form=el("details"); form.append(el("summary",j.verdict?"Your feedback · "+labelFor(j.verdict):"Rate this match"));
  const verdict=el("select"); verdict.setAttribute("aria-label","Match rating"); options(verdict,["合适","不合适"],"Select a rating");verdict.value=j.verdict||"";
  const note=el("textarea"); note.setAttribute("aria-label","Feedback note"); note.placeholder="Optional comment (up to 500 characters)";note.maxLength=500;note.value=j.note||"";
  const ownToken=token;
  form.append(verdict,note,action("Save feedback",async()=>{
    await api("/api/feedback",json("PUT",{job_id:j.job_id,verdict:verdict.value,note:note.value},ownToken));
    form.firstChild.textContent="Feedback saved · "+labelFor(verdict.value); form.open=false;
  }));
  box.append(form);return box;
}
function updateRuns() {
  const select=$("runs"); select.replaceChildren();
  localRuns.forEach(h=>{
    // Older runs stored the original skill names after the date.
    const [date, skills] = h.label.split(" · ");
    const title = skills ? date+" · "+skills.split(/、|, /).map(labelFor).join(", ") : date;
    select.add(new Option(title,h.token));
  });
  select.value=token;
  $("historyLabel").hidden=!localRuns.length; $("forget").hidden=!token;
}
async function listMatches(page=1) {
  const seq=++revision.match;
  if(!token && localRuns.length)token=localRuns[0].token;
  updateRuns();
  if(!token) {
    $("matchList").replaceChildren(paragraph("Confirm your skills and select Find matches to see recommended jobs and the evidence for each match.","empty"));return;
  }
  const data=await api("/api/matches?page="+page,{headers:{Authorization:"Bearer "+token}});
  if(seq!==revision.match)return;
  renderResults($("matchList"),data,"matches",matchCard,listMatches);
  $("matchList").prepend(paragraph([data.created,...data.skills.map(labelFor),labelFor(data.education),data.years!=null?data.years+" years of experience":""].filter(Boolean).join(" · "),"meta"));
}
async function init() {
  meta=await api("/api/meta");
  $("scope").textContent=fmt(meta.jobs)+" postings from "+meta.source_cities.length+" source cities. Cancelled postings and past deadlines are hidden by default.";
  $("snapshot").textContent="Snapshot · "+meta.snapshot;
  const f=$("filters");
  const sortedCities = values => [...values].sort((a,b)=>labelFor(a).localeCompare(labelFor(b),"en"));
  function updateCityScope() {
    const city = labelFor(f.elements.city.value);
    $("cityScope").hidden = !city;
    f.elements.loose.disabled = !city;
    if (!city) f.elements.loose.checked = false;
    $("cityLabel").textContent = "Also include jobs listed under "+city+" with no stated work location";
    $("cityHelp").textContent = "By default, only jobs that name "+city+" as a work location are included.";
  }
  f.elements.city.addEventListener("change",updateCityScope);
  options(f.elements.city,sortedCities(meta.cities),"All work cities"); options(f.elements.source,sortedCities(meta.source_cities),"All source cities");
  updateCityScope();
  options(f.elements.education,meta.levels,"Unspecified");
  const pay=$("payType"); meta.pay.forEach((p,i)=>pay.add(new Option([p.currency,labelFor(p.period),labelFor(p.label)].join(" / "),i)));
  pay.value=String(meta.pay.findIndex(p=>p.currency==="HKD"&&p.period==="月"&&p.label==="常规薪资"));
  options($("edu"),meta.levels,"Unspecified");
  meta.skills.forEach(s=>{const l=el("label");const c=el("input");c.type="checkbox";c.value=s;l.append(c,document.createTextNode(labelFor(s)));$("skillSet").append(l);});
  f.onsubmit=e=>{e.preventDefault();safe(()=>{
    const selectedEmployer=query.employer_id;
    query=Object.fromEntries(new FormData(f));
    if(selectedEmployer)query.employer_id=selectedEmployer;
    if(query.floor!=="")Object.assign(query,meta.pay[Number(pay.value)]);
    return listJobs();
  });};
  f.onreset=()=>{query={}; queueMicrotask(()=>{updateCityScope();if(activeTab==="jobs")safe(()=>listJobs());});};
  $("orgForm").onsubmit=e=>{e.preventDefault();orgQuery=new FormData(e.target).get("q");safe(()=>listOrgs());};
  $("sample").onclick=()=>parseInput(async()=>{
    const r=await fetch("/sample.txt");$("resumeText").value=await r.text();
    return api("/api/text",json("POST",{text:$("resumeText").value}));
  });
  $("parseText").onclick=()=>parseInput(()=>api("/api/text",json("POST",{text:$("resumeText").value})));
  $("chooseFile").onclick=()=>$("file").click();
  $("file").onchange=e=>{
    const f=e.target.files[0]; if(!f)return;
    $("filename").textContent=" "+f.name;
    parseInput(()=>{if(f.size>3145728)throw new Error("File exceeds 3 MiB.");
      return api("/api/parse?format="+encodeURIComponent(f.name.split(".").pop()),{method:"POST",headers:{"Content-Type":"application/octet-stream"},body:f});
    });
  };
  $("profile").onsubmit=e=>{e.preventDefault();safe(async()=>{
    const b=$("matchSubmit");b.disabled=true;
    try{
      const skills=[...document.querySelectorAll("#skillSet input:checked")].map(n=>n.value);
      const data=await api("/api/matches",json("POST",{skills,education:$("edu").value,years:$("years").value===""?null:Number($("years").value)}));
      token=data.token;localRuns.unshift({token,label:new Date().toLocaleString("en-US")+" · "+skills.map(labelFor).join(", ")});saveHistory();await listMatches();
    }finally{b.disabled=false;}
  });};
  $("runs").onchange=e=>{token=e.target.value;safe(()=>listMatches());};
  $("forget").onclick=()=>safe(async()=>{
    if(!confirm("Delete this resume, its matches and all feedback?"))return;
    const old=token;
    await api("/api/matches",{method:"DELETE",headers:{Authorization:"Bearer "+old}});
    localRuns=localRuns.filter(h=>h.token!==old);saveHistory();token="";await listMatches();
  });
  $("close").onclick=()=>$("drawer").close();
  window.addEventListener("hashchange",()=>safe(nav));
  $("global").textContent="";
  await nav();
}
safe(init);
