# JobMatch · 全国公开招聘岗位工作台

> **Source code repository:** https://github.com/zyu81065-lgtm/JobMatch
> **Demonstration video:** video link pending

## English summary

**What it is.** JobMatch is a local, single-user web application that turns 207 heterogeneous Chinese
public-recruitment announcements into one searchable database of 66,349 postings (snapshot 28 November 2026).
Every displayed value keeps its evidence: the announcement entry page, the parsed file, the row locator
inside that file and the file's SHA-256.

**Structure.**

```
app.py            HTTP server and /api routes (Python standard library only)
service.py        SQL for search, detail, employers, matching, feedback and forgetting a resume
resumes.py        TXT / DOCX / PDF text extraction and dictionary-based suggestions
db/schema.sql     18 tables, 3 views, keys, CHECK constraints and indexes
db/rebuild.py     import script: 38-column CSV -> database, with validation
db/queries.sql    the six business queries
web/              HTML, CSS and vanilla JavaScript front end
tests/            smoke tests and the query benchmark
docs/             design notes, field dictionary, source list, recorded results
examples/         fictional sample resume used in the demonstration
vendor/           pypdf and typing_extensions wheels, so nothing is installed at run time
```

**Dependencies.** Python 3.9 or later with a SQLite build that supports JSON functions and window functions
(verified on Python 3.9.6 and SQLite 3.51.0). No third-party packages are needed: `pypdf` (BSD-3-Clause) and
`typing_extensions` (PSF-2.0) ship as wheels under `vendor/` and are added to `sys.path` at run time.

**How to run.** Unpack the folder, then

```sh
python3 app.py --open        # Windows: py -3 app.py --open
```

and open http://127.0.0.1:8765. `start.command` (macOS) and `start.bat` (Windows) do the same. Tests:
`python3 tests/smoke.py` and `python3 tests/evaluate.py`.

**Data.** `data/jobs.csv` (38 columns, one row per posting) and `data/jobmatch.sqlite3` are attached to the
release `v1.0-snapshot-2026-11-28`; see the section below.

## 数据文件（不在仓库里）

`data/` 目录体积过大，不进入版本库，请从本仓库的 **Releases** 页面下载后放到仓库根目录：

| 文件 | 大小 | 放置路径 |
|---|---|---|
| `jobs.csv` | 约 170 MB | `data/jobs.csv` |
| `jobmatch.sqlite3` | 约 164 MB | `data/jobmatch.sqlite3` |

下载地址：https://github.com/zyu81065-lgtm/JobMatch/releases/tag/v1.0-snapshot-2026-11-28

`jobs.csv` 是 38 列业务大表，`jobmatch.sqlite3` 是由它重建出的数据库（`python3 db/rebuild.py data/jobs.csv <new-db>`）。
若只需要浏览，下载 `jobmatch.sqlite3` 即可；若要验证重建，两个都下载。

解压整个目录后，在自己的电脑上浏览 66,349 条公开招聘记录、筛选待遇、上传简历、查看匹配证据、评价推荐及核对公告。包含 2026-11-28 快照的完整数据库和可重建它的 38 列业务大表。联网仅用于打开外部来源网页。

## 启动

需要 Python 3.9 或以上，随 Python 的 SQLite 需要支持 JSON 函数和窗口函数。已在 Python 3.9.6、SQLite 3.51.0 和 Chrome 上验证。无需安装 SQLite 命令行、Node、MySQL、模型或 pip 包。

1. 将压缩包**完整解压**到普通可写目录。
2. macOS 可双击 `start.command`，Windows 可双击 `start.bat`。也可以在解压得到的 `JobMatch-Team` 目录打开终端，运行下方命令。
3. 浏览器打开 **http://127.0.0.1:8765**。关闭服务时在终端按 Ctrl+C。端口被占用时，可在命令末尾加 `--port 8766`。

```sh
python3 app.py --open
```

Windows 终端可使用 `py -3 app.py --open`。解压工具未保留 macOS 的执行权限时，直接使用上述终端命令。本地运行和测试都使用随包数据；给组员分发时请使用原始 ZIP，以免包含演示时新增的简历记录。浏览器回看凭证只保存在当前浏览器的同一地址和端口；删除本次记录会同步清除数据库中的简历、推荐和反馈。

