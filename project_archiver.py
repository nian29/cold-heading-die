"""
项目归档器 v1.0
===============
自动递增 projectN 编号，将出图文件归档到桌面"冷镦模具工程图"目录。

用法:
  from project_archiver import ProjectArchiver
  archiver = ProjectArchiver()
  n = archiver.next_number()          # 获取下一个 project 编号
  archiver.archive(n, files, name)    # 归档文件
  archiver.confirm(n)                 # 确认归档，记录日志

也可命令行直接调用:
  python project_archiver.py          # 显示下一个编号
  python project_archiver.py --list   # 列出所有已归档项目
"""

import os
import json
import shutil
from datetime import datetime
from typing import List, Dict, Optional

DESKTOP = os.path.join(os.environ["USERPROFILE"], "Desktop")
ARCHIVE_ROOT = os.path.join(DESKTOP, "冷镦模具工程图")
COUNTER_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "project_counter.json")
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "project_archive_log.json")


class ProjectArchiver:
    """冷镦模具工程图项目归档器。"""

    def __init__(self):
        os.makedirs(ARCHIVE_ROOT, exist_ok=True)
        self.counter = self._load_counter()
        self.log = self._load_log()
        # 自动修正：扫描磁盘上已有的 projectN，确保编号连续
        self._sync_counter_from_disk()

    def _load_counter(self) -> dict:
        if os.path.exists(COUNTER_FILE):
            with open(COUNTER_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"next": 1, "last_updated": ""}

    def _save_counter(self):
        self.counter["last_updated"] = datetime.now().isoformat()
        with open(COUNTER_FILE, "w", encoding="utf-8") as f:
            json.dump(self.counter, f, ensure_ascii=False, indent=2)

    def _sync_counter_from_disk(self):
        """扫描桌面归档目录，确保计数器不小于已有最大编号+1。"""
        max_existing = 0
        if os.path.exists(ARCHIVE_ROOT):
            for name in os.listdir(ARCHIVE_ROOT):
                if name.startswith("project"):
                    try:
                        n = int(name.replace("project", ""))
                        max_existing = max(max_existing, n)
                    except ValueError:
                        pass
        if max_existing >= self.counter["next"]:
            self.counter["next"] = max_existing + 1
            self._save_counter()

    def _load_log(self) -> list:
        if os.path.exists(LOG_FILE):
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        return []

    def _save_log(self):
        with open(LOG_FILE, "w", encoding="utf-8") as f:
            json.dump(self.log, f, ensure_ascii=False, indent=2)

    def next_number(self) -> int:
        """返回下一个可用的 project 编号（不递增）。"""
        return self.counter["next"]

    def list_projects(self) -> List[dict]:
        """列出所有已归档项目。"""
        projects = []
        if os.path.exists(ARCHIVE_ROOT):
            for name in os.listdir(ARCHIVE_ROOT):
                proj_dir = os.path.join(ARCHIVE_ROOT, name)
                if os.path.isdir(proj_dir) and name.startswith("project"):
                    try:
                        n = int(name.replace("project", ""))
                    except ValueError:
                        continue
                    files = os.listdir(proj_dir)
                    projects.append({
                        "number": n,
                        "dir": proj_dir,
                        "files": files,
                        "file_count": len(files),
                    })
        projects.sort(key=lambda p: p["number"])
        return projects

    def archive(self, project_number: int = None,
                files: List[str] = None,
                project_name: str = "",
                notes: str = "") -> int:
        """
        归档一个项目。

        Args:
            project_number: 项目编号（None=自动递增）
            files: 要复制的文件列表（绝对路径）
            project_name: 项目名称（如 "M20螺母"）
            notes: 备注

        Returns: 项目编号
        """
        if project_number is None:
            project_number = self.counter["next"]

        proj_dir = os.path.join(ARCHIVE_ROOT, f"project{project_number}")
        os.makedirs(proj_dir, exist_ok=True)

        # 复制文件
        copied = []
        for f in (files or []):
            if os.path.exists(f):
                dest = os.path.join(proj_dir, os.path.basename(f))
                shutil.copy2(f, dest)
                copied.append(dest)

        # 写说明文件
        readme_path = os.path.join(proj_dir, "README.txt")
        with open(readme_path, "w", encoding="utf-8") as f:
            f.write(f"项目名称: {project_name}\n")
            f.write(f"归档时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
            f.write(f"归档文件:\n")
            for cf in copied:
                f.write(f"  {os.path.basename(cf)}\n")
            if notes:
                f.write(f"\n备注: {notes}\n")

        # 记录日志
        self.log.append({
            "number": project_number,
            "name": project_name,
            "date": datetime.now().isoformat(),
            "files": [os.path.basename(cf) for cf in copied],
            "notes": notes,
        })
        self._save_log()

        # 如果用的是自动编号，递增
        if project_number >= self.counter["next"]:
            self.counter["next"] = project_number + 1
            self._save_counter()

        return project_number

    def confirm(self, project_number: int) -> bool:
        """标记项目为已确认。"""
        for entry in self.log:
            if entry["number"] == project_number:
                entry["confirmed"] = True
                entry["confirmed_date"] = datetime.now().isoformat()
                self._save_log()
                return True
        return False

    def status(self) -> dict:
        """当前归档状态。"""
        projects = self.list_projects()
        return {
            "next_number": self.counter["next"],
            "total_projects": len(projects),
            "latest": projects[-1] if projects else None,
            "all": projects,
        }

    def print_status(self) -> str:
        s = self.status()
        lines = [
            f"下一个归档编号: project{s['next_number']}",
            f"已归档项目: {s['total_projects']} 个",
        ]
        for p in (s["all"] or [])[-5:]:
            files_str = ", ".join(p["files"][:3])
            if p["file_count"] > 3:
                files_str += f" ... 等{p['file_count']}个文件"
            lines.append(f"  project{p['number']}: {files_str}")
        return "\n".join(lines)


# ============================================================
# 一键归档（供 AI 调用）
# ============================================================

def archive_current_design(product_name: str,
                           output_dir: str = r"D:\cold_heading_die\output",
                           notes: str = "") -> int:
    """
    将当前输出目录中的文件自动归档到下一个 projectN。

    Args:
        product_name: 产品名称
        output_dir: 输出目录
        notes: 备注

    Returns: 项目编号
    """
    archiver = ProjectArchiver()

    # 收集输出文件
    files = []
    if os.path.isdir(output_dir):
        for f in os.listdir(output_dir):
            # 过滤：只要 DXF、SVG、STEP、STL、HTML 报告
            if any(f.endswith(ext) for ext in [".dxf", ".svg", ".step", ".stl", ".html"]):
                files.append(os.path.join(output_dir, f))

    # 也收集 SVG 子目录
    svg_dir = os.path.join(output_dir, "svg_die_views")
    if os.path.isdir(svg_dir):
        for f in os.listdir(svg_dir):
            if f.endswith(".svg"):
                files.append(os.path.join(svg_dir, f))

    n = archiver.archive(files=files, project_name=product_name, notes=notes)
    return n


# ============================================================
# 命令行
# ============================================================
if __name__ == "__main__":
    import sys

    archiver = ProjectArchiver()

    if "--list" in sys.argv:
        print(archiver.print_status())
    elif "--next" in sys.argv:
        print(f"下一个编号: project{archiver.next_number()}")
    else:
        print("项目归档器 v1.0")
        print(archiver.print_status())
        print()
        print("用法:")
        print("  python project_archiver.py             显示状态")
        print("  python project_archiver.py --list      列出所有项目")
        print("  python project_archiver.py --next      显示下一个编号")
