"""
冷镦工序图 · 主生成器
======================
将图层、图框、图形基元组合成完整的六工位冷镦成形工序图。

使用:
    from templates.process_chart import (
        StationData, ChartConfig, ProductInfo,
        generate_process_chart,
    )

    stations = [
        StationData(name="#1D", desc="初成形", ...),
        ...
    ]
    generate_process_chart(doc, msp, layers, product_info, stations)
"""

from dataclasses import dataclass, field
from typing import List, Optional, Tuple
import math

from .shapes import (
    draw_hex_flat_top, draw_centerline_cross,
    draw_hole, draw_dim_s, draw_dim_e, draw_dim_hole,
    draw_dim_delta, draw_process_arrow,
    draw_station_label, draw_extra_dims,
    draw_section_rect, draw_internal_step,
)
from .gb_frame import ProductInfo


# ============================================================
# 工位数据结构
# ============================================================
@dataclass
class StationData:
    """单个工位的完整数据"""
    name: str                  # 工位号, 如 "#1D"
    desc: str = ""             # 工位描述, 如 "初成形"
    af: Optional[float] = None # 对边距 S (mm), #1D 可能为 None
    hole: Optional[float] = None  # 孔径 (mm)
    dims_text: str = ""        # 附加尺寸文本, 如 "17.40/11.87/6.13"
    delta_s: Optional[float] = None  # 变形量 ΔS, 第一个工位通常为 None
    # 侧视图相关
    section_w: Optional[float] = None  # 截面宽度
    section_h: Optional[float] = None  # 截面高度
    inner_d: Optional[float] = None    # 内部台阶直径


# ============================================================
# 图表配置
# ============================================================
@dataclass
class ChartConfig:
    """工序图布局配置"""
    # 网格
    cols: int = 3
    rows: int = 2
    # 绘图区偏移 (相对于图框内)
    margin_left: float = 5
    margin_top: float = 10
    # 标题区高度
    title_height: float = 15
    # 技术要去区高度
    tech_height: float = 45
    # 标题栏上方空间
    tb_top_margin: float = 5
    # 工位格最小间距
    cell_gap_x: float = 5
    cell_gap_y: float = 5
    # 是否画侧视图
    draw_side_views: bool = False
    # 侧视图区高度
    side_view_height: float = 60


# ============================================================
# 技术要求文本 (JB/T 4213-2014)
# ============================================================
DEFAULT_TECH_REQUIREMENTS = [
    "技术要求：",
    "1. 六角对边按工位逐步成形，每步变形量 ≤0.1mm；",
    "2. 孔部同轴度 ≤0.05mm（GB/T 1184-K 级）；",
    "3. 棱角清晰无毛刺，模腔表面粗糙度 Ra0.4μm；",
    "4. 未注线性尺寸公差按 GB/T 1804-m 级，角度公差按 GB/T 1804-m 级；",
    "5. 未注形位公差按 GB/T 1184-K 级；",
    "6. 模具材料：模芯 Cr12MoV(58~62HRC)，模套 60Si2Mn(42~48HRC)；",
    "7. 成品检验按 JB/T 4213-2014 执行。",
]


