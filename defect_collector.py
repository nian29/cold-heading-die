"""
缺陷图谱收集器 v1.0
====================
引导用户拍缺陷照片 → GLM-4V自动标注 → 保存到知识库案例库

用法:
  python defect_collector.py <图片路径>                    → 自动分析+归档
  python defect_collector.py list                          → 列出案例库
  python defect_collector.py search 裂纹                   → 搜索历史案例
"""

import os
import json
import shutil
from datetime import datetime
from image_analyzer import analyze_defect, _format_confirm_message

CASES_DIR = r"D:\cold_heading_die\knowledge\05-诊断\案例"
CASES_INDEX = os.path.join(CASES_DIR, "index.json")
IMAGE_DIR = r"D:\cold_heading_die\output\defect_images"


def ensure_dirs():
    os.makedirs(CASES_DIR, exist_ok=True)
    os.makedirs(IMAGE_DIR, exist_ok=True)
    if not os.path.exists(CASES_INDEX):
        with open(CASES_INDEX, 'w', encoding='utf-8') as f:
            json.dump([], f, ensure_ascii=False)


def collect(image_path):
    """
    分析缺陷照片并归档。
    返回: 分析结果 + 案例ID
    """
    if not os.path.exists(image_path):
        return {"error": f"图片不存在: {image_path}"}

    # GLM-4V 分析
    print("正在分析照片...")
    result = analyze_defect(image_path)

    if not result.get("success"):
        return {"error": "分析失败", "raw": result.get("raw_text", "")}

    # 保存图片
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    ext = os.path.splitext(image_path)[1]
    saved_name = f"{result.get('defect_type','未知')}_{timestamp}{ext}"
    saved_path = os.path.join(IMAGE_DIR, saved_name)
    shutil.copy2(image_path, saved_path)

    # 创建案例记录
    case = {
        "id": f"CASE-{timestamp}",
        "date": datetime.now().strftime('%Y-%m-%d %H:%M'),
        "defect_type": result.get("defect_type", "未知"),
        "severity": result.get("severity", "未知"),
        "location": result.get("location", ""),
        "description": result.get("description", ""),
        "likely_causes": result.get("likely_causes", []),
        "suggested_actions": result.get("suggested_actions", []),
        "image": saved_name,
        "resolved": False,
        "resolution": "",
    }

    # 保存到索引
    ensure_dirs()
    with open(CASES_INDEX, 'r', encoding='utf-8') as f:
        cases = json.load(f)
    cases.insert(0, case)
    with open(CASES_INDEX, 'w', encoding='utf-8') as f:
        json.dump(cases, f, ensure_ascii=False, indent=2)

    # 生成确认提示
    confirm_msg = _format_confirm_message(result, "defect")

    return {
        "case_id": case["id"],
        "analysis": result,
        "confirm_message": confirm_msg,
        "image_saved": saved_path,
    }


def list_cases(defect_type=None, limit=20):
    """列出案例库"""
    ensure_dirs()
    with open(CASES_INDEX, 'r', encoding='utf-8') as f:
        cases = json.load(f)

    if defect_type:
        cases = [c for c in cases if defect_type in c.get("defect_type", "")]

    return cases[:limit]


def search_cases(keyword):
    """搜索案例"""
    cases = list_cases(limit=99999)
    results = []
    for c in cases:
        text = json.dumps(c, ensure_ascii=False).lower()
        if keyword.lower() in text:
            results.append(c)
    return results


def resolve_case(case_id, resolution=""):
    """标记案例已解决"""
    ensure_dirs()
    with open(CASES_INDEX, 'r', encoding='utf-8') as f:
        cases = json.load(f)

    for c in cases:
        if c["id"] == case_id:
            c["resolved"] = True
            c["resolution"] = resolution
            c["resolved_date"] = datetime.now().strftime('%Y-%m-%d %H:%M')
            break

    with open(CASES_INDEX, 'w', encoding='utf-8') as f:
        json.dump(cases, f, ensure_ascii=False, indent=2)

    return {"ok": True, "case_id": case_id}


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("缺陷图谱收集器")
        print("  python defect_collector.py <图片路径>  → 分析新缺陷")
        print("  python defect_collector.py list         → 列出案例")
        print("  python defect_collector.py search 裂纹  → 搜索案例")
        sys.exit(0)

    cmd = sys.argv[1]
    if cmd == "list":
        cases = list_cases()
        print(f"共 {len(cases)} 个案例:\n")
        for c in cases:
            status = "✅已解决" if c["resolved"] else "🔴未解决"
            print(f"  {c['id']} | {c['defect_type']} | {c['severity']} | {status}")
    elif cmd == "search":
        kw = sys.argv[2] if len(sys.argv) > 2 else ""
        cases = search_cases(kw)
        print(f"搜索「{kw}」找到 {len(cases)} 个案例:\n")
        for c in cases:
            print(f"  {c['id']} | {c['defect_type']} | {c.get('description','')[:50]}")
    else:
        # 按图片路径处理
        r = collect(cmd)
        if "error" in r:
            print(f"❌ {r['error']}")
        else:
            print(f"✅ 案例已存档")
            print(f"  案例编号: {r['case_id']}")
            print(f"  缺陷类型: {r['analysis'].get('defect_type')}")
            print(f"  严重程度: {r['analysis'].get('severity')}")
            print(f"  照片保存: {r['image_saved']}")
            print(f"\n{r['confirm_message']}")
