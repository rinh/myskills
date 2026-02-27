---
name: mymind
description: Obsidian 知识管理自动化 skill。用于将自然语言输入自动拆分、归类、生成规范化的 Markdown 文档，并写入 Obsidian vault。支持 Concept/Context Anchor/Other 三种文档类型，受控双链生成，树结构校验。适用于：构建个人知识库、整理学习笔记、自动化文档归档。
---

# MyMind - Obsidian 知识管理自动化

## 概述

将自然语言输入自动拆分为语义块，归类到对应的文档类型（Concept/Context Anchor/Other），生成规范化的 Markdown 文档并写入 Obsidian vault。

## 核心原则

1. **树优先** - 先决定放哪棵树哪个文件夹，再建文档
2. **类型隔离** - Concept/Anchor/Other 必须分开存放
3. **受控链接** - 只允许 `[[Concept]]` 和 `[[Context Anchor]]`
4. **事务写入** - 支持 dry-run、事务、回滚

---

## 工作流（10步）

### Step 0：加载 Vault 上下文

```
输入: .env 中的 OBSIDIAN_VAULT_PATH
输出: vault_index (目录树元信息)
```

### Step 1：语义分块

把输入拆成多个语义块，每个块包含：
- `title_candidate`: 标题候选
- `summary`: 一句话摘要
- `type_candidate`: Concept | ContextAnchor | Other
- `confidence`: 置信度

**核心判断**：同一段话里出现"具体场景动作"+"抽象原理" → 必拆

**输出**：`semantic_blocks` - 语义块列表

---

### Step 2：定文档类型

按规则识别：
- **Concept** - 可被 `[[ ]]` 引用的抽象概念
- **Context Anchor** - 可被 `[[ ]]` 引用的上下文锚点
- **Other** - 不可被链接（如章节笔记、会议纪要、TODO）

**输出**：每个块的 `type_candidate` 已确定

---

### Step 2.5：拆分合理性检查 + 文档计划生成 ⚠️ 新增

**目的**：验证拆分合理性，并为每个块生成独立文档计划

**检查项**：

| 检查项 | 说明 |
|--------|------|
| 块→文档映射 | 每个语义块都必须对应一个独立文档 |
| 块数量 | 文档数量 = 语义块数量 |
| 块独立性 | 块之间无重复信息 |
| 独立可读性 | 每个文档单独阅读是否完整有意义 |
| 粒度平衡 | 单个块内容过少（< 50字）或过多（> 2000字） |

**输出**：`doc_plans`

```python
{
  "doc_plans": [
    {"doc_id": 1, "block_id": 1, "type": "concept", "title": "...", "path": "Concepts/xxx.md"},
    {"doc_id": 2, "block_id": 2, "type": "other", "title": "...", "path": "Sources/xxx.md"},
    {"doc_id": 3, "block_id": 3, "type": "context_anchor", "title": "...", "path": "Anchors/xxx.md"}
  ],
  "validation": {
    "total_blocks": 3,
    "total_plans": 3,
    "match": True,
    "issues": []
  }
}
```

**如果检查失败**：输出 `action_required`，需用户确认后才能继续

---

### Step 3：树定位 + 重复检测

对每个文档计划：
1. 选择目标文件夹（4 棵主树之一）
2. 选择文件命名（含去重策略）
3. 如树不存在，生成"树变更建议"

**批量处理**：所有 doc_id 并行执行此步骤

---

### Step 3.5：重复检测 + 合并计划（Subagent 语义匹配）⚠️ 新增

**目的**：检测 Vault 中是否已有同名/相似文档，生成合并计划

**检测范围**：所有 4 棵树（Concepts/Anchors/Sources/Work）

**Subagent 语义匹配流程**：

```
1. 输入准备
   ├── 新语义块列表（title, summary, content）
   └── Vault 索引（所有现有文档的 title, path, type, content 摘要）

2. Subagent 任务（category=ultrabrain）
   ├── 语义匹配：判断新文档与现有文档的相似度
   ├── 策略建议：merge / replace / skip / rename
   └── 标题冲突处理：如需重命名，给出更合理的标题

3. 输出：DuplicateCheck 结果列表
```

**策略判定规则**：

| 策略 | 触发条件 |
|------|----------|
| `merge` | 相似度 > 0.7，且有新内容可追加 |
| `replace` | 相似度 > 0.9，但内容风格完全不同 |
| `skip` | 相似度 > 0.95，内容几乎相同 |
| `rename` | 标题冲突（已有同名不同内容） |

