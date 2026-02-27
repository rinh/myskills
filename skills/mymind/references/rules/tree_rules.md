# 树组织硬规则详解

## 顶层 4 棵树

### Concepts/ - 抽象概念树

**用途**：存放可跨领域复用的抽象概念

**规则**：
- 只存放 `type: concept` 的文档
- 文件名应是通用概念名，不带领域前缀
- 必须有清晰的"一句话"定义

**示例**：
```
Concepts/梯度下降.md
Concepts/贝叶斯推断.md
Concepts/均值回归.md
```

**反例**：
```
❌ Concepts/因子投资/梯度下降.md  # 概念混入领域
❌ Concepts/如何用Python实现GD.md   # 变成了操作指南
```

---

### Anchors/ - 上下文锚点树

**用途**：存放具体的系统、项目、业务环境等上下文

**规则**：
- 只存放 `type: context_anchor` 的文档
- 描述具体的系统/项目/业务单元
- 必须明确边界（覆盖什么、不覆盖什么）

**示例**：
```
Anchors/Bach_ERP.md
Anchors/量化交易回测环境.md
Anchors/因子投资组合.md
```

**反例**：
```
❌ Anchors/梯度下降.md             # 概念混入锚点
❌ Anchors/我的读书笔记/01.md       # 变成了章节笔记
```

---

### Sources/ - 学习来源树

**用途**：存放学习资料的结构化笔记

**规则**：
- 只存放 `type: other` 的文档
- 按来源类型组织子目录：`Books/`、`Courses/`、`Papers/`、`Articles/`
- 章节笔记只引用概念/锚点，不重复定义

**示例**：
```
Sources/Books/因子投资/01_简介.md
Sources/Books/因子投资/02_因子分类.md
Sources/Courses/机器学习/Week1_监督学习.md
Sources/Papers/2023_FactorInvesting/摘要.md
```

**反例**：
```
❌ Sources/梯度下降.md              # 概念混入来源
❌ Sources/Books/因子投资/梯度下降详解.md  # 重复定义概念
```

---

### Work/ - 产出与实践树

**用途**：存放工作流程、脚本、复盘、TODO 等产出

**规则**：
- 只存放 `type: other` 的文档
- 按项目/任务组织目录结构
- 流程步骤使用有序编号

**示例**：
```
Work/因子投资/Backtest/Step1_数据准备.md
Work/因子投资/Backtest/Step2_因子计算.md
Work/因子投资/Backtest/Step3_参数优化.md
Work/量化/每日复盘/2026-02-20.md
Work/脚本/factor_analysis.py
```

**反例**：
```
❌ Work/梯度下降.md                 # 概念混入工作
❌ Work/FactorInvesting/Backtest/梯度下降.md  # 重复定义
```

---

## 类型隔离规则详解

### 为什么必须隔离？

1. **链接语义**：只有 Concept 和 Context Anchor 可以被 `[[ ]]` 引用
2. **检索效率**：混放导致检索结果不纯净
3. **知识复用**：概念应该跨场景复用，不应绑定到具体来源或工作流

### 违规检测逻辑

```python
def check_type_isolation(folder_path, note_type):
    folder_name = folder_path.split('/')[0]
    
    if note_type == 'concept' and folder_name != 'Concepts':
        return False, "Concept must be in Concepts/"
    
    if note_type == 'context_anchor' and folder_name != 'Anchors':
        return False, "Context Anchor must be in Anchors/"
    
    if note_type == 'other' and folder_name in ['Concepts', 'Anchors']:
        return False, "Other cannot be in Concepts or Anchors"
    
    return True, ""
```

---

## 子目录层级建议

### 深度限制

- 顶层：4 个固定文件夹
- 二级：按类型细分（如 `Books/`、`Courses/`）
- 三级：按主题/项目
- 四级：按具体内容
- **不建议超过 4 级**

### 子项数量限制

- 单个文件夹内文件数 ≤ 25
- 超过时建议拆分

---

## 重命名与迁移

### 何时需要树重构

1. **类型混放**：发现某文件夹有多种类型的文档
2. **层级过深**：路径超过 4 级
3. **子项过多**：单个文件夹超过 25 个文件
4. **内容漂移**：文档主题与所在树不匹配

### 迁移步骤

1. **提案**：使用 `propose_tree_changes()` 生成变更建议
2. **预览**：展示变更影响（哪些文件会被移动）
3. **确认**：用户确认后才能执行
4. **执行**：使用 `apply_tree_changes()` 执行
5. **验证**：使用 `validate_tree_rules()` 确认无违规

### 迁移后必做

- 更新所有引用（使用 `rename_note_title()` + `update_backlinks()`）
- 检查是否有孤立文件
- 重新运行 `validate_tree_rules()`
