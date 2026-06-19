"""
冷镦工序图 · 图形基元
=====================
六边形、中心线、孔、剖面、箭头、标注等可复用绘图函数。

所有函数签名统一: 前两个参数是 (msp, layers)

使用:
    from templates.shapes import (
        draw_hex_flat_top, draw_centerline_cross,
        draw_hole, draw_dim_s, draw_dim_e,
        draw_process_arrow, draw_section_rect
    )
"""

import math
from typing import List, Tuple, Optional


# ============================================================
# 六边形
# ============================================================
def hex_vertices_flat(cx: float, cy: float, af: float) -> List[Tuple[float, float]]:
    """
    平边六边形顶点 (上下两边水平)。

    坐标系统: 上下两条边水平，左右为尖角。
    这是螺母冷镦最常用的视角。

        cx,cy = 中心坐标
        af = 对边距 (flat-to-flat)

    返回: [(x0,y0), (x1,y1), ..., (x5,y5)]
    """
    R = af / math.sqrt(3)  # 外接圆半径
    verts = []
    for i in range(6):
        # 从30°开始，每60°一个顶点。这样上下边水平。
        a = math.pi / 6 + i * math.pi / 3
        verts.append((cx + R * math.cos(a), cy + R * math.sin(a)))
    return verts


def draw_hex_flat_top(msp, layers, cx: float, cy: float, af: float,
                       draw_ac_circle: bool = True):
    """
    画平边六边形 (粗实线)，可选对角参考圆 (点画线)。

    参数:
        msp: modelspace
        layers: LayerNames
        cx, cy: 中心坐标
        af: 对边距
        draw_ac_circle: 是否画对角参考圆
    """
    verts = hex_vertices_flat(cx, cy, af)
    msp.add_lwpolyline(verts + [verts[0]], dxfattribs={"layer": layers.粗实线})

    if draw_ac_circle:
        ac = 2 * af / math.sqrt(3)  # 对角距 e = 2*af/√3
        msp.add_circle((cx, cy), ac / 2, dxfattribs={"layer": layers.点画线})


# ============================================================
# 中心线
# ============================================================
def _extend(val: float, half: float, extra: float = 3.0):
    """计算中心线延伸 (超出轮廓3mm)"""
    return half + extra


def draw_centerline_h(msp, layers, cx: float, cy: float, half_len: float,
                      extra: float = 3.0):
    """水平中心线 (点画线)，超出轮廓 extra mm"""
    ext = half_len + extra
    msp.add_line((cx - ext, cy), (cx + ext, cy),
                 dxfattribs={"layer": layers.点画线})


def draw_centerline_v(msp, layers, cx: float, cy: float, half_len: float,
                      extra: float = 3.0):
    """竖直中心线 (点画线)"""
    ext = half_len + extra
    msp.add_line((cx, cy - ext), (cx, cy + ext),
                 dxfattribs={"layer": layers.点画线})


def draw_centerline_cross(msp, layers, cx: float, cy: float,
                          half_w: float, half_h: float,
                          extra: float = 3.0):
    """十字中心线 (水平+竖直)"""
    draw_centerline_h(msp, layers, cx, cy, half_w, extra)
    draw_centerline_v(msp, layers, cx, cy, half_h, extra)


# ============================================================
# 孔
# ============================================================
def draw_hole(msp, layers, cx: float, cy: float, diameter: float):
    """
    画中心孔 (粗实线圆)。

    参数:
        diameter: 孔径 (不是半径)
    """
    r = diameter / 2.0
    msp.add_circle((cx, cy), r, dxfattribs={"layer": layers.粗实线})


# ============================================================
# 尺寸标注文字
# ============================================================
def draw_dim_s(msp, layers, cx: float, cy: float, af: float):
    """
    对边距标注: "S=18.90"。
    放置于六边形下方。
    """
    y = cy - af / 2 - 5
    msp.add_text(f"S={af:.2f}", dxfattribs={
        "layer": layers.尺寸标注, "height": 2.8,
        "insert": (cx - 12, y),
    })


def draw_dim_e(msp, layers, cx: float, cy: float, af: float):
    """
    对角距标注: "e=21.68"。
    放置于对边标注下方。
    """
    ac = 2 * af / math.sqrt(3)
    y = cy - af / 2 - 9
    msp.add_text(f"e={ac:.2f}", dxfattribs={
        "layer": layers.尺寸标注, "height": 2.5,
        "insert": (cx - 12, y),
    })