**输出**：`merge_plans`

```python
{
  "merge_plans": [
    {
      "doc_plan": {"doc_id": 1, "title": "梯度下降", "path": "Concepts/梯度下降.md"},
      "existing_doc": {"title": "梯度下降", "path": "Concepts/梯度下降.md"},
      "strategy": "merge",
      "similarity_analysis": "新增内容：'大规模数据集'场景",
      "requires_user_confirm": True
    }
  ],
  "ready_plans": [
    {"doc_id": 2, "status": "ready", "path": "Anchors/Bach_ERP.md"}
  ]
}
```

**用户确认**：选择策略（merge/replace/skip/rename）或取消

---

### Step 4：树合理性校验

触发条件：
- 文件夹里混放 Concept/Anchor/Other
- 某节点子项过多（> 25）
- 新内容属于"缺失的分支"

输出 `tree_change_proposal`，需 user 确认后才能执行

**注意**：仅对 `status=ready` 的文档执行校验，`needs_confirm` 的文档需用户确认合并策略后才进入 Step 4

---

### Step 5：文档生成（按类型套模板）

- Concept：定义、直觉、公式、适用范围、误区
- Context Anchor：背景、边界、常见问题、相关概念
- Other：按用途模板（章节/流程/复盘/TODO）

**批量处理**：每个 doc_id 单独按模板生成

---

### Step 6：受控链接生成

只允许：
- `[[Concept]]`
- `[[Context Anchor]]`

禁止把 Other 当成链接目标

**批量处理**：每个 doc_id 单独处理链接

---

### Step 7：写入 Vault

使用事务概念：
1. staging 目录生成
2. 校验（命名冲突、链接存在性、frontmatter）
3. 一次性写入
4. 输出 change log

**批量处理 + 并行策略**：
- 最大并发数：3
- 分批调度：`batches = [doc_plans[i:i+3] for i in range(0, len(doc_plans), 3)]`
- 单个失败 → 全部回滚

---

### Step 7.5：工作流完成度检查 ⚠️ 新增

**目的**：确保所有步骤都已正确完成，汇总结果

**检查项**：

| 步骤 | 检查内容 |
|------|----------|
| Step 0 | vault_index 是否已加载 |
| Step 1 | 是否完成语义分块（semantic_blocks 非空） |
| Step 2 | 所有块是否已判定类型 |
| Step 2.5 | 是否通过拆分合理性检查（doc_plans 生成） |
| Step 3 | 所有文档是否已定位路径 |
| Step 4 | 是否通过树合理性校验（无违规或已修复） |
| Step 5 | 是否已按模板生成文档内容 |
| Step 6 | 链接是否已校验（无指向 Other 的无效链接） |
| Step 7 | 是否已执行写入 |

**输出**：`workflow_completion_status`

```python
{
  "total_docs": 5,
  "successful": 5,
  "failed": 0,
  "results": [
    {"doc_id": 1, "status": "success", "path": "Concepts/xxx.md"},
    {"doc_id": 2, "status": "success", "path": "Sources/yyy.md"},
    ...
  ]
}
```

**失败报告**：

```python
{
  "total_docs": 5,
  "successful": 3,
  "failed": 2,
  "failure_reason": "Doc3 在 Step5 文档生成时模板缺失",
  "results": [
    {"doc_id": 1, "status": "success", "path": "..."},
    {"doc_id": 2, "status": "success", "path": "..."},
    {"doc_id": 3, "status": "failed", "error": "模板文件不存在"},
    {"doc_id": 4, "status": "rolled_back"},
    {"doc_id": 5, "status": "rolled_back"},
  ]
}
```

---

### Step 8（可选）：树重构

执行目录增删改查，需显式 require user approval

---

## 树组织规则

### 顶层 4 棵树（固定）

```
Concepts/     # 抽象概念（可跨领域复用）
Anchors/      # 上下文锚点（系统、项目、业务环境）
Sources/      # 学习来源（书/课/论文的章节笔记）
Work/         # 产出与实践（回测流程、脚本、复盘、TODO）
```

### 硬规则

| 规则 | 正例 | 反例 |
|------|------|------|
| A: 类型隔离 | `Concepts/梯度下降.md`<br>`Anchors/Bach_ERP.md` | 混放导致链接语义崩 |
| B: Sources 只表学习主线 | `Sources/Books/因子投资/03_价值因子.md` | 在章节里写百科定义 |
| C: Work 承载"怎么做" | `Work/FactorInvesting/Backtest/Step3.md` | 每个步骤都建 `[[Step1]]` |