## 可以演示什么

| 入口 | 操作 | 可核对的业务结果 |
|---|---|---|
| 岗位检索 | Work city 选 Dalian 并查询；再勾选 “Also include jobs listed under Dalian with no stated work location” 并再次查询 | 快照下从 36 岗扩至 2,904 岗，扩大范围的卡片标注纳入依据。来源城市独立筛选，可与工作城市同时使用。 |
| 岗位检索 → 按薪资筛选 | 重置条件。选 HKD / month / Standard pay，最低金额填 10000 | 在快照时点为 41 岗；应用按当前北京时间排除已知截止岗位。可按岗位名称搜索，单位或部门可另行筛选，也可附加学历和一般工作年限约束。 |
| 岗位详情 | 点击职位名，展开来源与修订、查看原始记录 | 展示单位、工资、人数、职责、要求、技能证据和原始定位。数据提供网页入口时显示入口链接，有原件地址时可直接打开。 |
| 简历匹配 | 上传 `examples/sample.txt` 或点击 “Try a sample”；检查技能、学历和年限，再生成推荐 | 按真实岗位中命中的不同技能数排名；同分按岗位 ID 排序。展开命中项可读来源字段及原句。可以上传 TXT、DOCX、文本 PDF，也可直接填技能。 |
| 推荐反馈与历史 | 对一条推荐选择 “Good fit” 或 “Poor fit”，写备注、保存并刷新；切换记录或删除 | 同一推荐的再次反馈更新原评价。匹配结果属于本次确认的简历；删除可级联清理整次记录。 |
| 用人单位 | 查找单位，打开单位条目 | 汇总来源文件内确认的单位、岗位和有确数的名额。点击单位可查看参与汇总的全部岗位，含历史记录。 |

上传上限 3 MiB，文本 PDF 上限 30 页，扫描图片和旧版 .doc 可转成文本后粘贴。识别结果供用户修正，原始文件和全文不写入数据库。词典覆盖 12 项技能，1,230 个岗位有该词典的证据；其余岗位仍可浏览。匹配分表示命中技能数。全库 4,609 岗有薪资文字，其中 81 岗的 88 个方案可作同口径数值比较。历史数据的“招聘状态未核实”表示来源没有明确取消或已过截止的证据。外部网站可用性取决于发布方。

## 项目结构

| 路径 | 内容 |
|---|---|
| `app.py`、`service.py`、`resumes.py` | 本地 HTTP 接口、关系查询及事务、文件提取和词典识别 |
| `web/` | 岗位、匹配及用人单位界面，原生 HTML / CSS / JavaScript |
| `data/jobmatch.sqlite3`、`data/jobs.csv` | 已建正式库与唯一岗位数据输入 |
| `db/schema.sql`、`db/rebuild.py` | 完整 DDL、词典、一次事务导入、完整性验收和发布 |
| `db/queries.sql` | 六类业务的可读参数化参考 SQL。应用的组合筛选、匹配历史及反馈实现见 service.py |
| `docs/design.md`、`docs/er.mmd` | 三层架构、ER 图、各关系的键和函数依赖、课程知识与实验路线 |
| `docs/fields.csv`、`docs/sources.csv` | 38 列业务输入字典及完整来源文档索引（207 个版本） |
| `docs/evaluation.json`、`docs/baseline.json` | 正式库实测索引/事务结果，以及新库与项目旧基线的逐行业务等价验收 |
| `vendor/` | 离线使用的 pypdf 和 typing_extensions 纯 Python wheel，含上游许可 |
| `tests/`、`examples/` | HTTP 端到端测试、查询计划实验和虚构示例简历 |

## 重建与验证

在项目根目录执行。重建指定新的输出文件名，已有输出文件会被保护。验证脚本不向交付的数据库写入简历。

```sh
python3 db/rebuild.py data/jobs.csv data/rebuilt.sqlite3
python3 app.py --database data/rebuilt.sqlite3 --port 8766
```

```sh
python3 tests/smoke.py
python3 tests/evaluate.py
```

`smoke.py` 复制数据库后启动随机本地端口，测试岗位、来源、单位钻取、三种文件解析、匹配读写和删除。`evaluate.py` 对只读快照检查外键、原始来源和索引计划，并在独立内存库验证失败回滚。运行时间随设备变化。