def draw_dim_hole(msp, layers, cx: float, cy: float, diameter: float,
                  offset_x: float = 0, offset_y: float = 0):
    """
    孔径标注: "φ10.20"。
    默认放在孔右侧稍上。
    """
    r = diameter / 2.0
    x = cx + r + 3 + offset_x
    y = cy + 2 + offset_y
    msp.add_text(f"φ{diameter:.2f}", dxfattribs={
        "layer": layers.尺寸标注, "height": 2.8,
        "insert": (x, y),
    })


def draw_dim_delta(msp, layers, x: float, y: float, delta_s: float):
    """
    变形量标注: "ΔS=0.05"。
    通常放在工位格右上角。
    """
    msp.add_text(f"ΔS={delta_s:.2f}", dxfattribs={
        "layer": layers.尺寸标注, "height": 2.5,
        "insert": (x, y),
    })


# ============================================================
# 工序流向箭头
# ============================================================
def draw_process_arrow(msp, layers,
                       x_from: float, y: float,
                       x_to: float):
    """
    工位间流向箭头 (水平方向)。

    从 x_from 画到 x_to，箭头在 x_to 端。
    """
    layer = layers.工序箭头
    # 主线
    msp.add_line((x_from, y), (x_to, y), dxfattribs={"layer": layer})
    # 箭头头部 (三角形)
    arrow_size = 3.0
    msp.add_line((x_to, y), (x_to - arrow_size, y + arrow_size * 0.7),
                 dxfattribs={"layer": layer})
    msp.add_line((x_to, y), (x_to - arrow_size, y - arrow_size * 0.7),
                 dxfattribs={"layer": layer})


# ============================================================
# 剖面矩形
# ============================================================
def draw_section_rect(msp, layers, cx: float, cy: float,
                      width: float, height: float,
                      fill: bool = False):
    """
    剖面/截面矩形 (粗实线外框)。

    用于侧视图中的工件截面轮廓。

    参数:
        width: 总宽
        height: 总高
        fill: 是否画剖面线
    """
    hw = width / 2
    hh = height / 2
    pts = [(cx - hw, cy - hh), (cx + hw, cy - hh),
           (cx + hw, cy + hh), (cx - hw, cy + hh)]
    msp.add_lwpolyline(pts + [pts[0]], dxfattribs={"layer": layers.粗实线})

    if fill:
        _draw_hatch(msp, layers, pts)


def _draw_hatch(msp, layers, boundary_pts: List[Tuple[float, float]],
                spacing: float = 3.0, angle_deg: float = 45):
    """
    在闭合多边形内填充45°剖面线。

    简化方法：使用 ezdxf hatch 功能。
    """
    try:
        hatch = msp.add_hatch(color=4)  # 青色
        hatch.paths.add_polyline_path(boundary_pts)
        hatch.set_pattern_fill("ANSI31", scale=spacing, angle=angle_deg)
    except Exception:
        pass  # 剖面线失败不影响主图


# ============================================================
# 断面台阶线 (虚线)
# ============================================================
def draw_internal_step(msp, layers, x_left: float, x_right: float,
                       y: float, is_vertical: bool = True):
    """
    画内部台阶线 (细虚线)。

    用于侧视图中表示不同直径的过渡台阶。
    """
    layer = layers.细虚线
    if is_vertical:
        msp.add_line((x_left, y - 8), (x_left, y + 8),
                     dxfattribs={"layer": layer})
        msp.add_line((x_right, y - 8), (x_right, y + 8),
                     dxfattribs={"layer": layer})
    else:
        msp.add_line((x_left, y), (x_right, y),
                     dxfattribs={"layer": layer})


# ============================================================
# 工位标签
# ============================================================
def draw_station_label(msp, layers, x: float, y: float,
                       name: str, desc: str = "", height: float = 4.0):
    """
    工位标签: "#1D 初成形"。
    放在工位格左上角。
    """
    text = f"{name}  {desc}" if desc else name
    msp.add_text(text, dxfattribs={
        "layer": layers.文字, "height": height,
        "insert": (x, y),
    })


def draw_extra_dims(msp, layers, x: float, y: float, dims_text: str):
    """
    附加尺寸信息 (小字)，放在工位格左下角。

    例如: "17.40/11.87/6.13/3.58/120°"
    """
    msp.add_text(dims_text, dxfattribs={
        "layer": layers.文字, "height": 2.0,
        "insert": (x, y),
    })
