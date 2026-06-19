"""
AutoCAD 联动工具 (稳健版)
==========================
两种方式打开 DXF:
  1. os.startfile() — 最简单，100%可靠
  2. COM脚本 — 打开+自动缩放

用法:
  python acad_open.py <dxf文件路径>
  python acad_open.py  # 默认打开最新生成的工序图
"""

import os
import sys
import glob
import time
import tempfile


def open_with_startfile(dxf_path):
    """方式1: Windows默认程序打开 (最可靠)"""
    if not os.path.exists(dxf_path):
        print(f"[ERROR] File not found: {dxf_path}")
        return False

    os.startfile(dxf_path)
    print(f"[OK] Opened with default program: {os.path.basename(dxf_path)}")
    return True


def open_with_script(dxf_path, auto_zoom=True):
    """
    方式2: 生成 .scr 脚本文件，AutoCAD打开后自动执行缩放

    AutoCAD脚本文件格式: 每行一个命令，空格代替回车
    """
    if not os.path.exists(dxf_path):
        print(f"[ERROR] File not found: {dxf_path}")
        return False

    # 生成脚本
    scr_lines = [
        f'_.OPEN "{dxf_path}"',
    ]
    if auto_zoom:
        scr_lines.extend([
            'ZOOM E',
            'REGEN',
            '_.QSAVE',  # 保存为 .dwg 格式
        ])

    scr_path = dxf_path.replace('.dxf', '_open.scr')
    with open(scr_path, 'w', encoding='ascii') as f:
        f.write('\n'.join(scr_lines))

    # 用 AutoCAD 打开脚本 (如果 AutoCAD 是 .scr 的默认程序)
    os.startfile(scr_path)
    print(f"[OK] Script opened: {os.path.basename(scr_path)}")

    # 清理脚本 (等几秒让AutoCAD读完)
    time.sleep(3)
    try:
        os.remove(scr_path)
    except:
        pass

    return True


def open_latest_chart():
    """打开 output 目录下最新的工序图 DXF"""
    output_dir = r"D:\cold_heading_die\output"
    dxf_files = glob.glob(os.path.join(output_dir, "*_Process.dxf"))
    if not dxf_files:
        print("[ERROR] No process chart DXF found in output/")
        return False

    latest = max(dxf_files, key=os.path.getmtime)
    print(f"Latest chart: {os.path.basename(latest)}")
    return open_with_startfile(latest)


# ============================================================
if __name__ == "__main__":
    if len(sys.argv) > 1:
        dxf_path = sys.argv[1]
    else:
        # 默认：打开最新的工序图
        output_dir = r"D:\cold_heading_die\output"
        dxf_files = glob.glob(os.path.join(output_dir, "*_Process.dxf"))
        if dxf_files:
            dxf_path = max(dxf_files, key=os.path.getmtime)
        else:
            print("No DXF files found. Run make_chart.py first.")
            sys.exit(1)

    print(f"Opening: {os.path.basename(dxf_path)}")
    open_with_startfile(dxf_path)
