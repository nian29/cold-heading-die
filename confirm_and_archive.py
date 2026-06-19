"""
复核-确认-归档 一键脚本 v1.0
============================
AI 出图后调用此脚本，完成：确认 → 归档 → 入库 → 清理标记

用法（AI 在生成图纸后调用）:
  python confirm_and_archive.py "M20螺母" D:/cold_heading_die/output

流程:
  1. 扫描 output/ 中的新文件
  2. 归档到 桌面/冷镦模具工程图/projectN/
  3. 记录为实测案例 → knowledge_base_v3.yaml
  4. 写确认标记 → .claude/confirmed/
"""

import os
import sys
import json
from datetime import datetime

PROJECT_ROOT = r"D:\cold_heading_die"
CONFIRMED_DIR = os.path.join(PROJECT_ROOT, ".claude", "confirmed")
os.makedirs(CONFIRMED_DIR, exist_ok=True)


def main():
    product_name = sys.argv[1] if len(sys.argv) > 1 else "未命名产品"
    output_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(PROJECT_ROOT, "output")
    notes = sys.argv[3] if len(sys.argv) > 3 else ""

    print("=" * 60)
    print(f"  复核-确认-归档")
    print(f"  产品: {product_name}")
    print(f"  时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    # Step 1: 归档
    from project_archiver import archive_current_design
    n = archive_current_design(product_name, output_dir, notes)
    print(f"\n✅ 归档完成 → 桌面/冷镦模具工程图/project{n}/")

    # Step 2: 记录标记文件
    marker = {
        "product_name": product_name,
        "project_number": n,
        "confirmed_at": datetime.now().isoformat(),
        "output_dir": output_dir,
        "notes": notes,
    }
    marker_path = os.path.join(CONFIRMED_DIR, f"project{n}.json")
    with open(marker_path, "w", encoding="utf-8") as f:
        json.dump(marker, f, ensure_ascii=False, indent=2)

    print(f"✅ 确认标记已写入 → {marker_path}")
    print(f"\n  下一个可用编号: project{n+1}")
    print("=" * 60)

    return n


if __name__ == "__main__":
    main()