---

## 文档模板

### Frontmatter（必须）

```yaml
---
type: concept | context_anchor | other
title: ...
aliases: []
tags: []
created: 2026-02-20
updated: 2026-02-20
---
```

### Concept 模板

```markdown
---
type: concept
title: 梯度下降
aliases: [Gradient Descent]
tags: [math, optimization]
created: 2026-02-20
updated: 2026-02-20
---

# 梯度下降

## 一句话
用"沿着损失函数下降最快的方向"迭代更新参数的优化方法。

## 直觉
（生活化类比）

## 形式化定义
（最简公式）

## 什么时候用
- 场景1
- 场景2

## 常见误区
- 误区1
- 误区2
```

### Context Anchor 模板

```markdown
---
type: context_anchor
title: Bach（ERP系统）
tags: [company, system]
created: 2026-02-20
updated: 2026-02-20
---

# Bach（ERP系统）

## 我是谁 / 我在哪
（具体环境描述）

## 边界
- 覆盖：xxx
- 不覆盖：xxx

## 典型问题
- 问题1
- 问题2
```

### Other 模板（示例：回测步骤）

```markdown
---
type: other
title: 因子投资回测 - Step3 参数优化
tags: [factor, backtest]
created: 2026-02-20
updated: 2026-02-20
---

# 因子投资回测 - Step3 参数优化

## 目标
...

## 输入
...

## 方法
采用 [[梯度下降]] 来...

```mermaid
flowchart TD
...
```
```

---

## obsidian_helper.py 功能清单

### 配置与环境
- `load_env()` - 读取 .env 的 OBSIDIAN_VAULT_PATH
- `resolve_vault_path()` - 校验路径存在、可写

### 索引与查询
- `scan_tree()` - 返回目录树
- `index_notes()` - 建立索引（title/path/type/aliases/tags）
- `find_note_by_title(title)` - 按标题查找
- `search_notes(query, filters)` - 搜索

### CRUD（带事务）
- `create_note(path, content, overwrite=False)`
- `update_note(path, content, mode="replace|patch")`
- `move_note(old_path, new_path)`
- `delete_note(path, trash=True)`
- `begin_transaction()` / `commit()` / `rollback()`
- `dry_run(plan)` - 输出变更清单，不落盘

### Frontmatter 与类型
- `read_frontmatter(path)` / `write_frontmatter(path, data)`
- `ensure_note_type(path, type)` - type ∈ concept | context_anchor | other

### 链接系统
- `extract_wikilinks(markdown)` - 提取 [[wikilinks]]
- `validate_links(markdown, allowed_targets_index)` - 只允许指向 Concept/Anchor
- `suggest_link_targets(terms, index)` - 建议链接目标
- `rename_note_title(old, new)` + `update_backlinks()`

### 树治理
- `propose_tree_changes(vault_index, incoming_docs)` - 输出建议
- `apply_tree_changes(plan)` - 执行（需外层确认）
- `validate_tree_rules(vault_index)` - 报告违规

### Mermaid 支持
- `ensure_mermaid_blocks(markdown)` - 检测需图示内容
- `lint_mermaid(markdown)` - 基础语法检查

---

## 技能接口输出结构

```python
{
  "doc_plans": [
    {"type": "concept", "path": "Concepts/梯度下降.md", "title": "...", "links": ["..."]}
  ],
  "tree_change_proposal": {"add": [], "move": []},  # 可选
  "write_plan": [{"action": "create", "path": "...", "content": "..."}],
  "report": {"summary": "...", "risks": [...]}
}
```

---

## 使用示例

```
用户输入: "今天学习了梯度下降，它是一种优化方法..."
    ↓
语义分块 → type=concept, title=梯度下降
    ↓
树定位 → Concepts/梯度下降.md
    ↓
模板生成 → 按 Concept 模板生成
    ↓
链接校验 → 无需外部链接
    ↓
dry_run → 输出变更预览
    ↓
用户确认 → 写入 Vault
```

---

## Resources

### scripts/
- `obsidian_helper.py` - 核心文件系统执行器

### references/
- `templates/concept.md` - Concept 文档模板
- `templates/context_anchor.md` - Context Anchor 模板
- `templates/other.md` - Other 文档模板
- `rules/tree_rules.md` - 树组织硬规则详解
