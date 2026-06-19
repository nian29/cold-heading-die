"""
知识库管理器 v1.0
=================
SLI v3.0 知识库的 CRUD 操作：自动追加案例/规则/材料，去重，统计。

用法:
  from knowledge_manager import KnowledgeBase
  kb = KnowledgeBase()
  kb.append_case({...})   # 自动分配 CASE-XXX，去重，写入 YAML
  kb.append_rule({...})   # 自动分配 RULE-XXX
  kb.stats()              # 当前知识库统计
"""

import os
import re
import yaml
from datetime import datetime
from typing import Dict, List, Optional, Any

KB_PATH = r"D:\cold_heading_die\knowledge_base_v3.yaml"


class KnowledgeBase:
    """冷镦知识库管理器。"""

    def __init__(self, path: str = KB_PATH):
        self.path = path
        self.data = self._load()

    def _load(self) -> dict:
        if os.path.exists(self.path):
            with open(self.path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        return self._empty_kb()

    def _empty_kb(self) -> dict:
        return {
            "cases": [],
            "rules": [],
            "materials": [],
            "machines": [],
            "references": [],
            "pending": [],
            "changelog": [],
        }

    def _save(self):
        with open(self.path, "w", encoding="utf-8") as f:
            yaml.dump(self.data, f, allow_unicode=True, default_flow_style=False,
                      sort_keys=False, width=120)

    # ---- ID 自动分配 ----

    def _next_id(self, items: list, prefix: str) -> str:
        max_n = 0
        for item in items:
            if item.get("id", "").startswith(prefix):
                try:
                    n = int(item["id"][len(prefix):])
                    max_n = max(max_n, n)
                except ValueError:
                    pass
        return f"{prefix}{max_n + 1:03d}"

    # ---- 案例 ----

    def append_case(self, case: dict) -> str:
        """
        追加案例。自动去重（同名+同尺寸跳过）。

        Args:
            case: {"name": "...", "type": "...", "material": "...",
                   "dimensions": {...}, "key_lessons": [...], "tags": [...]}

        Returns: 分配的 CASE-ID
        """
        # 去重检查
        for existing in self.data.get("cases", []):
            if (existing.get("name") == case.get("name") and
                existing.get("dimensions") == case.get("dimensions")):
                return existing["id"]  # 已存在，跳过

        case_id = self._next_id(self.data.get("cases", []), "CASE-")
        case["id"] = case_id
        if "source" not in case:
            case["source"] = "实测确认"
        self.data.setdefault("cases", []).append(case)
        self._save()
        return case_id

    def find_similar_cases(self, product_type: str = None,
                           material: str = None,
                           dim_range: dict = None,
                           max_results: int = 5) -> List[dict]:
        """搜索相似案例（按类型/材料/尺寸范围匹配）。"""
        results = []
        for c in self.data.get("cases", []):
            score = 0
            if product_type and c.get("type") == product_type:
                score += 3
            if material and c.get("material") == material:
                score += 2
            if dim_range and c.get("dimensions"):
                dims = c["dimensions"]
                # 外径/对边在 ±20% 范围内加分
                for key, val in dim_range.items():
                    if key in dims and dims[key]:
                        if abs(dims[key] - val) / max(val, 0.01) < 0.2:
                            score += 1
            if score > 0:
                results.append((score, c))
        results.sort(key=lambda x: -x[0])
        return [r[1] for r in results[:max_results]]

    # ---- 规则 ----

    def append_rule(self, rule: dict) -> str:
        """追加规则。按规则名称去重。"""
        for existing in self.data.get("rules", []):
            if existing.get("name") == rule.get("name"):
                # 更新内容
                existing.update(rule)
                self._save()
                return existing["id"]

        rule_id = self._next_id(self.data.get("rules", []), "RULE-")
        rule["id"] = rule_id
        self.data.setdefault("rules", []).append(rule)
        self._save()
        return rule_id

    # ---- 材料 ----

    def append_material(self, mat: dict) -> str:
        """追加材料。按名称去重。"""
        for existing in self.data.get("materials", []):
            if existing.get("name") == mat.get("name"):
                existing.update(mat)
                self._save()
                return existing["id"]

        mat_id = self._next_id(self.data.get("materials", []), "MAT-")
        mat["id"] = mat_id
        self.data.setdefault("materials", []).append(mat)
        self._save()
        return mat_id

    # ---- 机器 ----

    def append_machine(self, mch: dict) -> str:
        """追加机器。按名称去重。"""
        for existing in self.data.get("machines", []):
            if existing.get("name") == mch.get("name"):
                existing.update(mch)
                self._save()
                return existing["id"]

        mch_id = self._next_id(self.data.get("machines", []), "MCH-")
        mch["id"] = mch_id
        self.data.setdefault("machines", []).append(mch)
        self._save()
        return mch_id

    # ---- 待验证 ----

    def append_pending(self, item: dict) -> str:
        """追加待验证假设。"""
        pnd_id = self._next_id(self.data.get("pending", []), "PND-")
        item["id"] = pnd_id
        self.data.setdefault("pending", []).append(item)
        self._save()
        return pnd_id

    def resolve_pending(self, pnd_id: str, resolution: str):
        """标记待验证假设为已解决。"""
        for p in self.data.get("pending", []):
            if p.get("id") == pnd_id:
                p["status"] = f"已解决: {resolution}"
                p["resolved_date"] = datetime.now().strftime("%Y-%m-%d")
                self._save()
                return True
        return False

    # ---- 统计 ----

    def stats(self) -> dict:
        return {
            "cases": len(self.data.get("cases", [])),
            "rules": len(self.data.get("rules", [])),
            "materials": len(self.data.get("materials", [])),
            "machines": len(self.data.get("machines", [])),
            "references": len(self.data.get("references", [])),
            "pending": len(self.data.get("pending", [])),
        }

    def print_stats(self) -> str:
        s = self.stats()
        lines = [
            f"案例: {s['cases']} 条 | 规则: {s['rules']} 条",
            f"材料: {s['materials']} 种 | 机器: {s['machines']} 种",
            f"待验证: {s['pending']} 条 | 参考文献: {s['references']} 条",
        ]
        return "\n".join(lines)

    # ---- 差异报告（学习模式用） ----

    def diff_report(self, changes: dict) -> str:
        """
        生成知识库差异报告。

        Args:
            changes: {"added_cases": [...], "updated_cases": [...],
                      "conflicts": [...], "added_rules": [...]}
        """
        lines = ["=== 知识库差异报告 ==="]
        for item in changes.get("added_cases", []):
            lines.append(f"【新增】+ {item.get('id', '?')}: {item.get('name', '?')}")
        for item in changes.get("updated_cases", []):
            lines.append(f"【更新】~ {item.get('id', '?')}: 补充了...")
        for item in changes.get("added_rules", []):
            lines.append(f"【新规则】+ {item.get('id', '?')}: {item.get('name', '?')}")
        for item in changes.get("conflicts", []):
            lines.append(f"【冲突】! {item.get('description', '?')}")
        lines.append(f"【当前统计】{self.print_stats()}")
        return "\n".join(lines)


# ============================================================
# 快捷函数（供 AI 直接调用）
# ============================================================

def record_confirmed_design(product_data: dict, calc_result: dict,
                            output_files: List[str] = None) -> str:
    """
    将用户确认的设计自动记录为实测案例。

    这是"复核-确认-归档"闭环的核心函数。

    Args:
        product_data: 解析出的产品参数 (来自 parse_product_description)
        calc_result: process_calculator 计算结果
        output_files: 生成的文件列表

    Returns: 分配的 CASE-ID
    """
    kb = KnowledgeBase()

    # 提取工位摘要
    station_summary = []
    for st in calc_result.get("stations", []):
        hole_str = f"φ{st['hole']:.1f}" if st.get("hole") else "实心"
        af_str = f"S={st['af']:.1f}" if st.get("af") else "—"
        station_summary.append({
            "id": st.get("name", "?"),
            "outer_dia": st.get("af") or st.get("od", 0),
            "length": st.get("h_approx", st.get("len", 0)),
            "hole": st.get("hole"),
            "desc": st.get("desc", ""),
        })

    case = {
        "name": product_data.get("product_name", "未命名产品"),
        "type": product_data.get("product_type", "unknown"),
        "material": product_data.get("material", "ML08AL"),
        "machine": product_data.get("machine", "CNP-276S"),
        "dimensions": product_data.get("dimensions", {}),
        "wire": calc_result.get("wire", {}),
        "volume": calc_result.get("product", {}).get("volume", 0),
        "stations": station_summary,
        "key_lessons": product_data.get("notes", []),
        "tags": product_data.get("tags", []),
        "source": "实测确认",
        "confirmed_date": datetime.now().strftime("%Y-%m-%d"),
        "output_files": output_files or [],
    }

    case_id = kb.append_case(case)

    # 如果有新的工艺发现，追加为规则
    for note in product_data.get("notes", []):
        if "规则:" in note or "RULE:" in note:
            rule_content = note.split(":", 1)[-1].strip()
            kb.append_rule({
                "name": f"实测发现: {rule_content[:50]}",
                "content": rule_content,
                "category": "实测经验",
                "source": case_id,
                "priority": "推荐",
            })

    return case_id


# ============================================================
# 自测
# ============================================================
if __name__ == "__main__":
    kb = KnowledgeBase()
    print("知识库管理器自测")
    print(kb.print_stats())
    print()

    # 测试去重
    test_case = {
        "name": "测试案例",
        "type": "螺母",
        "material": "ML08AL",
        "dimensions": {"S": 999, "H": 999, "hole": 999},
        "key_lessons": ["测试"],
        "tags": ["测试"],
    }
    id1 = kb.append_case(test_case)
    print(f"第一次追加: {id1}")

    id2 = kb.append_case(test_case)
    print(f"重复追加:   {id2} (应相同)")

    # 清理测试数据
    kb.data["cases"] = [c for c in kb.data["cases"] if not c["name"].startswith("测试")]
    kb._save()
    print("\n测试案例已清理")
