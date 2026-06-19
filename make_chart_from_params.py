"""
从产品参数一键生成工序图（计算器 + DXF模板联动）
===================================================

用法 1 (Python):
  from make_chart_from_params import product_to_chart
  product_to_chart(S=18.90, H=15.70, hole=10.20, name="M16螺母", ...)

用法 2 (命令行):
  python make_chart_from_params.py S=18.90 H=15.70 hole=10.20

输出: D:/cold_heading_die/output/<产品名>_Process.dxf
"""

import sys
import os
import math

sys.path.insert(0, r"D:\cold_heading_die")

import ezdxf
from templates import (
    setup_layers, setup_text_style, setup_dim_style,
    draw_frame, draw_title_block,
    ProductInfo, StationData, ChartConfig,
    generate_process_chart,
)
from process_calculator import calculate, MACHINES


def product_to_chart(
    S, H, hole,
    cbore=0, cbore_depth=0,
    material="ML08AL",
    product_name="螺母",
    drawing_no="",
    company="",
    machine="CNP-276S",
    output_dir=None,
):
    """
    从产品参数 → 计算工艺 → 生成DXF工序图。

    必填参数:
      S:    六方对边 (mm)
      H:    产品高度 (mm)
      hole: 通孔直径 (mm)

    可选参数:
      cbore:      沉孔直径 (mm)
      cbore_depth: 沉孔深度 (mm)
      material:   材料牌号
      product_name: 产品名称
      drawing_no:  图号
      company:     公司名称
      machine:     机器型号
      output_dir:  输出目录 (默认 D:/cold_heading_die/output)

    返回: (dxf_path, calc_result)
    """
    # 1. 计算工艺参数
    print(f"[Calc] 计算 {product_name} 工艺参数...")
    calc = calculate(
        product_S=S, product_H=H, product_hole=hole,
        product_cbore=cbore, product_cbore_depth=cbore_depth,
        material=material, machine_name=machine,
    )

    # 检查约束
    if not calc["validation"]["ok"]:
        errors = calc["validation"]["errors"]
        print(f"[Warning] 约束不通过:")
        for e in errors:
            print(f"  - {e}")
        print("  继续生成图纸（但请核实参数）")

    # 2. 创建 DXF
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()

    # 设置标准
    layers = setup_layers(doc)
    setup_text_style(doc)
    setup_dim_style(doc)

    # 图框 + 标题栏
    machine_info = MACHINES.get(machine, MACHINES["CNP-276S"])
    weight_est = round(calc["product"]["volume"] * 7.85 / 1000, 2)  # 钢铁密度 7.85g/cm³

    if not drawing_no:
        drawing_no = f"{product_name}-{S:.0f}x{H:.0f}"

    product_info = ProductInfo(
        company=company or "—",
        product_name=product_name,
        drawing_no=drawing_no,
        material=material,
        weight=f"{weight_est}g",
        scale="3:1",
        date="",
        revision="01",
    )

    sheet_w, sheet_h, left, bottom, right, top = draw_frame(msp, layers, sheet="A3")
    draw_title_block(msp, layers, product_info, sheet_w=sheet_w, sheet_h=sheet_h)

    # 3. 将计算器输出转为 StationData 列表
    stations = []
    for st in calc["stations"]:
        dims_parts = []
        if st["af"]:
            dims_parts.append(f"S={st['af']:.2f}")
        if st["hole"]:
            dims_parts.append(f"φ{st['hole']:.2f}")
        if st.get("h_approx"):
            dims_parts.append(f"H≈{st['h_approx']:.2f}")

        stations.append(StationData(
            name=st["name"],
            desc=st["desc"],
            af=st["af"],
            hole=st["hole"],
            dims_text=", ".join(dims_parts),
            delta_s=st.get("delta_s"),
        ))

    # 4. 生成工序图
    config = ChartConfig(
        cols=3, rows=2,
        title_height=12,
        tech_height=45,
    )
    generate_process_chart(msp, layers, product_info, stations, config)

    # 5. 在技术要求区加入计算参数
    tech_y = bottom - config.tech_height + 5
    tech_x = left + 3
    wire_info = calc["wire"]
    upset_info = calc["upset"]
    force_info = calc["force"]

    extra_tech = [
        f"线材: φ{wire_info['wire_dia']}mm × L{wire_info['cutoff_len']}mm",
        f"镦锻比 S={upset_info['upset_ratio']} (需{upset_info['upset_times']}次)",
        f"估算冷镦力: {force_info['force_tons']}吨 (机器{machine_info['name']}: {machine_info['max_force_tons']}吨)",
    ]
    for i, line in enumerate(extra_tech):
        msp.add_text(line, dxfattribs={
            "layer": layers.文字, "height": 2.2,
            "insert": (tech_x, tech_y - (8 + i) * 5.5),
        })

    # 6. 保存
    if output_dir is None:
        output_dir = r"D:\cold_heading_die\output"
    os.makedirs(output_dir, exist_ok=True)

    dxf_path = os.path.join(output_dir, f"{drawing_no}_Process.dxf")
    doc.saveas(dxf_path)

    print(f"[OK] DXF saved: {dxf_path}")
    print(f"     Stations: {len(stations)}")
    print(f"     Wire: φ{wire_info['wire_dia']}mm × {wire_info['cutoff_len']}mm")
    print(f"     Force: {force_info['force_tons']}t / {machine_info['max_force_tons']}t "
          f"({force_info['force_tons']/machine_info['max_force_tons']*100:.1f}%)")

    return dxf_path, calc


def parse_args():
    """解析命令行参数: key=value 格式"""
    params = {}
    for arg in sys.argv[1:]:
        if '=' in arg:
            k, v = arg.split('=', 1)
            # 尝试转为数字
            try:
                v = float(v)
                if v == int(v):
                    v = int(v)
            except ValueError:
                pass
            params[k] = v
    return params


if __name__ == "__main__":
    params = parse_args()

    if 'S' not in params or 'H' not in params or 'hole' not in params:
        print("用法: python make_chart_from_params.py S=18.90 H=15.70 hole=10.20 [name=M16螺母]")
        print("      S = 六方对边(mm), H = 产品高度(mm), hole = 通孔直径(mm)")
        print()
        print("运行DL-16示例...")
        params = {"S": 18.90, "H": 15.70, "hole": 10.20, "cbore": 14.55,
                  "cbore_depth": 2.37, "material": "ML08AL", "name": "公制卡套螺帽ML-16"}

    product_to_chart(
        S=float(params.get('S', 18.9)),
        H=float(params.get('H', 15.7)),
        hole=float(params.get('hole', 10.2)),
        cbore=float(params.get('cbore', 0)),
        cbore_depth=float(params.get('cbore_depth', 0)),
        material=str(params.get('material', 'ML08AL')),
        product_name=str(params.get('name', '螺母')),
        drawing_no=str(params.get('drawing', '')),
        company=str(params.get('company', '')),
        machine=str(params.get('machine', 'CNP-276S')),
    )
