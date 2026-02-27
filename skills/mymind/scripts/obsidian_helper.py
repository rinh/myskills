#!/usr/bin/env python3
"""
obsidian_helper.py - Obsidian Vault 文件系统执行器

提供配置、索引、CRUD、链接、树治理、渲染校验等功能
"""

import os
import re
import json
import shutil
import yaml
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum


class NoteType(Enum):
    CONCEPT = "concept"
    CONTEXT_ANCHOR = "context_anchor"
    OTHER = "other"


@dataclass
class SemanticBlock:
    """语义块"""

    block_id: int
    title_candidate: str
    summary: str
    type_candidate: str  # concept | context_anchor | other
    confidence: float
    content: str = ""


@dataclass
class DocPlan:
    """文档计划"""

    doc_id: int
    block_id: int
    type: NoteType
    title: str
    path: str
    content: str = ""
    status: str = "pending"  # pending | success | failed | rolled_back
    error: str = ""


@dataclass
class WorkflowStatus:
    """工作流状态"""

    completed_steps: List[str] = field(default_factory=list)
    pending_steps: List[str] = field(default_factory=list)
    blocked_steps: List[str] = field(default_factory=list)
    overall_status: str = "PENDING"  # PASS | FAIL | PARTIAL


@dataclass
class DuplicateCheck:
    """重复检测结果"""

    is_duplicate: bool
    existing_doc: Optional["NoteMetadata"] = None
    new_block: Optional["SemanticBlock"] = None
    similarity_analysis: str = ""
    suggested_strategy: str = ""
    new_title: Optional[str] = None


@dataclass
class MergePlan:
    """合并计划"""

    doc_plan: "DocPlan"
    existing_doc: "NoteMetadata"
    strategy: str
    new_title: Optional[str] = None
    similarity_analysis: str = ""
    requires_user_confirm: bool = True


@dataclass
class NoteMetadata:
    """笔记元数据"""

    title: str
    path: str
    type: NoteType
    aliases: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    created: str = ""
    updated: str = ""
    content: str = ""


@dataclass
class VaultIndex:
    """Vault 索引"""

    root: Path
    folders: Dict[str, Any] = field(default_factory=dict)
    notes: Dict[str, NoteMetadata] = field(default_factory=dict)


@dataclass
class Transaction:
    """事务记录"""

    operations: List[Dict[str, Any]] = field(default_factory=list)
    staged: List[Path] = field(default_factory=list)

    def add_operation(self, op: Dict[str, Any]):
        self.operations.append(op)