# ============================================================
# 主生成函数
# ============================================================
def generate_process_chart(msp, layers, product_info: ProductInfo,
                           stations: List[StationData],
                           config: Optional[ChartConfig] = None,
                           plot_area: Optional[Tuple[float, float, float, float]] = None):
    """
    生成完整冷镦工序图。

    参数:
        msp: ezdxf modelspace
        layers: LayerNames 对象
        product_info: 产品信息
        stations: 各工位数据列表 (通常6个)
        config: 布局配置 (默认 ChartConfig())
        plot_area: 绘图区域 (left, bottom, right, top)
                   如果不提供则自动从图框计算

    返回: 生成的工位格信息列表 [(cx, cy, x0, y0, x1, y1), ...]
    """
    if config is None:
        config = ChartConfig()

    n_stations = len(stations)
    cols = config.cols
    rows = config.rows

    # 绘图区
    if plot_area is None:
        # 默认 A3 图框内部
        from .gb_frame import BIND_MARGIN, OTHER_MARGIN, TB_HEIGHT
        left = BIND_MARGIN + config.margin_left
        bottom = OTHER_MARGIN + TB_HEIGHT + config.tb_top_margin + config.tech_height
        right = 420 - OTHER_MARGIN - config.margin_left
        top = 297 - OTHER_MARGIN - config.margin_top - config.title_height
    else:
        left, bottom, right, top = plot_area

    # 可用绘图宽高
    avail_w = right - left
    avail_h = top - bottom

    # 每个格子的尺寸
    cell_w = (avail_w - (cols - 1) * config.cell_gap_x) / cols
    cell_h = (avail_h - (rows - 1) * config.cell_gap_y) / rows

    cell_info = []  # 返回每个格子的位置信息

    for idx, st in enumerate(stations):
        r = idx // cols
        c = idx % cols

        # 格子边界
        x0 = left + c * (cell_w + config.cell_gap_x)
        y0 = bottom + (rows - 1 - r) * (cell_h + config.cell_gap_y)
        x1 = x0 + cell_w
        y1 = y0 + cell_h

        # 格子中心
        cx = x0 + cell_w / 2
        cy = y0 + cell_h / 2

        cell_info.append((cx, cy, x0, y0, x1, y1))

        # --- 工位标签 (左上角) ---
        draw_station_label(msp, layers, x0 + 2, y1 - 6, st.name, st.desc)

        # --- 中心线 ---
        # 如果有六角就用六角外接圆半径，否则用估计值
        if st.af:
            cl_radius = st.af / math.sqrt(3) * 1.3
        else:
            cl_radius = 10  # #1D 没有六角，用估计值
        draw_centerline_cross(msp, layers, cx, cy, cl_radius, cl_radius)

        # --- 六角轮廓 ---
        if st.af:
            af_val = st.af
            draw_hex_flat_top(msp, layers, cx, cy, af_val, draw_ac_circle=True)
            draw_dim_s(msp, layers, cx, cy, af_val)
            draw_dim_e(msp, layers, cx, cy, af_val)

        # --- 中心孔 ---
        if st.hole:
            draw_hole(msp, layers, cx, cy, st.hole)
            draw_dim_hole(msp, layers, cx, cy, st.hole)

        # --- 变形量 (右上角) ---
        if st.delta_s is not None:
            draw_dim_delta(msp, layers, x1 - 18, y0 + 3, st.delta_s)

        # --- 附加尺寸 (左下角) ---
        if st.dims_text:
            draw_extra_dims(msp, layers, x0 + 2, y0 + 2, st.dims_text)

        # --- 工序流向箭头 (同行相邻工位之间) ---
        if c < cols - 1 and idx < n_stations - 1:
            arrow_from = x1 - 3
            arrow_to = x1 + 8
            draw_process_arrow(msp, layers, arrow_from, cy, arrow_to)

    # --- 图纸标题 (顶部居中) ---
    title = f"{product_info.product_name}  六工位冷镦成形工序图"
    title_x = (left + right) / 2
    title_y = top + config.title_height / 2
    title_entity = msp.add_text(title, dxfattribs={
        "layer": layers.文字, "height": 6.0,
        "insert": (title_x, title_y),
    })
    # 设置居中对齐 (DXF group 72 = 1 for horizontal center)
    title_entity.dxf.halign = 1
    title_entity.dxf.align_point = (title_x, title_y)

    # --- 技术要求 (左下角) ---
    tech_x = left + 3
    tech_y = bottom - config.tech_height + 20
    for i, line in enumerate(DEFAULT_TECH_REQUIREMENTS):
        h = 3.5 if i == 0 else 2.5
        msp.add_text(line, dxfattribs={
            "layer": layers.文字, "height": h,
            "insert": (tech_x, tech_y - i * 5.5),
        })

    # --- 侧视图区 (可选) ---
    if config.draw_side_views:
        sv_y0 = bottom - config.tech_height - config.side_view_height - 5
        sv_w = avail_w / max(len(stations), 1)
        for idx, st in enumerate(stations):
            sv_cx = left + idx * sv_w + sv_w / 2
            sv_cy = sv_y0 + config.side_view_height / 2

            # 侧视图标签
            msp.add_text(f"侧视 {st.name}", dxfattribs={
                "layer": layers.文字, "height": 2.5,
                "insert": (sv_cx - 12, sv_y0 + config.side_view_height - 5),
            })

            # 简化的截面轮廓
            if st.section_w and st.section_h:
                draw_section_rect(msp, layers, sv_cx, sv_cy,
                                  st.section_w, st.section_h)
            # 内部台阶 (虚线)
            if st.inner_d:
                iw = st.inner_d / 2
                draw_internal_step(msp, layers, sv_cx - iw, sv_cx + iw, sv_cy)

    return cell_info
