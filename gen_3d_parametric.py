"""
参数化 3D 模型生成器 v2.0
==========================
从工艺参数自动生成六工位冷镦产品的 3D 模型。

输入: 工艺计算结果（来自 process_calculator）
输出: STL (网页展示) + STEP (CAD) + 查看器 HTML

用法:
  from gen_3d_parametric import generate_all_stations
  generate_all_stations(calc_result, output_dir)

  # 或命令行
  python gen_3d_parametric.py S=18.90 H=15.70 hole=10.20
"""

import os
import math
import sys
import json

# cadquery 导入
try:
    import cadquery as cq
    HAS_CQ = True
except ImportError:
    HAS_CQ = False
    print("[WARNING] cadquery not available, 3D generation disabled")

try:
    import trimesh
    HAS_TRIMESH = True
except ImportError:
    HAS_TRIMESH = False


# ============================================================
# 单工位建模
# ============================================================
def make_hex_nut(S, H, hole, cbore=0, cbore_depth=0,
                  chamfer_top=True, chamfer_angle=30):
    """
    生成一个六角螺母的 3D 模型。

    参数:
        S:            对边距 (mm)
        H:            高度 (mm)
        hole:         通孔直径 (mm)
        cbore:        沉孔直径 (mm, 0=无)
        cbore_depth:  沉孔深度 (mm)
        chamfer_top:  顶部是否倒角
        chamfer_angle: 倒角角度 (度)

    返回: cadquery Workplane 对象
    """
    if not HAS_CQ:
        return None

    R = S / math.sqrt(3)

    # 1. 六角柱体
    body = (
        cq.Workplane("XY")
        .polygon(6, R, circumscribed=False)
        .extrude(H)
    )

    # 2. 中心通孔
    if hole > 0:
        body = (
            body
            .faces(">Z").workplane()
            .circle(hole / 2)
            .cutThruAll()
        )

    # 3. 沉孔 (顶部)
    if cbore > 0 and cbore_depth > 0:
        body = (
            body
            .faces(">Z").workplane()
            .circle(cbore / 2)
            .cutBlind(-cbore_depth)
        )

    # 4. 顶部倒角 (可选)
    if chamfer_top:
        chamfer_w = (S / math.sqrt(3) * 2 - hole) / 2 * 0.3
        if chamfer_w > 0.3:
            try:
                body = (
                    body
                    .faces(">Z").workplane()
                    .polygon(6, R - chamfer_w * 0.5, circumscribed=False)
                    .extrude(-chamfer_w * 0.8, combine="cut")
                )
            except Exception:
                pass  # chamfer失败不影响主体

    return body


def make_round_billet(dia, H, hole=0):
    """生成圆柱形坯料 (#1D 整形后)"""
    if not HAS_CQ:
        return None

    body = (
        cq.Workplane("XY")
        .circle(dia / 2)
        .extrude(H)
    )

    if hole > 0:
        body = (
            body
            .faces(">Z").workplane()
            .circle(hole / 2)
            .cutThruAll()
        )

    return body


def make_ball_preform(S_hex, H, hole=0, cone_angle=100):
    """
    生成镦球形坯料 (#2D)
    近似为鼓形：六角坯 + 上下锥面
    """
    if not HAS_CQ:
        return None

    R = S_hex / math.sqrt(3)
    cone_depth = H * 0.2  # 锥面深度

    body = (
        cq.Workplane("XY")
        .polygon(6, R, circumscribed=False)
        .extrude(H)
    )

    # 顶部锥面
    if cone_depth > 0.5:
        try:
            cone_r = R - cone_depth * math.tan(math.radians((180 - cone_angle) / 2))
            if cone_r > 1:
                body = (
                    body
                    .faces(">Z").workplane()
                    .circle(cone_r)
                    .extrude(-cone_depth, combine="cut")
                )
                body = (
                    body
                    .faces("<Z").workplane()
                    .circle(cone_r)
                    .extrude(cone_depth, combine="cut")
                )
        except Exception:
            pass

    if hole > 0:
        body = (
            body
            .faces(">Z").workplane()
            .circle(hole / 2)
            .cutThruAll()
        )

    return body


