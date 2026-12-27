# 进度文档说明

这套文件供单 Agent 持续记录一个领域的学习、实践、真实任务测试和求职进度。

## 文件职责

~~~text
progress.md          当前状态的唯一摘要和下一步
capability-map.md    能力地图、等级、证据和门禁
learning-log.md      学习会话、回讲、练习和复习记录
task-log.md          项目和真实环境任务的交付与评审记录
evidence-ledger.md   Master Profile、项目证据和可引用事实
job-search.md        JD、岗位匹配、投递漏斗和面试回流
resume-draft.md      简历草稿、事实台账和简历门禁
domain-map.md        岗位结果到知识点、任务和证据的完整链路
materials-registry.md 学习材料、来源、版本和适用等级
assessment-blueprint.md 考核层级、难度向量和通过条件
difficulty-policy.md 难度维度和自适应调节规则
coverage-audit.md   岗位要求、知识节点、材料、任务和门禁的覆盖审计
~~~

Agent 每次会话先读 progress.md，再按当前任务读取其他文件。原始记录只追加，不用新的总结覆盖。progress.md 可以更新，但必须保留指向原始记录的 ID 或文件路径。

## 使用规则

- 所有记录带日期和 record_id。
- 用户事实、外部来源、Agent 推断和未知项分开。
- “提示下完成”“看过示范”和“独立完成”分开记录。
- 任务评分必须附交付物、评审依据和不确定性。
- 复测使用新情境，不用同一道题覆盖失败记录。
- 简历内容只能引用 evidence-ledger.md 中状态为“已确认”的事实。
- 学习材料、考核任务和能力节点必须互相引用，不能出现孤立的课程章节或孤立的题目。
- 完备性只在明确的岗位、职级、地区和版本范围内判断，并保留未覆盖项。

## 建议目录

~~~text
domain-learning-and-career-coach/
├── progress.md
├── capability-map.md
├── learning-log.md
├── task-log.md
├── evidence-ledger.md
├── job-search.md
├── resume-draft.md
├── sessions/
├── tasks/
├── projects/
├── interviews/
└── sources/
~~~
