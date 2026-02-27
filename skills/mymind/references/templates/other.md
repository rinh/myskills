# Other 文档模板

Other 类型用于不可被链接的文档，如章节笔记、会议纪要、复盘、TODO 等。

## 章节笔记模板

```markdown
---
type: other
title: {书名/课程名} - 第{章}章 {章标题}
tags: [{来源类型}, {主题}]
created: {YYYY-MM-DD}
updated: {YYYY-MM-DD}
---

# {书名} - 第{章}章 {章标题}

## 本章要点
- 要点1
- 要点2

## 详细内容
{笔记正文，引用概念和锚点，不要重复定义}

## 引用
- [[概念1]]
- [[锚点1]]
```

## 流程步骤模板

```markdown
---
type: other
title: {流程名} - Step{数字} {步骤名}
tags: [{流程类型}, {步骤}]
created: {YYYY-MM-DD}
updated: {YYYY-MM-DD}
---

# {流程名} - Step{数字} {步骤名}

## 目标
{本步骤要达成什么}

## 输入
- 输入1
- 输入2

## 方法
{具体操作步骤，可引用概念}

```mermaid
flowchart TD
    A[输入] --> B[处理]
    B --> C[输出]
```

## 输出
- 输出1
- 输出2

## 常见问题
- 问题及解决方案
```

## 复盘模板

```markdown
---
type: other
title: 复盘 - {日期} {主题}
tags: [review, {主题}]
created: {YYYY-MM-DD}
updated: {YYYY-MM-DD}
---

# 复盘 - {日期} {主题}

## 背景
{为什么做这件事}

## 过程
1. 步骤1
2. 步骤2
3. 步骤3

## 结果
- 成功点
- 失败点

## 学到的
- 经验1
- 经验2

## 下一步
- TODO 1
- TODO 2
```

## TODO 模板

```markdown
---
type: other
title: TODO - {标题}
tags: [todo, {优先级}]
status: {pending|in_progress|done}
created: {YYYY-MM-DD}
updated: {YYYY-MM-DD}
---

# TODO - {标题}

## 任务描述
{要完成什么}

## 验收标准
- 标准1
- 标准2

## 关联
- [[关联概念]]
- [[关联锚点]]

## 进度
- [ ] 子任务1
- [ ] 子任务2
```

## 会议纪要模板

```markdown
---
type: other
title: 会议纪要 - {日期} {主题}
tags: [meeting, {参与人/项目}]
created: {YYYY-MM-DD}
updated: {YYYY-MM-DD}
---

# 会议纪要 - {日期} {主题}

## 参会人
- 参会人1
- 参会人2

## 议程
1. 议题1
2. 议题2

## 讨论要点
- 要点1
- 要点2

## 决议
- 决议1
- 决议2

## 待办
- [ ] 待办1 (@人1)
- [ ] 待办2 (@人2)
```

## 随手想法模板

```markdown
---
type: other
title: 想法 - {简短描述}
tags: [idea, {领域}]
created: {YYYY-MM-DD}
updated: {YYYY-MM-DD}
---

# 想法 - {简短描述}

{想法的详细描述}

## 可能的应用场景
- 场景1
- 场景2

## 风险/挑战
- 风险1
- 风险2

## 后续行动
- [ ] 进一步研究
- [ ] 找人讨论
```