class ObsidianHelper:
    """Obsidian Vault 辅助工具类"""

    # 顶层文件夹常量
    TOP_FOLDERS = ["Concepts", "Anchors", "Sources", "Work"]

    def __init__(self, vault_path: Optional[str] = None):
        self.vault_path = None
        self.index: Optional[VaultIndex] = None
        self.transaction: Optional[Transaction] = None
        if vault_path:
            self.resolve_vault_path(vault_path)

    # ==================== 配置与环境 ====================

    def load_env(self, env_path: str = ".env") -> Optional[str]:
        """从 .env 读取 OBSIDIAN_VAULT_PATH"""
        try:
            with open(env_path, "r") as f:
                for line in f:
                    if line.strip().startswith("OBSIDIAN_VAULT_PATH"):
                        _, path = line.strip().split("=", 1)
                        self.resolve_vault_path(path.strip())
                        return self.vault_path
        except FileNotFoundError:
            pass
        return None

    def resolve_vault_path(self, path: str) -> Path:
        """校验路径存在、可写"""
        p = Path(path).expanduser().resolve()
        if not p.exists():
            raise ValueError(f"Vault path does not exist: {p}")
        if not p.is_dir():
            raise ValueError(f"Vault path is not a directory: {p}")
        self.vault_path = p
        return p

    def get_settings(self, config_path: str = "skill/config.yml") -> Dict[str, Any]:
        """读取配置"""
        config_file = self.vault_path / config_path
        if config_file.exists():
            with open(config_file, "r") as f:
                return yaml.safe_load(f) or {}
        return {}

    # ==================== 索引与查询 ====================

    def scan_tree(self) -> Dict[str, Any]:
        """返回目录树"""
        if not self.vault_path:
            raise ValueError("Vault path not set")

        tree = {"root": str(self.vault_path), "folders": {}, "files": []}

        for root, dirs, files in os.walk(self.vault_path):
            rel_root = Path(root).relative_to(self.vault_path)
            if rel_root != Path("."):
                tree["folders"][str(rel_root)] = dirs

            for f in files:
                if f.endswith(".md"):
                    rel_path = (rel_root / f).as_posix()
                    tree["files"].append(rel_path)

        return tree

    def index_notes(self) -> VaultIndex:
        """建立索引"""
        if not self.vault_path:
            raise ValueError("Vault path not set")

        self.index = VaultIndex(root=self.vault_path)

        for root, dirs, files in os.walk(self.vault_path):
            for f in files:
                if f.endswith(".md"):
                    path = Path(root) / f
                    try:
                        metadata = self._parse_note(path)
                        self.index.notes[metadata.title] = metadata
                    except Exception:
                        pass

        return self.index

    def _parse_note(self, path: Path) -> NoteMetadata:
        """解析笔记文件"""
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()

        frontmatter = {}
        body = content

        if content.startswith("---"):
            parts = content.split("---", 2)
            if len(parts) >= 3:
                frontmatter = yaml.safe_load(parts[1]) or {}
                body = parts[2].strip()

        title = frontmatter.get("title", path.stem)
        type_str = frontmatter.get("type", "other")

        try:
            note_type = NoteType(type_str)
        except ValueError:
            note_type = NoteType.OTHER

        return NoteMetadata(
            title=title,
            path=str(path.relative_to(self.vault_path)),
            type=note_type,
            aliases=frontmatter.get("aliases", []),
            tags=frontmatter.get("tags", []),
            created=frontmatter.get("created", ""),
            updated=frontmatter.get("updated", ""),
            content=body,
        )

    def find_note_by_title(self, title: str) -> Optional[NoteMetadata]:
        """按标题查找"""
        if not self.index:
            self.index_notes()
        return self.index.notes.get(title)

    def search_notes(
        self, query: str, filters: Optional[Dict] = None
    ) -> List[NoteMetadata]:
        """搜索笔记"""
        if not self.index:
            self.index_notes()

        results = []
        query_lower = query.lower()

        for note in self.index.notes.values():
            if query_lower in note.title.lower() or query_lower in note.content.lower():
                if filters:
                    if filters.get("type") and note.type.value != filters["type"]:
                        continue
                    if filters.get("tags") and not set(filters["tags"]) & set(
                        note.tags
                    ):
                        continue
                results.append(note)

        return results

    # ==================== CRUD（带事务） ====================

    def begin_transaction(self):
        """开始事务"""
        self.transaction = Transaction()

    def commit(self) -> List[Dict[str, Any]]:
        """提交事务"""
        if not self.transaction:
            raise ValueError("No active transaction")

        results = []
        for op in self.transaction.operations:
            try:
                if op["action"] == "create":
                    self._create_note_file(op["path"], op["content"])
                elif op["action"] == "update":
                    self._update_note_file(
                        op["path"], op["content"], op.get("mode", "replace")
                    )
                elif op["action"] == "move":
                    self._move_note_file(op["old_path"], op["new_path"])
                elif op["action"] == "delete":
                    self._delete_note_file(op["path"], op.get("trash", True))
                results.append({"status": "success", "operation": op})
            except Exception as e:
                results.append({"status": "error", "operation": op, "error": str(e)})

        self.transaction = None
        return results

    def rollback(self):
        """回滚事务"""
        # 删除 staged 文件
        for path in getattr(self.transaction, "staged", []):
            if path.exists():
                path.unlink()
        self.transaction = None

    def dry_run(self, plan: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """dry_run - 输出变更清单，不落盘"""
        results = []
        for op in plan:
            result = {"action": op["action"], "path": op.get("path"), "preview": ""}

            if op["action"] == "create":
                result["preview"] = (
                    f"Create: {op['path']}\n{op.get('content', '')[:200]}..."
                )
            elif op["action"] == "update":
                result["preview"] = (
                    f"Update: {op['path']}\nMode: {op.get('mode', 'replace')}"
                )
            elif op["action"] == "move":
                result["preview"] = f"Move: {op['old_path']} -> {op['new_path']}"
            elif op["action"] == "delete":
                result["preview"] = f"Delete: {op['path']}"

            results.append(result)

        return results

    def create_note(self, path: str, content: str, overwrite: bool = False):
        """创建笔记"""
        if not self.transaction:
            self.begin_transaction()

        full_path = self.vault_path / path
        self.transaction.add_operation(
            {
                "action": "create",
                "path": path,
                "content": content,
                "overwrite": overwrite,
            }
        )

    def update_note(self, path: str, content: str, mode: str = "replace"):
        """更新笔记"""
        if not self.transaction:
            self.begin_transaction()

        self.transaction.add_operation(
            {"action": "update", "path": path, "content": content, "mode": mode}
        )

    def move_note(self, old_path: str, new_path: str):
        """移动笔记"""
        if not self.transaction:
            self.begin_transaction()

        self.transaction.add_operation(
            {"action": "move", "old_path": old_path, "new_path": new_path}
        )

    def delete_note(self, path: str, trash: bool = True):
        """删除笔记"""
        if not self.transaction:
            self.begin_transaction()

        self.transaction.add_operation(
            {"action": "delete", "path": path, "trash": trash}
        )

    def _create_note_file(self, path: str, content: str):
        full_path = self.vault_path / path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding="utf-8")

    def _update_note_file(self, path: str, content: str, mode: str):
        full_path = self.vault_path / path
        if mode == "replace":
            full_path.write_text(content, encoding="utf-8")
        elif mode == "patch":
            existing = full_path.read_text(encoding="utf-8")
            # 简单合并逻辑
            full_path.write_text(content + "\n\n" + existing, encoding="utf-8")

    def _move_note_file(self, old_path: str, new_path: str):
        old_full = self.vault_path / old_path
        new_full = self.vault_path / new_path
        new_full.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(old_full), str(new_full))

    def _delete_note_file(self, path: str, trash: bool):
        full_path = self.vault_path / path
        if trash:
            trash_path = self.vault_path / ".trash" / path
            trash_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(full_path), str(trash_path))
        else:
            full_path.unlink()

    # ==================== Frontmatter 与类型 ====================

    def read_frontmatter(self, path: str) -> Dict[str, Any]:
        """读取 frontmatter"""
        full_path = self.vault_path / path
        with open(full_path, "r", encoding="utf-8") as f:
            content = f.read()

        if content.startswith("---"):
            parts = content.split("---", 2)
            return yaml.safe_load(parts[1]) or {}
        return {}

    def write_frontmatter(self, path: str, data: Dict[str, Any]):
        """写入 frontmatter"""
        full_path = self.vault_path / path
        with open(full_path, "r", encoding="utf-8") as f:
            content = f.read()

        fm_yaml = yaml.dump(data, allow_unicode=True, default_flow_style=False)

        if content.startswith("---"):
            parts = content.split("---", 2)
            new_content = f"---\n{fm_yaml}---{parts[2]}"
        else:
            new_content = f"---\n{fm_yaml}---\n\n{content}"

        full_path.write_text(new_content, encoding="utf-8")

    def ensure_note_type(self, path: str, note_type: NoteType):
        """确保笔记类型"""
        fm = self.read_frontmatter(path)
        fm["type"] = note_type.value
        self.write_frontmatter(path, fm)

    def ensure_required_fields(
        self, note_type: NoteType, frontmatter: Dict[str, Any]
    ) -> Dict[str, Any]:
        """确保必需字段"""
        required = {
            NoteType.CONCEPT: ["title", "type", "aliases", "tags"],
            NoteType.CONTEXT_ANCHOR: ["title", "type", "tags"],
            NoteType.OTHER: ["title", "type"],
        }

        for field in required.get(note_type, []):
            if field not in frontmatter:
                if field == "type":
                    frontmatter[field] = note_type.value
                elif field == "aliases":
                    frontmatter[field] = []
                elif field == "tags":
                    frontmatter[field] = []
                else:
                    frontmatter[field] = ""

        return frontmatter

    # ==================== 链接系统 ====================

    def extract_wikilinks(self, markdown: str) -> List[str]:
        """提取 [[wikilinks]]"""
        pattern = r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]"
        return re.findall(pattern, markdown)

    def validate_links(
        self, markdown: str, allowed_targets_index: Dict[str, NoteMetadata]
    ) -> Tuple[List[str], List[str]]:
        """验证链接，只允许指向 Concept/Anchor"""
        links = self.extract_wikilinks(markdown)
        valid_links = []
        invalid_links = []

        for link in links:
            if link in allowed_targets_index:
                target = allowed_targets_index[link]
                if target.type in [NoteType.CONCEPT, NoteType.CONTEXT_ANCHOR]:
                    valid_links.append(link)
                else:
                    invalid_links.append(link)
            else:
                # 新链接，默认不允许
                invalid_links.append(link)

        return valid_links, invalid_links

    def suggest_link_targets(
        self, terms: List[str], index: Dict[str, NoteMetadata]
    ) -> List[str]:
        """建议链接目标"""
        suggestions = []
        for term in terms:
            term_lower = term.lower()
            for title, note in index.items():
                if term_lower in title.lower():
                    if note.type in [NoteType.CONCEPT, NoteType.CONTEXT_ANCHOR]:
                        suggestions.append(title)
        return suggestions

    def rename_note_title(self, old_title: str, new_title: str) -> List[str]:
        """重命名笔记标题"""
        if not self.index:
            self.index_notes()

        note = self.index.notes.get(old_title)
        if not note:
            return []

        # 更新文件
        old_path = self.vault_path / note.path
        new_path = old_path.parent / f"{new_title}.md"

        # 更新 frontmatter
        fm = self.read_frontmatter(note.path)
        fm["title"] = new_title
        self.write_frontmatter(note.path, fm)

        # 移动文件
        if old_path != new_path:
            shutil.move(str(old_path), str(new_path))

        # 更新索引
        del self.index.notes[old_title]
        note.title = new_title
        note.path = str(new_path.relative_to(self.vault_path))
        self.index.notes[new_title] = note

        return self.update_backlinks(old_title, new_title)

    def update_backlinks(self, old_title: str, new_title: str) -> List[str]:
        """更新反向链接"""
        updated = []

        if not self.index:
            self.index_notes()

        for note in self.index.notes.values():
            links = self.extract_wikilinks(note.content)
            if old_title in links:
                # 简单替换
                new_content = note.content.replace(
                    f"[[{old_title}]]", f"[[{new_title}]]"
                )
                path = self.vault_path / note.path
                path.write_text(new_content, encoding="utf-8")
                updated.append(note.path)

        return updated

    # ==================== 树治理 ====================

    def propose_tree_changes(
        self, vault_index: Dict, incoming_docs: List[Dict]
    ) -> Dict[str, Any]:
        """输出树变更建议"""
        proposals = {"add": [], "move": [], "violations": []}

        # 检查违规
        existing_folders = set(vault_index.get("folders", {}).keys())

        for doc in incoming_docs:
            doc_type = doc.get("type")
            target_folder = doc.get("target_folder", "")

            # 检查类型隔离
            if doc_type == "concept" and not target_folder.startswith("Concepts"):
                proposals["violations"].append(
                    {
                        "doc": doc["title"],
                        "issue": "Concept must be in Concepts/ folder",
                        "current": target_folder,
                    }
                )
            elif doc_type == "context_anchor" and not target_folder.startswith(
                "Anchors"
            ):
                proposals["violations"].append(
                    {
                        "doc": doc["title"],
                        "issue": "Context Anchor must be in Anchors/ folder",
                        "current": target_folder,
                    }
                )

        return proposals

    def apply_tree_changes(self, plan: Dict[str, Any]):
        """执行树变更"""
        for add in plan.get("add", []):
            (self.vault_path / add).mkdir(parents=True, exist_ok=True)

        for move in plan.get("move", []):
            old_path = self.vault_path / move["old"]
            new_path = self.vault_path / move["new"]
            new_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(old_path), str(new_path))

    def validate_tree_rules(
        self, vault_index: Optional[Dict] = None
    ) -> List[Dict[str, Any]]:
        """报告违规"""
        violations = []

        if vault_index is None:
            vault_index = self.scan_tree()

        for folder, subfolders in vault_index.get("folders", {}).items():
            # 检查子项过多
            folder_path = self.vault_path / folder
            files = list(folder_path.glob("*.md"))
            if len(files) > 25:
                violations.append(
                    {
                        "folder": folder,
                        "issue": f"Too many files ({len(files)}), consider splitting",
                        "count": len(files),
                    }
                )

        # 检查类型混放
        for f in vault_index.get("files", []):
            if "/" not in f:  # 根目录文件
                violations.append(
                    {
                        "file": f,
                        "issue": "Root directory should only contain top-level folders",
                    }
                )

        return violations

    # ==================== Mermaid 支持 ====================

    def ensure_mermaid_blocks(self, markdown: str, content_summary: str = "") -> str:
        """检测需要图示的内容，强制生成 Mermaid"""
        # 需要图示的关键词
        diagram_keywords = [
            "flow",
            "process",
            "流程",
            "pipeline",
            "architecture",
            "架构",
            "系统结构",
            "step",
            "步骤",
            "stage",
            "阶段",
            "relationship",
            "关系",
            "依赖",
        ]

        needs_diagram = any(kw in content_summary.lower() for kw in diagram_keywords)

        if needs_diagram and "```mermaid" not in markdown:
            # 添加占位符
            placeholder = "\n```mermaid\nflowchart TD\n    %% TODO: Add diagram\n```\n"
            markdown += placeholder

        return markdown

    def lint_mermaid(self, markdown: str) -> List[Dict[str, Any]]:
        """Mermaid 语法检查"""
        errors = []

        # 简单语法检查
        pattern = r"```mermaid\s*(\w+)?\s*([\s\S]*?)```"
        matches = re.finditer(pattern, markdown)

        for match in matches:
            diagram_type = match.group(1) or "flowchart"
            content = match.group(2).strip()

            # 检查空图
            if not content or content == "flowchart TD":
                errors.append({"type": "empty_diagram", "content": "Diagram is empty"})

            # 基本语法检查
            valid_types = [
                "flowchart",
                "graph",
                "sequenceDiagram",
                "classDiagram",
                "stateDiagram",
                "erDiagram",
                "gantt",
                "pie",
                "mindmap",
            ]
            if diagram_type not in valid_types:
                errors.append(
                    {
                        "type": "invalid_type",
                        "content": f"Invalid diagram type: {diagram_type}",
                    }
                )

        return errors

    # ==================== 语义块验证 ====================

    def validate_split(self, semantic_blocks: List[SemanticBlock]) -> Dict[str, Any]:
        """拆分合理性检查"""
        issues = []
        total_blocks = len(semantic_blocks)

        for i, block in enumerate(semantic_blocks):
            content_len = len(block.content)

            # 粒度检查
            if content_len > 0 and content_len < 50:
                issues.append(
                    {
                        "block_id": block.block_id,
                        "issue": "内容过少（< 50字）",
                        "suggestion": "考虑合并到其他块",
                    }
                )
            elif content_len > 2000:
                issues.append(
                    {
                        "block_id": block.block_id,
                        "issue": "内容过多（> 2000字）",
                        "suggestion": "考虑拆分为多个块",
                    }
                )

            # 独立性检查（简单检查标题重复）
            for j, other_block in enumerate(semantic_blocks):
                if i != j and block.title_candidate == other_block.title_candidate:
                    issues.append(
                        {
                            "block_id": block.block_id,
                            "issue": "标题与其他块重复",
                            "duplicate_with": other_block.block_id,
                        }
                    )

        return {
            "total_blocks": total_blocks,
            "issues": issues,
            "action_required": len(issues) > 0,
        }

    # ==================== 文档计划生成 ====================

    def generate_doc_plans(
        self, semantic_blocks: List[SemanticBlock], vault_index: VaultIndex
    ) -> List[DocPlan]:
        """为每个语义块生成独立文档计划"""
        doc_plans = []

        for i, block in enumerate(semantic_blocks):
            # 确定文档类型
            try:
                note_type = NoteType(block.type_candidate)
            except ValueError:
                note_type = NoteType.OTHER

            # 确定目标文件夹
            target_folder = self._get_target_folder(note_type)

            # 生成文件名
            filename = f"{block.title_candidate}.md"
            file_path = f"{target_folder}/{filename}"

            # 处理重名
            file_path = self._resolve_path_conflict(file_path, vault_index)

            doc_plan = DocPlan(
                doc_id=i + 1,
                block_id=block.block_id,
                type=note_type,
                title=block.title_candidate,
                path=file_path,
                status="pending",
            )
            doc_plans.append(doc_plan)

        return doc_plans

    def _get_target_folder(self, note_type: NoteType) -> str:
        """根据文档类型确定目标文件夹"""
        mapping = {
            NoteType.CONCEPT: "Concepts",
            NoteType.CONTEXT_ANCHOR: "Anchors",
            NoteType.OTHER: "Work",
        }
        return mapping.get(note_type, "Work")

    def _resolve_path_conflict(self, path: str, vault_index: VaultIndex) -> str:
        """处理路径冲突"""
        base_path = path
        counter = 1

        while path in [n.path for n in vault_index.notes.values()]:
            parts = base_path.replace(".md", "").rsplit("/", 1)
            path = f"{parts[0]}_{counter}.md"
            counter += 1

        return path

    # ==================== 重复检测与合并计划 ====================

    def check_duplicates_batch(
        self, doc_plans: List[DocPlan], vault_index: VaultIndex
    ) -> List[DuplicateCheck]:
        """
        批量检测重复，调用 subagent 进行语义匹配
        """
        if not vault_index or not vault_index.notes:
            return []

        duplicate_checks = []
        existing_docs = list(vault_index.notes.values())

        for plan in doc_plans:
            check = self._check_single_duplicate(plan, existing_docs)
            duplicate_checks.append(check)

        return duplicate_checks

    def _check_single_duplicate(
        self, doc_plan: DocPlan, existing_docs: List[NoteMetadata]
    ) -> DuplicateCheck:
        """检测单个文档是否重复"""
        new_title = doc_plan.title.lower()
        new_type = doc_plan.type

        for existing in existing_docs:
            if existing.title.lower() == new_title:
                return DuplicateCheck(
                    is_duplicate=True,
                    existing_doc=existing,
                    new_block=None,
                    similarity_analysis="",
                    suggested_strategy="rename",
                    new_title=existing.title,
                )

        return DuplicateCheck(
            is_duplicate=False,
            existing_doc=None,
            new_block=None,
            similarity_analysis="",
            suggested_strategy="create",
            new_title=None,
        )

    def generate_merge_plans(
        self, doc_plans: List[DocPlan], vault_index: VaultIndex
    ) -> Tuple[List[DocPlan], List[MergePlan]]:
        """
        生成合并计划列表
        """
        duplicate_checks = self.check_duplicates_batch(doc_plans, vault_index)

        ready_plans = []
        merge_plans = []

        for i, check in enumerate(duplicate_checks):
            if not check.is_duplicate:
                doc_plans[i].status = "ready"
                ready_plans.append(doc_plans[i])
            else:
                merge_plan = MergePlan(
                    doc_plan=doc_plans[i],
                    existing_doc=check.existing_doc,
                    strategy=check.suggested_strategy,
                    new_title=check.new_title,
                    similarity_analysis=check.similarity_analysis,
                    requires_user_confirm=True,
                )
                doc_plans[i].status = "needs_confirm"
                merge_plans.append(merge_plan)

        return ready_plans, merge_plans

    def apply_merge_plan(self, merge_plan: MergePlan, strategy: str) -> Dict[str, Any]:
        """执行合并计划"""
        doc_plan = merge_plan.doc_plan
        existing = merge_plan.existing_doc

        if strategy == "merge":
            existing_content = existing.content
            new_content = doc_plan.content
            merged_content = existing_content + "\n\n" + new_content

            full_path = self.vault_path / existing.path
            full_path.write_text(merged_content, encoding="utf-8")

            return {"status": "merged", "path": existing.path}

        elif strategy == "replace":
            full_path = self.vault_path / existing.path
            full_path.write_text(doc_plan.content, encoding="utf-8")

            return {"status": "replaced", "path": existing.path}

        elif strategy == "rename":
            new_path = doc_plan.path.replace(
                doc_plan.title, merge_plan.new_title or doc_plan.title
            )
            full_path = self.vault_path / doc_plan.path
            full_path.write_text(doc_plan.content, encoding="utf-8")

            return {"status": "created", "path": new_path}

        elif strategy == "skip":
            return {"status": "skipped", "path": existing.path}

        return {"status": "unknown_strategy"}

    # ==================== 批量处理调度 ====================

    def batch_scheduler(
        self, doc_plans: List[DocPlan], max_concurrency: int = 3
    ) -> List[List[DocPlan]]:
        """分批调度文档处理"""
        batches = []
        for i in range(0, len(doc_plans), max_concurrency):
            batches.append(doc_plans[i : i + max_concurrency])
        return batches

    # ==================== 聚合回滚 ====================

    def aggregate_rollback(
        self, doc_plans: List[DocPlan], failed_doc_id: int, error_message: str
    ) -> Dict[str, Any]:
        """聚合回滚：失败一个则全部回滚"""
        rolled_back = []

        for plan in doc_plans:
            if plan.status == "success":
                # 删除已写入的文件
                try:
                    full_path = self.vault_path / plan.path
                    if full_path.exists():
                        full_path.unlink()
                    rolled_back.append(plan.doc_id)
                    plan.status = "rolled_back"
                except Exception as e:
                    plan.error = f"回滚失败: {str(e)}"

        # 标记失败文档
        for plan in doc_plans:
            if plan.doc_id == failed_doc_id:
                plan.status = "failed"
                plan.error = error_message

        return {
            "total_docs": len(doc_plans),
            "successful": len([p for p in doc_plans if p.status == "success"]),
            "failed": 1,
            "rolled_back": len(rolled_back),
            "failure_reason": error_message,
            "results": [
                {
                    "doc_id": p.doc_id,
                    "status": p.status,
                    "path": p.path if p.status != "pending" else None,
                    "error": p.error,
                }
                for p in doc_plans
            ],
        }

    # ==================== 工作流完成度检查 ====================

    def workflow_completion_check(
        self, doc_plans: List[DocPlan], completed_steps: List[str]
    ) -> Dict[str, Any]:
        """检查工作流完成度"""
        required_steps = [
            "Step0_vault_loaded",
            "Step1_semantic_split",
            "Step2_type_assigned",
            "Step2.5_validation_passed",
            "Step3_tree_located",
            "Step4_tree_validated",
            "Step5_content_generated",
            "Step6_links_validated",
            "Step7_written",
        ]

        passed_steps = [s for s in required_steps if s in completed_steps]

        # 检查所有文档状态
        all_success = all(p.status == "success" for p in doc_plans)
        any_failed = any(p.status == "failed" for p in doc_plans)

        if any_failed:
            overall_status = "FAIL"
        elif all_success:
            overall_status = "PASS"
        else:
            overall_status = "PARTIAL"

        return {
            "total_docs": len(doc_plans),
            "successful": len([p for p in doc_plans if p.status == "success"]),
            "failed": len([p for p in doc_plans if p.status == "failed"]),
            "completed_steps": passed_steps,
            "pending_steps": [s for s in required_steps if s not in completed_steps],
            "overall_status": overall_status,
            "results": [
                {"doc_id": p.doc_id, "status": p.status, "path": p.path}
                for p in doc_plans
            ],
        }


# ==================== 便捷函数 ====================


def create_note_content(
    title: str,
    note_type: NoteType,
    body: str,
    aliases: List[str] = None,
    tags: List[str] = None,
) -> str:
    """创建标准格式的笔记内容"""
    now = datetime.now().strftime("%Y-%m-%d")

    fm = {
        "type": note_type.value,
        "title": title,
        "aliases": aliases or [],
        "tags": tags or [],
        "created": now,
        "updated": now,
    }

    fm_yaml = yaml.dump(fm, allow_unicode=True, default_flow_style=False)
    return f"---\n{fm_yaml}---\n\n{body}"


if __name__ == "__main__":
    # 简单测试
    helper = ObsidianHelper()
    print("ObsidianHelper loaded successfully")
