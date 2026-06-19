"""
冷镦工序图生成入口
==================
用法: 修改下方 PRODUCT 和 STATIONS 数据，然后运行:
    python make_chart.py

输出: D:/cold_heading_die/output/<图号>_Process.dxf
"""

import sys
import os

# 确保能找到 templates 包
sys.path.insert(0, r"D:\cold_heading_die")

import ezdxf
from templates import (
    setup_layers, setup_text_style, setup_dim_style,
    draw_frame, draw_title_block,
    ProductInfo, StationData, ChartConfig,
    generate_process_chart,
)

# ============================================================
# ★ 修改这里来生成不同产品的工序图 ★
# ============================================================

# --- 产品信息 ---
PRODUCT = ProductInfo(
    company="宁波安拓实业有限公司",
    product_name="公制卡套螺帽 ML-16",
    drawing_no="HML-16AM",
    material="ML08AL",
    weight="20.019g",
    scale="3:1",
    date="2017.07.01",
    revision="03",
)

# --- 工位数据 ---
# af=对边 S, hole=孔径, delta_s=变形量, dims_text=附加尺寸
STATIONS = [
    StationData(
        name="#1D", desc="初成形",
        af=None,            # 第一工位尚未成形六角
        hole=9.0,
        dims_text="φ17.40, 11.87, 6.13, 3.58, 120°",
        delta_s=None,       # 第一工位无变形量
    ),
    StationData(
        name="#2D", desc="预成形",
        af=18.40,
        hole=9.0,
        dims_text="10.44, 7.91, 110°",
        delta_s=None,       # 与前一工位无可比性(#1D无六角)
    ),
    StationData(
        name="#3D", desc="成形中",
        af=18.65,
        hole=8.0,
        dims_text="10.70, 5.35, 120°, 90°",
        delta_s=0.25,       # 18.65 - 18.40
    ),
    StationData(
        name="#4D", desc="精整",
        af=18.75,
        hole=18.00,
        dims_text="10.25, 14.82, 3.25 (固定环)",
        delta_s=0.10,
    ),
    StationData(
        name="#5D", desc="半精整",
        af=18.85,
        hole=14.55,
        dims_text="11.60, 14.82, 6.18, 3.0",
        delta_s=0.10,
    ),
    StationData(
        name="#6D", desc="成品工位",
        af=18.90,
        hole=10.20,
        dims_text="φ10.20, 2.37, 15.70",
        delta_s=0.05,
    ),
]

# ============================================================
# 生成图纸
# ============================================================
def main():
    # --- 创建文档 ---
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()

    # --- 设置标准 ---
    layers = setup_layers(doc)
    setup_text_style(doc)
    setup_dim_style(doc)

    # --- 图框 + 标题栏 ---
    sheet_w, sheet_h, left, bottom, right, top = draw_frame(msp, layers, sheet="A3")
    draw_title_block(msp, layers, PRODUCT, sheet_w=sheet_w, sheet_h=sheet_h)

    # --- 工序图 ---
    config = ChartConfig(
        cols=3, rows=2,
        title_height=12,
        tech_height=45,
    )
    generate_process_chart(msp, layers, PRODUCT, STATIONS, config)

    # --- 保存 ---
    out_dir = r"D:\cold_heading_die\output"
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"{PRODUCT.drawing_no}_Process.dxf")
    doc.saveas(out_path)
    print(f"[OK] Process chart saved: {out_path}")
    print(f"     Product: {PRODUCT.product_name}")
    print(f"     Drawing: {PRODUCT.drawing_no}")
    print(f"     Sheet: A3 landscape (420x297)")
    print(f"     Stations: {len(STATIONS)}")
    print(f"     Standards: GB/T 14665 / GB/T 14689 / JB/T 4213")

    return out_path


if __name__ == "__main__":
    main()
