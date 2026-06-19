"""
全流程一键生成 v1.0
====================
图片/参数 → 计算 → DXF → 3D模型 → 查看器 → HTML报告

用法:
  # 从参数直接生成
  python full_pipeline.py S=18.90 H=15.70 hole=10.20 name=DL-16

  # 从图片生成（先读图再算）
  python full_pipeline.py image=图纸照片.jpg
"""

import os, sys, json

sys.path.insert(0, r"D:\cold_heading_die")

from process_calculator import calculate
from generate_report import generate_html_report
from make_chart_from_params import product_to_chart
from gen_3d_parametric import generate_from_calculator
from build_standalone_viewer import build as build_viewer


def run_full_pipeline(
    S, H, hole,
    cbore=0, cbore_depth=0,
    material="ML08AL",
    product_name="产品",
    drawing_no="",
    company="",
    machine="CNP-276S",
    image_path=None,
):
    """
    一键全流程：计算 → DXF → 3D → 查看器 → HTML报告

    返回: {"report": report_path, "dxf": dxf_path, "viewer": viewer_path}
    """
    out_dir = r"D:\cold_heading_die\output"
    os.makedirs(out_dir, exist_ok=True)

    print("=" * 60)
    print(f"  全流程生成: {product_name}")
    print(f"  S={S} H={H} hole={hole} material={material}")
    print("=" * 60)

    # 如果有图片，先读图
    if image_path and os.path.exists(image_path):
        print("\n[1/5] 图片分析...")
        from image_analyzer import analyze_drawing
        result = analyze_drawing(image_path)
        if result.get("success"):
            S_read = result.get("S")
            H_read = result.get("H")
            hole_read = result.get("hole")
            # 只替换成功读取的值，保留手动输入作为fallback
            if S_read is not None: S = S_read
            if H_read is not None: H = H_read
            if hole_read is not None: hole = hole_read
            if result.get("cbore") is not None: cbore = result["cbore"]
            if result.get("cbore_depth") is not None: cbore_depth = result["cbore_depth"]
            if result.get("material"): material = result["material"]
            print(f"  识别结果: S={S} H={H} hole={hole}")
            # 低置信度提醒
            if result.get("needs_confirm"):
                print(f"  ⚠️ 识别置信度较低，请核对: {result.get('confirm_message', '')}")
        else:
            print(f"  ⚠️ 图片分析失败: {result.get('error', '未知')}")
            print(f"  将使用手动输入的参数继续")

    # Step 1: 计算
    print("\n[1/5] 工艺计算...")
    calc = calculate(
        product_S=S, product_H=H, product_hole=hole,
        product_cbore=cbore, product_cbore_depth=cbore_depth,
        material=material, machine_name=machine,
    )
    if not calc["validation"]["ok"]:
        for e in calc["validation"]["errors"]:
            print(f"  ⚠️ {e}")

    # Step 2: DXF
    print("\n[2/5] 生成 DXF 工序图...")
    dxf_path, _ = product_to_chart(
        S=S, H=H, hole=hole, cbore=cbore, cbore_depth=cbore_depth,
        material=material, product_name=product_name,
        drawing_no=drawing_no, company=company, machine=machine,
    )

    # Step 3: 3D 模型
    print("\n[3/5] 生成 3D 模型...")
    model_dir = os.path.join(out_dir, "3d_models")
    gen_results = generate_from_calculator(calc, model_dir, product_name)

    # Step 4: 3D 查看器
    print("\n[4/5] 生成 3D 查看器...")
    try:
        viewer_path = build_viewer()
    except Exception as e:
        print(f"  ⚠️ 3D查看器生成失败: {e}，跳过")
        viewer_path = None

    # Step 5: HTML 报告
    print("\n[5/5] 生成 HTML 报告...")
    report_path = generate_html_report(
        calc,
        product_name=product_name,
        viewer_path=viewer_path,
        dxf_path=dxf_path,
    )

    print("\n" + "=" * 60)
    print("  ✅ 全流程完成!")
    print(f"  📊 报告: {report_path}")
    print(f"  📐 DXF:  {dxf_path}")
    print(f"  🔮 3D:   {viewer_path}")
    print("=" * 60)

    # 打开报告 (用 Chrome)
    from browser_open import open_in_browser
    open_in_browser(report_path)

    return {
        "report": report_path,
        "dxf": dxf_path,
        "viewer": viewer_path,
        "calc": calc,
    }


def parse_args():
    params = {}
    for arg in sys.argv[1:]:
        if '=' in arg:
            k, v = arg.split('=', 1)
            try:
                v = float(v)
                if v == int(v): v = int(v)
            except ValueError:
                pass
            params[k] = v
    return params


if __name__ == "__main__":
    args = parse_args()

    if "image" in args:
        # 图片模式
        image_path = args["image"]
        if not os.path.exists(image_path):
            print(f"[ERROR] Image not found: {image_path}")
            sys.exit(1)
        # 设置默认值（图片识别失败时的fallback）
        S = float(args.get("S", 18.9))
        H = float(args.get("H", 15.7))
        hole = float(args.get("hole", 10.2))
        cbore = float(args.get("cbore", 0))
        cbore_depth = float(args.get("cbore_depth", 0))
        product_name = str(args.get("name", "产品"))
        run_full_pipeline(
            S, H, hole, cbore, cbore_depth,
            product_name=product_name,
            image_path=image_path,
        )
    elif "S" in args and "H" in args and "hole" in args:
        # 参数模式
        run_full_pipeline(
            S=float(args["S"]),
            H=float(args["H"]),
            hole=float(args["hole"]),
            cbore=float(args.get("cbore", 0)),
            cbore_depth=float(args.get("cbore_depth", 0)),
            material=str(args.get("material", "ML08AL")),
            product_name=str(args.get("name", "产品")),
            drawing_no=str(args.get("drawing", "")),
            company=str(args.get("company", "")),
            machine=str(args.get("machine", "CNP-276S")),
        )
    else:
        print("用法:")
        print("  从参数: python full_pipeline.py S=18.90 H=15.70 hole=10.20 name=产品名")
        print("  从图片: python full_pipeline.py image=图纸.jpg S=18.9 H=15.7 hole=10.2")
        print()
        print("运行 DL-16 示例...")
        run_full_pipeline(
            S=18.90, H=15.70, hole=10.20,
            cbore=14.55, cbore_depth=2.37,
            material="ML08AL", product_name="DL-16 公制卡套螺帽",
        )