# ============================================================
# 批量生成
# ============================================================
def generate_all_stations(station_params: list, output_dir: str,
                          product_name: str = "product",
                          formats=("stl", "step")):
    """
    批量生成所有工位的 3D 模型。

    参数:
        station_params: 工位参数列表，每个元素:
            {"name": "#1D", "af": None, "hole": 9.0, "h_approx": 11.87}
        output_dir: 输出目录
        product_name: 产品名（用于文件命名）
        formats: 输出格式 ("stl", "step")

    返回:
        [{"name": "#1D", "stl": "path.stl", "step": "path.step"}, ...]
    """
    if not HAS_CQ:
        print("[ERROR] cadquery not available")
        return []

    os.makedirs(output_dir, exist_ok=True)
    results = []

    for i, st in enumerate(station_params):
        name = st.get("name", f"#{(i+1)}D")
        S = st.get("af")
        H = st.get("h_approx", 10)
        hole = st.get("hole") or 0
        cbore = st.get("cbore") or 0
        cbore_depth = st.get("cbore_depth") or 0

        # 选择建模策略
        if i == 0 or S is None:
            # #1D: 圆柱坯料
            body = make_round_billet(dia=st.get("af") or S or 18, H=H, hole=hole)
        elif i == 1:
            # #2D: 镦球形
            body = make_ball_preform(S_hex=S, H=H, hole=hole)
        else:
            # #3D~#6D: 六角螺母
            body = make_hex_nut(S=S, H=H, hole=hole,
                                cbore=cbore, cbore_depth=cbore_depth,
                                chamfer_top=(i >= 5))  # 最后工位加倒角

        if body is None:
            results.append({"name": name, "error": "generation failed"})
            continue

        # 导出
        safe_name = name.replace("#", "").replace(" ", "_")

        files = {}
        if "step" in formats:
            step_path = os.path.join(output_dir, f"{product_name}_{safe_name}.step")
            cq.exporters.export(body, step_path)
            files["step"] = step_path

        if "stl" in formats:
            stl_path = os.path.join(output_dir, f"{product_name}_{safe_name}.stl")
            cq.exporters.export(body, stl_path)
            files["stl"] = stl_path

        results.append({
            "name": name,
            "S": S,
            "H": H,
            "hole": hole,
            **files,
        })
        print(f"  [OK] {name}: {' | '.join(files.values())}")

    # 保存参数摘要
    summary_path = os.path.join(output_dir, f"{product_name}_3d_summary.json")
    summary = [{"name": r["name"], "S": r.get("S"), "H": r.get("H"),
                "hole": r.get("hole")} for r in results if "S" in r]
    with open(summary_path, 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    return results


def generate_from_calculator(calc_result: dict, output_dir: str,
                              product_name: str = "product"):
    """
    从 process_calculator 的输出来生成 3D 模型。

    参数:
        calc_result: process_calculator.calculate() 的返回值
        output_dir: 输出目录
        product_name: 产品名称
    """
    stations = calc_result.get("stations", [])
    if not stations:
        print("[ERROR] No station data in calc result")
        return []

    return generate_all_stations(stations, output_dir, product_name)


# ============================================================
# 命令行
# ============================================================
if __name__ == "__main__":
    # 默认用 DL-16 测试
    params = {"S": 18.90, "H": 15.70, "hole": 10.20,
              "cbore": 14.55, "cbore_depth": 2.37}

    for arg in sys.argv[1:]:
        if '=' in arg:
            k, v = arg.split('=', 1)
            try: v = float(v)
            except: pass
            params[k] = v

    # 快速生成测试用的6个工位参数
    stations = [
        {"name": "#1D", "af": None, "hole": 9.0, "h_approx": 11.87},
        {"name": "#2D", "af": 18.40, "hole": 9.0, "h_approx": 10.44},
        {"name": "#3D", "af": 18.65, "hole": 8.0, "h_approx": 10.70},
        {"name": "#4D", "af": 18.75, "hole": 18.00, "h_approx": 14.82,
         "cbore": 18.00, "cbore_depth": 3.25},
        {"name": "#5D", "af": 18.85, "hole": 14.55, "h_approx": 14.82,
         "cbore": 14.55, "cbore_depth": 6.18},
        {"name": "#6D", "af": 18.90, "hole": 10.20, "h_approx": 15.70,
         "cbore": 14.55, "cbore_depth": 2.37},
    ]

    out_dir = r"D:\cold_heading_die\output\3d_models"
    print(f"Generating 3D models → {out_dir}")
    results = generate_all_stations(stations, out_dir, "HML-16AM")
    print(f"\nDone: {len(results)} models generated")
