"""
照片自动处理器 v1.0
===================
监控 incoming 文件夹 → 新照片自动分类 → 自动分析 → 结果存档

用法（独立运行）:
  python watcher.py                   → 前台运行，Ctrl+C停止
  python watcher.py --once            → 只处理一次现有照片然后退出

配合 server.py:
  START.bat 同时启动两个进程
"""

import os
import sys
import json
import time
import shutil
import hashlib
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

INCOMING_DIR = r"D:\cold_heading_die\incoming"
PROCESSED_DIR = os.path.join(INCOMING_DIR, "processed")
RESULTS_DIR = r"D:\cold_heading_die\output\photo_results"
RESULTS_FILE = os.path.join(RESULTS_DIR, "results.json")
IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.bmp', '.webp'}
PROCESSED_HASHES = set()  # MD5去重


def file_md5(filepath):
    """计算文件MD5用于去重"""
    h = hashlib.md5()
    with open(filepath, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            h.update(chunk)
    return h.hexdigest()


def is_file_ready(filepath, wait=2, max_wait=10):
    """检查文件是否写完（大小稳定）"""
    prev_size = -1
    stable_count = 0
    for _ in range(max_wait):
        try:
            cur_size = os.path.getsize(filepath)
        except OSError:
            time.sleep(0.5)
            continue
        if cur_size == prev_size:
            stable_count += 1
            if stable_count >= 2:
                return True
        else:
            stable_count = 0
            prev_size = cur_size
        time.sleep(0.5)
    return False

# 快速分类关键词匹配
CLASSIFY_RULES = [
    (["图纸", "drawing", "draw", "工序", "工艺", "产品图", "cad"], "drawing"),
    (["模具", "mold", "die", "凹模", "冲头", "冲棒", "剪模", "模芯"], "mold"),
    (["缺陷", "defect", "裂纹", "问题", "不好", "坏", "裂"], "defect"),
    (["屏幕", "screen", "报警", "参数", "plc", "显示"], "screen"),
]


def ensure_dirs():
    os.makedirs(INCOMING_DIR, exist_ok=True)
    os.makedirs(PROCESSED_DIR, exist_ok=True)
    os.makedirs(RESULTS_DIR, exist_ok=True)
    if not os.path.exists(RESULTS_FILE):
        with open(RESULTS_FILE, 'w', encoding='utf-8') as f:
            json.dump([], f, ensure_ascii=False)


def load_results():
    ensure_dirs()
    with open(RESULTS_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_results(results):
    # 只保留最近 100 条
    results = results[:100]
    with open(RESULTS_FILE, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)


def quick_classify(filepath):
    """快速分类：先按文件名关键词，不中就调 GLM-4V 轻量分类"""
    fname = os.path.basename(filepath).lower()

    # 规则匹配
    for keywords, category in CLASSIFY_RULES:
        for kw in keywords:
            if kw in fname:
                return category

    # GLM-4V 快速分类（用flash模型更快更便宜）
    try:
        from image_analyzer import _call_glm, GLM_MODEL_FAST
        # 用flash模型做分类(快+省tokens)
        prompt = "快速判断这张照片是以下哪种。只回复一个字母:\nA.产品图纸/工序图 B.冷镦模具 C.缺陷产品 D.机器屏幕"
        raw = _call_glm(filepath, prompt, max_tokens=10)
        raw_upper = raw.strip().upper()
        if 'A' in raw_upper or '图纸' in raw:
            return "drawing"
        elif 'B' in raw_upper or '模具' in raw:
            return "mold"
        elif 'C' in raw_upper or '缺陷' in raw:
            return "defect"
        elif 'D' in raw_upper or '屏幕' in raw:
            return "screen"
        return "drawing"  # 默认当图纸处理
    except Exception as e:
        print(f"  ⚠️ 快速分类失败: {e}，默认按图纸处理")
        return "drawing"


def update_status(fname, stage, detail=""):
    """写入处理状态供面板轮询"""
    status_file = os.path.join(RESULTS_DIR, "_status.json")
    try:
        with open(status_file, 'r', encoding='utf-8') as f:
            status = json.load(f)
    except Exception:
        status = {}
    status["current"] = {"file": fname, "stage": stage, "detail": detail,
                         "time": datetime.now().strftime('%H:%M:%S')}
    status["queue"] = status.get("queue", [])
    with open(status_file, 'w', encoding='utf-8') as f:
        json.dump(status, f, ensure_ascii=False)


def process_photo(filepath):
    """处理一张照片：分类→分析→存档"""
    fname = os.path.basename(filepath)

    # 状态：分类中
    update_status(fname, "classifying", "正在判断照片类型...")

    # 1. 快速分类
    category = quick_classify(filepath)
    print(f"  📷 {fname} → {category}")
    update_status(fname, "analyzing", f"识别为{category}，正在详细分析...")

    # 2. 调用对应分析器
    result = {"file": fname, "category": category, "time": datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

    try:
        from image_analyzer import analyze_drawing, analyze_mold, analyze_defect

        if category == "drawing":
            analysis = analyze_drawing(filepath)
            result["type"] = "图纸分析"
            if analysis.get("success"):
                S = analysis.get("S")
                H = analysis.get("H")
                hole = analysis.get("hole")
                result["data"] = {
                    "S": S, "H": H, "hole": hole,
                    "cbore": analysis.get("cbore"),
                    "cbore_depth": analysis.get("cbore_depth"),
                    "material": analysis.get("material", ""),
                    "product_type": analysis.get("product_type", ""),
                    "confidence": analysis.get("confidence", "medium"),
                }
                result["status"] = "ok"
                params = []
                if S: params.append(f"S={S}")
                if H: params.append(f"H={H}")
                if hole: params.append(f"孔φ={hole}")
                result["summary"] = f"读出的尺寸：{'，'.join(params)}"

                update_status(fname, "calculating", f"参数S={S}，正在计算工艺...")

                # 自动计算工艺 + 生成3D（只需S非空）
                if S:
                    try:
                        from process_calculator import calculate
                        use_H = H or (S * 0.6)  # 高≈0.6×S
                        use_hole = hole or (S * 0.55)  # 孔≈0.55×S
                        calc = calculate(S, use_H, use_hole, material=analysis.get("material") or "ML08AL")
                        from render_engine import render
                        update_status(fname, "generating_3d", "正在生成3D模型...")
                        # 转换6工位数据
                        hex_models = []
                        for st in calc.get("stations", []):
                            hex_models.append({"name": st.get("name","?"), "desc": st.get("desc",""),
                                "S": st.get("af") or 30, "H": st.get("h_approx", 18), "hole": st.get("hole") or 0, "color": "#667799"})
                        viewer_path = render(hex_models, os.path.join(RESULTS_DIR, f"{fname}_3d.html"),
                                           f"{product_name} | {material}", "hex_nut")
                        result["viewer_path"] = viewer_path
                        result["calc_force_tons"] = calc["force"]["force_tons"]
                        missing = []
                        if not H: missing.append("H")
                        if not hole: missing.append("孔径")
                        note = f"（{'、'.join(missing)}为估算值）" if missing else ""
                        result["summary"] += f" | 冷镦力≈{calc['force']['force_tons']}t{note} | 3D已生成"
                        print(f"  🎯 3D查看器: {viewer_path}")
                    except Exception as e:
                        print(f"  ⚠️ 3D生成失败: {e}")
            else:
                result["status"] = "failed"
                result["summary"] = "图纸识别失败，请确认照片清晰"

        elif category == "mold":
            analysis = analyze_mold(filepath)
            result["type"] = "模具评估"
            if analysis.get("success"):
                result["data"] = {
                    "mold_type": analysis.get("mold_type", ""),
                    "wear_level": analysis.get("wear_level", ""),
                    "recommendation": analysis.get("recommendation", ""),
                    "estimated_remaining_life": analysis.get("estimated_remaining_life", ""),
                    "issues": analysis.get("issues", []),
                }
                result["status"] = "ok"
                result["summary"] = f"{analysis.get('wear_level','?')} | {analysis.get('recommendation','?')}"
            else:
                result["status"] = "failed"
                result["summary"] = "模具识别失败"

        elif category == "defect":
            analysis = analyze_defect(filepath)
            result["type"] = "缺陷诊断"
            if analysis.get("success"):
                result["data"] = {
                    "defect_type": analysis.get("defect_type", ""),
                    "severity": analysis.get("severity", ""),
                    "location": analysis.get("location", ""),
                    "likely_causes": analysis.get("likely_causes", []),
                    "suggested_actions": analysis.get("suggested_actions", []),
                }
                result["status"] = "ok"
                result["summary"] = f"{analysis.get('defect_type','?')} | {analysis.get('severity','?')}"
            else:
                result["status"] = "failed"
                result["summary"] = "缺陷识别失败"

        else:  # screen
            from image_analyzer import analyze_screen
            analysis = analyze_screen(filepath)
            result["type"] = "屏幕读取"
            if analysis.get("success"):
                result["data"] = analysis.get("readings", {})
                result["status"] = "ok"
                result["summary"] = f"读到 {len(analysis.get('readings',{}))} 个参数"
            else:
                result["status"] = "failed"
                result["summary"] = "屏幕读取失败"

    except Exception as e:
        result["status"] = "error"
        result["summary"] = f"处理出错: {e}"
        print(f"  ❌ 处理失败: {e}")

    # 3. 保存结果
    result_path = os.path.join(RESULTS_DIR, f"{os.path.splitext(fname)[0]}.json")
    with open(result_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    # 4. 添加到总列表
    results = load_results()
    results.insert(0, result)
    save_results(results)

    # 5. 标记完成 + 桌面通知 + AI通知
    summary = result.get("summary", "处理完成")
    update_status(fname, "done", summary)

    # 桌面通知
    try:
        import subprocess as _sp
        ps_cmd = f'[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime] > $null;'
        _sp.run(['powershell', '-Command',
            f"Add-Type -AssemblyName System.Windows.Forms; "
            f"[System.Windows.Forms.MessageBox]::Show('{summary}', '冷镦助手 - {fname}')"],
            capture_output=True, timeout=5)
    except Exception:
        pass

    # AI通知文件（下次AI对话自动感知）
    notify_file = os.path.join(RESULTS_DIR, "_ai_notify.json")
    try:
        with open(notify_file, 'r', encoding='utf-8') as f:
            notifications = json.load(f)
    except Exception:
        notifications = []
    notifications.append({"file": fname, "summary": summary, "time": result["time"]})
    if len(notifications) > 20:
        notifications = notifications[-20:]
    with open(notify_file, 'w', encoding='utf-8') as f:
        json.dump(notifications, f, ensure_ascii=False)

    # 6. 移动原图到 processed
    dest = os.path.join(PROCESSED_DIR, fname)
    # 如果同名文件已存在，加时间戳
    if os.path.exists(dest):
        name, ext = os.path.splitext(fname)
        dest = os.path.join(PROCESSED_DIR, f"{name}_{datetime.now().strftime('%H%M%S')}{ext}")
    shutil.move(filepath, dest)

    return result


def scan_and_process():
    """扫描 incoming 目录，并发处理新照片"""
    ensure_dirs()

    files = os.listdir(INCOMING_DIR)
    images = []
    for f in files:
        fpath = os.path.join(INCOMING_DIR, f)
        if not os.path.isfile(fpath):
            continue
        ext = os.path.splitext(f)[1].lower()
        if ext not in IMAGE_EXTS:
            continue

        # 等文件写完
        if not is_file_ready(fpath):
            print(f"  ⚠️ {f} 文件未写完，跳过（下次再处理）")
            continue

        # MD5去重
        try:
            md5 = file_md5(fpath)
        except Exception:
            md5 = None
        if md5 and md5 in PROCESSED_HASHES:
            # 重复文件，直接移到 processed
            dest = os.path.join(PROCESSED_DIR, f)
            if os.path.exists(dest):
                os.remove(fpath)  # 已存在则删除
            else:
                shutil.move(fpath, dest)
            print(f"  🔄 {f} 重复照片，已跳过")
            continue

        if md5:
            PROCESSED_HASHES.add(md5)
        images.append(fpath)

    if not images:
        return 0

    print(f"\n{'='*50}")
    print(f"  📸 发现 {len(images)} 张新照片")
    print(f"{'='*50}")

    # 并发处理（最多2张同时，避免API限流）
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = {executor.submit(process_photo, p): p for p in images}
        for future in as_completed(futures):
            fpath = futures[future]
            try:
                result = future.result()
            except Exception as e:
                print(f"  ❌ {os.path.basename(fpath)}: {e}")
                continue
            status = result.get("status", "?")
            summary = result.get("summary", "")
            emoji = "✅" if status == "ok" else "❌"
            print(f"  {emoji} {result['type']}: {summary}")

    return len(images)


def watch_loop(interval=3):
    """持续监控 incoming 目录"""
    print("=" * 50)
    print("  📸 照片自动处理器")
    print(f"  监控目录: {INCOMING_DIR}")
    print(f"  把照片丢进来，自动识别处理")
    print(f"  按 Ctrl+C 停止")
    print("=" * 50)

    ensure_dirs()

    # 先处理已有照片
    n = scan_and_process()
    if n > 0:
        print(f"\n  已处理 {n} 张。继续监控中...")

    try:
        while True:
            time.sleep(interval)
            scan_and_process()
    except KeyboardInterrupt:
        print("\n\n  照片处理器已停止")


if __name__ == "__main__":
    if "--once" in sys.argv:
        n = scan_and_process()
        print(f"\n处理了 {n} 张照片")
    else:
        watch_loop()
