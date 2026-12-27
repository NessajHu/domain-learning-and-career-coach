# 辅助脚本

这些脚本属于同一个 skill 的确定性辅助层。它们检查文件、生成候选和查询队列，不替 Agent 做教学判断，也不把脚本输出当成用户能力证明。

## 初始化工作区

~~~powershell
python scripts/init_workspace.py <workspace> --domain "AI 应用开发" --role "AI 应用工程师" --level "初级"
~~~

已有文件默认保留。需要覆盖模板时才使用 --force。

## 校验进度

~~~powershell
python scripts/validate_progress.py <workspace>
python scripts/validate_progress.py <workspace> --json
~~~

发现错误时退出码为 1。警告不会单独导致失败。

## 选择下一节点

~~~powershell
python scripts/choose_next_node.py <workspace>
python -B -X utf8 scripts/choose_next_node.py <workspace> --minutes 20 --limit 3 --json
~~~

在 skill 目录运行。脚本只读工作区。省略 --minutes 时使用 progress.md 的 default_session_minutes，留空就按时间未知处理。每周总时长单独用于课程规划。--today YYYY-MM-DD 可回放指定日期。

#### 数据约定

- domain-map.md 的节点表末尾可追加「岗位权重」「预计分钟」「权重依据」。例如某次引用检查可填 5、10 和 JD-02。缺省按 3 和 15 分钟暂估。等级范围 0–6，前置节点需达到 3 级才解锁依赖项。第 3 级只支持带练，独立掌握还需要实际证据。
- learning-log.md 的队列表末尾可追加「node_id」「最近练习」。旧表按能力列精确匹配节点 ID 或唯一同名节点。日期建议 YYYY-MM-DD。每个 item_id 一行，最近结果、来源和备注随练习更新，原始记录另行追加。队列状态 paused 暂停该项，archived 移出复习队列。项目和面试的错误也由教练同步到这里。
- resume-draft.md 保存简历正文和事实台账。resume_status=draft 时允许有待补字段和候选事实。只有每条 claim 都关联 evidence-ledger.md 中状态为“已确认”的 evidence_id，才可以把 resume_status 改为 verified。
- 推荐读取目标工作区中的表。旧工作区可按需补列，给表头、分隔行和每条数据补齐同样数量的单元格。缺少日期时保留未通过的复查需求，近期加权只对日期明确的记录生效。

#### 如何决定下一步

1. 缺失、循环或未达标的前置依赖进入 blocked。超过时间的完整动作进入 deferred。全部超时时只建议一次小检查，完整任务仍待完成。
2. 优先到期复习，再安排最近 7 天内未修复的失败补练，再复查提示下完成、看过示范或较早失败的内容，最后安排普通学习。到期项先无提示检查。上次未通过且正式复测日在未来时只补讲补练。补讲后把最近结果改为「修复待复测」并保留复测日，日期到来前不做正式复测。若没有其他可学习节点，可以安排不计入掌握的巩固练习，不能提前生成独立通过证据。达到 4 级后仍可因到期或失败重新进入候选。
3. 各组起分依次为 300、200、100、0。逾期天数最多加 14，近期失败加 7 减距今天数。组内再按岗位权重每级加 10，距离 4 级每差一级加 4，上次练习距今天数最多加 14。当天刚练过的普通项减 15。同分按节点表顺序排。分值只表示调度先后，属于初始经验规则。
4. 教练读取 next_action 和首项的 reason、source、objective、previous_context 后组织这一轮教学。没有完整候选时退出码为 1，先看 next_action 和 warnings，区分建图、时间不足和前置阻塞。没有候选也要单独审查毕业条件。

## 覆盖审计

~~~powershell
python scripts/audit_coverage.py <workspace>
python scripts/audit_coverage.py <workspace> --json
~~~

## 检查岗位研究记录

~~~powershell
python scripts/validate_job_search.py <workspace>
python scripts/validate_job_search.py <workspace> --json
~~~

这个检查只验证岗位来源、日期、状态、JD 来源类型和能力映射字段是否可追溯。它不会替 Agent 判断岗位是否适合投递，也不会把缺少证据的岗位自动判为匹配。

## 采集一条 JD

~~~powershell
python scripts/collect_jd.py <workspace> --job-id job-001 --company "公司" --role "AI 应用工程师" --level "初级" --region "上海" --url https://example.com/job
python scripts/collect_jd.py <workspace> --job-id job-002 --company "公司" --role "AI 应用工程师" --text-file .\jd.txt
~~~

脚本会保存来源快照到 sources/，并把来源 URL 或本地文件路径、抓取日期和岗位记录写入 job-search.md。它不会自动把 JD 要求映射成用户能力，也不会自动触发投递。

## 汇总求职门禁

~~~powershell
python scripts/check_gates.py <workspace>
python scripts/check_gates.py <workspace> --json
~~~

只有六项门禁都有证据、简历状态为 verified、并且至少有一条带来源和日期的开放岗位记录时，ready_for_applications 才会为 true。

## 运行全链路冒烟测试

~~~powershell
python scripts/smoke_test.py .\work
~~~

冒烟测试会在临时工作区中回放基线、失败补练、前置解锁、证据登记、verified 简历、JD 采集和求职门禁。它使用合成数据，不产生真实项目或投递证据。

覆盖矩阵中有未填字段或状态不是“已覆盖”时退出码为 1。

## 查询复习

~~~powershell
python scripts/schedule_review.py <workspace>
python scripts/schedule_review.py <workspace> --days 14 --json
~~~

这个脚本只查询 learning-log.md 中的下次复习日期，不会自动修改用户记录。

