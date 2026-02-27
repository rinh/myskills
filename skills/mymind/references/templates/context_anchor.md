# Context Anchor 文档模板

## 完整模板

```markdown
---
type: context_anchor
title: {标题}
tags: [{标签1}, {标签2}]
created: {YYYY-MM-DD}
updated: {YYYY-MM-DD}
---

# {标题}

## 我是谁 / 我在哪
{描述这个锚点的具体环境、位置、上下文}

## 边界
### 覆盖
- 覆盖范围1
- 覆盖范围2

### 不覆盖
- 不覆盖范围1
- 不覆盖范围2

## 典型问题
- 问题1 及解决方案
- 问题2 及解决方案

## 常用概念
- [[概念1]]
- [[概念2]]
- [[锚点1]]
```

## 字段说明

| 字段 | 必填 | 说明 |
|------|------|------|
| type | 是 | 固定为 `context_anchor` |
| title | 是 | 锚点名称 |
| tags | 是 | 环境标签 |
| created | 是 | 创建日期 |
| updated | 是 | 更新日期 |

## 示例

### Bach（ERP系统）

```markdown
---
type: context_anchor
title: Bach（ERP系统）
tags: [company, system, ERP]
created: 2026-02-20
updated: 2026-02-20
---

# Bach（ERP系统）

## 我是谁 / 我在哪
Bach 是公司内部用于供应链管理的 ERP 系统，位于 AWS us-east-1 区域。

## 边界
### 覆盖
- 采购管理
- 库存管理
- 供应商管理

### 不覆盖
- 财务管理（由 Finance 系统负责）
- 人力资源（由 HR 系统负责）

## 典型问题
- 字段映射复杂 → 使用标准化映射表
- 权限与流程耦合 → 分离配置

## 常用概念
- [[工作流]]
- [[权限模型]]
- [[数据同步]]
```

### 量化交易回测环境

```markdown
---
type: context_anchor
title: 量化交易回测环境
tags: [quant, backtest, system]
created: 2026-02-20
updated: 2026-02-20
---

# 量化交易回测环境

## 我是谁 / 我在哪
本地回测 Docker 环境，基于 JupyterLab，用于因子研究。

## 边界
### 覆盖
- A股日频回测
- 因子分析
- 参数优化

### 不覆盖
- 实时交易（由实盘系统负责）
- 高频策略（延迟要求不同）

## 典型问题
- 前视偏差 → 使用严格的时间切片
- 过拟合 → 交叉验证

## 常用概念
- [[因子]]
- [[回测]]
- [[Alpha]]
```
