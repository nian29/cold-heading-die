#!/usr/bin/env python3
"""
冷镦工位三视图 SVG 生成器  v2.0
=================================
根据工位尺寸数据，生成标准机械工程三视图（第三角投影法）：
  - 主视图（纵向全剖视图，显示长度 L 和内孔变化）
  - 俯视图（外圆 + 内孔同心圆 + 十字中心线）
  - 右视图（横截面，显示实心/空心状态 + 剖面线）

制图规范：
  - 回转体含中心线（点划线 stroke-dasharray="12,4,2,4"）
  - 剖视图含 45 度剖面线（SVG pattern）
  - 尺寸标注含箭头和文本
  - 输出：纯 SVG 矢量

用法:
  python draw_svg_views.py                    # 生成全部 6 个工位
  python draw_svg_views.py --station 6        # 仅生成 #6D
  python draw_svg_views.py -s 6 -p            # 生成 #6D 并打印 SVG 代码
"""

import os
import sys
import math
import argparse
from dataclasses import dataclass, field
from typing import List, Optional

# ============================================================
# 数据模型
# ============================================================

@dataclass
class HoleSegment:
    """内孔的一段：直径 + 从顶面算起的深度"""
    diameter: float
    depth_from_top: float

@dataclass
class StationData:
    """单个工位的完整几何数据"""
    name: str
    label: str
    outer_dia: float
    length: float
    hole_segments: List[HoleSegment] = field(default_factory=list)
    bottom_thickness: float = 0.0

    @property
    def is_solid(self) -> bool:
        return len(self.hole_segments) == 0

    @property
    def max_hole_dia(self) -> float:
        if self.is_solid:
            return 0.0
        return max(s.diameter for s in self.hole_segments)

    @property
    def is_blind(self) -> bool:
        return (not self.is_solid) and self.bottom_thickness > 0.01


# ============================================================
# 六工位数据
# ============================================================

STATIONS = {
    1: StationData(name="#1D", label="初成形 (实心圆柱)", outer_dia=28.85, length=41.66),
    2: StationData(name="#2D", label="反挤压开始",
                   outer_dia=28.88, length=40.88,
                   hole_segments=[HoleSegment(14.15, 30.0)], bottom_thickness=10.88),
    3: StationData(name="#3D", label="反挤压深化 + 外侧台阶",
                   outer_dia=28.92, length=42.45,
                   hole_segments=[HoleSegment(14.20, 35.0)], bottom_thickness=7.45),
    4: StationData(name="#4D", label="内台阶成形",
                   outer_dia=28.96, length=44.50,
                   hole_segments=[HoleSegment(14.16, 7.5), HoleSegment(13.80, 37.0)],
                   bottom_thickness=7.5),
    5: StationData(name="#5D", label="盲孔精整",
                   outer_dia=28.98, length=52.55,
                   hole_segments=[HoleSegment(14.16, 36.0), HoleSegment(14.12, 48.0)],
                   bottom_thickness=4.55),
    6: StationData(name="#6D", label="成品 (盲孔套筒)",
                   outer_dia=29.02, length=52.55,
                   hole_segments=[HoleSegment(14.15, 36.0), HoleSegment(14.02, 48.0)],
                   bottom_thickness=4.55),
}


# ============================================================
# SVG 工具函数（纯字符串拼接）
# ============================================================

SCALE = 5.0  # px/mm

def mm(val: float) -> float:
    return val * SCALE

def tag(name: str, attrs: dict = None, content: str = "", self_close: bool = False) -> str:
    """构建 SVG 标签字符串"""
    if attrs is None:
        attrs = {}
    attr_str = " ".join(f'{k}="{v}"' for k, v in attrs.items() if v is not None)
    if self_close:
        return f"<{name} {attr_str}/>"
    return f"<{name} {attr_str}>{content}</{name}>"

def line(x1, y1, x2, y2, stroke="#111", sw=1.0, dash=None) -> str:
    attrs = {"x1": f"{x1:.1f}", "y1": f"{y1:.1f}",
             "x2": f"{x2:.1f}", "y2": f"{y2:.1f}",
             "stroke": stroke, "stroke-width": f"{sw:.1f}"}
    if dash:
        attrs["stroke-dasharray"] = dash
    return tag("line", attrs, self_close=True)

def circ(cx, cy, r, fill="none", stroke="#111", sw=1.0, dash=None) -> str:
    attrs = {"cx": f"{cx:.1f}", "cy": f"{cy:.1f}", "r": f"{r:.1f}",
             "fill": fill, "stroke": stroke, "stroke-width": f"{sw:.1f}"}
    if dash:
        attrs["stroke-dasharray"] = dash
    return tag("circle", attrs, self_close=True)

def rect(x, y, w, h, fill="none", stroke="#111", sw=1.0, **extra) -> str:
    attrs = {"x": f"{x:.1f}", "y": f"{y:.1f}",
             "width": f"{w:.1f}", "height": f"{h:.1f}",
             "fill": fill, "stroke": stroke, "stroke-width": f"{sw:.1f}"}
    attrs.update({k.replace("_","-"): str(v) for k, v in extra.items()})
    return tag("rect", attrs, self_close=True)

def text(x, y, txt, fs=10, fill="#111", anchor="start", bold=False, tx=None) -> str:
    attrs = {"x": f"{x:.1f}", "y": f"{y:.1f}",
             "font-size": str(fs), "fill": fill,
             "text-anchor": anchor,
             "font-weight": "bold" if bold else "normal",
             "font-family": "SimHei,'Microsoft YaHei',sans-serif"}
    if tx:
        attrs["transform"] = tx
    return tag("text", attrs, content=str(txt))

def polygon(pts: str, fill="#111") -> str:
    return tag("polygon", {"points": pts, "fill": fill}, self_close=True)

def group(content: str, **attrs) -> str:
    a = {k.replace("_","-"): str(v) for k, v in attrs.items()}
    return tag("g", a, content="\n" + content + "\n")


# ============================================================
# 绘制元素
# ============================================================

SVG_DEFS = """<defs>
    <pattern id="h45" patternUnits="userSpaceOnUse" width="6" height="6" patternTransform="rotate(45)">
      <line x1="0" y1="0" x2="0" y2="6" stroke="#444" stroke-width="0.5"/>
    </pattern>
    <pattern id="h135" patternUnits="userSpaceOnUse" width="6" height="6" patternTransform="rotate(-45)">
      <line x1="0" y1="0" x2="0" y2="6" stroke="#444" stroke-width="0.5"/>
    </pattern>
  </defs>"""

def centerline_v(x, y1, y2, ext=15) -> str:
    """垂直中心线（点划线）"""
    return line(x, y1 - ext, x, y2 + ext, stroke="#555", sw=0.8, dash="14,3,2,3")

def centerline_h(y, x1, x2, ext=15) -> str:
    """水平中心线"""
    return line(x1 - ext, y, x2 + ext, y, stroke="#555", sw=0.8, dash="14,3,2,3")

def cross_centerlines(cx, cy, r, ext=10) -> str:
    """十字中心线（用于圆视图）"""
    return (centerline_h(cy, cx - r, cx + r, ext) + "\n" +
            centerline_v(cx, cy - r, cy + r, ext))

def dim_horizontal(x1, x2, y, txt: str, offset=22) -> str:
    """水平尺寸标注（带箭头）"""
    aw, ah = 6, 3.5
    return (
        line(x1, y, x1, y + offset, stroke="#111", sw=0.5) + "\n" +
        line(x2, y, x2, y + offset, stroke="#111", sw=0.5) + "\n" +
        line(x1, y + offset, x2, y + offset, stroke="#111", sw=0.6) + "\n" +
        polygon(f"{x1:.0f},{y+offset:.0f} {x1+aw:.0f},{y+offset-ah:.0f} {x1+aw:.0f},{y+offset+ah:.0f}") + "\n" +
        polygon(f"{x2:.0f},{y+offset:.0f} {x2-aw:.0f},{y+offset-ah:.0f} {x2-aw:.0f},{y+offset+ah:.0f}") + "\n" +
        text((x1+x2)/2, y + offset - 7, txt, fs=9, anchor="middle")
    )

def dim_vertical(y1, y2, x, txt: str, offset=28) -> str:
    """垂直尺寸标注（带箭头）"""
    aw, ah = 6, 3.5
    mid = (y1 + y2) / 2
    return (
        line(x, y1, x + offset, y1, stroke="#111", sw=0.5) + "\n" +
        line(x, y2, x + offset, y2, stroke="#111", sw=0.5) + "\n" +
        line(x + offset, y1, x + offset, y2, stroke="#111", sw=0.6) + "\n" +
        polygon(f"{x+offset:.0f},{y1:.0f} {x+offset-ah:.0f},{y1+aw:.0f} {x+offset+ah:.0f},{y1+aw:.0f}") + "\n" +
        polygon(f"{x+offset:.0f},{y2:.0f} {x+offset-ah:.0f},{y2-aw:.0f} {x+offset+ah:.0f},{y2-aw:.0f}") + "\n" +
        text(x + offset + 5, mid, txt, fs=9, anchor="middle",
             tx=f"rotate(90,{x+offset+5:.0f},{mid:.0f})")
    )

def dim_leader(x, y, txt: str, dir_left=True) -> str:
    """引出线标注"""
    off = 28 if dir_left else -28
    return (
        line(x, y, x - off, y, stroke="#111", sw=0.5) + "\n" +
        line(x - off, y - 4, x - off, y + 4, stroke="#111", sw=0.5) + "\n" +
        text(x - off - 3, y + 4, txt, fs=8, anchor="end" if dir_left else "start")
    )


# ============================================================
# 三视图绘制
# ============================================================

def draw_main_section(st: StationData, x0: float, y0: float) -> str:
    """
    主视图 — 纵向全剖视图
    零件轴垂直（站立），沿中心线全剖
    坐标: x0,y0 = 左上角
    返回: SVG 片段 + 边界信息
    """
    D = st.outer_dia
    L = st.length
    pw = mm(D)     # 零件宽度（= 外径）
    ph = mm(L)     # 零件高度（= 总长）
    cx = pw / 2    # 中心线 X（相对于 x0）

    parts = []

    # 剖面线填充 — 先画底层（剖面线矩形覆盖整个零件区域，再用白色矩形挖掉内孔）
    # 左侧壁剖面线
    parts.append(rect(x0, y0, cx, ph, fill="url(#h45)", stroke="none"))
    # 右侧壁剖面线
    parts.append(rect(x0 + cx, y0, cx, ph, fill="url(#h135)", stroke="none"))

    # 挖掉内孔（白色填充）
    for seg in st.hole_segments:
        hd = mm(seg.diameter) / 2  # 内孔半宽
        hh = mm(seg.depth_from_top)
        parts.append(rect(x0 + cx - hd, y0, hd * 2, hh, fill="#fff", stroke="none"))

    # 外轮廓（粗实线）
    sw_o = 2.0
    parts.append(line(x0, y0, x0, y0 + ph, stroke="#111", sw=sw_o))        # 左轮廓
    parts.append(line(x0 + pw, y0, x0 + pw, y0 + ph, stroke="#111", sw=sw_o))  # 右轮廓
    parts.append(line(x0, y0, x0 + pw, y0, stroke="#111", sw=sw_o))        # 顶线
    parts.append(line(x0, y0 + ph, x0 + pw, y0 + ph, stroke="#111", sw=sw_o))  # 底线

    # 内孔轮廓（实线）
    for seg in st.hole_segments:
        hd = mm(seg.diameter) / 2
        hy = y0 + mm(seg.depth_from_top)
        # 左侧孔壁
        parts.append(line(x0 + cx - hd, y0, x0 + cx - hd, hy, stroke="#111", sw=1.2))
        # 右侧孔壁
        parts.append(line(x0 + cx + hd, y0, x0 + cx + hd, hy, stroke="#111", sw=1.2))
        # 孔底横线（仅最末段）
        if seg == st.hole_segments[-1]:
            if st.is_blind:
                parts.append(line(x0 + cx - hd, hy, x0 + cx + hd, hy, stroke="#111", sw=1.2))
            # 盲孔底部要重新加剖面线（底部实心）
            if st.is_blind:
                bot_prof = mm(st.bottom_thickness)
                parts.append(rect(x0, y0 + mm(seg.depth_from_top),
                                  cx - hd, bot_prof, fill="url(#h45)", stroke="none"))
                parts.append(rect(x0 + cx + hd, y0 + mm(seg.depth_from_top),
                                  cx - hd, bot_prof, fill="url(#h135)", stroke="none"))
                parts.append(rect(x0 + cx - hd, y0 + mm(seg.depth_from_top),
                                  hd * 2, bot_prof, fill="url(#h45)", stroke="none"))

    # 内台阶（相邻内孔段的过渡线）
    for i in range(len(st.hole_segments) - 1):
        upper = st.hole_segments[i]
        lower = st.hole_segments[i + 1]
        step_y = y0 + mm(upper.depth_from_top)
        lhd = mm(lower.diameter) / 2
        uhd = mm(upper.diameter) / 2
        # 台阶横线
        parts.append(line(x0 + cx - lhd, step_y, x0 + cx + lhd, step_y, stroke="#111", sw=1.0))
        # 台阶竖线（直径差部分）
        if abs(uhd - lhd) > 0.05:
            parts.append(line(x0 + cx - uhd, step_y, x0 + cx - lhd, step_y, stroke="#111", sw=1.0))
            parts.append(line(x0 + cx + uhd, step_y, x0 + cx + lhd, step_y, stroke="#111", sw=1.0))

    # 中心线（垂直点划线）
    parts.append(centerline_v(x0 + cx, y0, y0 + ph, ext=18))

    # ---- 尺寸标注 ----
    # 外径标注（水平）
    parts.append(dim_horizontal(x0, x0 + pw, y0 + ph + 10, f"φ{D:.2f}", offset=20))
    # 总长标注（垂直/右侧）
    parts.append(dim_vertical(y0, y0 + ph, x0 + pw + 10, f"{L:.2f}", offset=28))

    # 内孔直径引出线（左侧）
    for seg in st.hole_segments:
        mid_y = y0 + mm(seg.depth_from_top)
        hx = x0 + cx - mm(seg.diameter) / 2
        parts.append(dim_leader(hx, mid_y - 15, f"φ{seg.diameter:.2f}", dir_left=True))
        break  # 只标第一个（最大/最上层孔）

    # 台阶深度标注
    if len(st.hole_segments) > 1:
        first_seg = st.hole_segments[0]
        step_y = y0 + mm(first_seg.depth_from_top)
        parts.append(dim_vertical(y0, step_y, x0 + pw + 10 + 28,
                                  f"{first_seg.depth_from_top:.1f}", offset=18))

    return "\n".join(parts)


def draw_top_view(st: StationData, cx: float, cy: float) -> str:
    """俯视图 — 圆形视图 + 十字中心线"""
    D = st.outer_dia
    r_outer = mm(D) / 2

    parts = []

    # 十字中心线
    parts.append(cross_centerlines(cx, cy, r_outer, ext=12))

    # 外圆（粗实线）
    parts.append(circ(cx, cy, r_outer, stroke="#111", sw=2.0))

    # 内孔（取最大孔径，实线表示孔）
    if not st.is_solid:
        max_d = st.max_hole_dia
        r_inner = mm(max_d) / 2
        parts.append(circ(cx, cy, r_inner, stroke="#111", sw=1.2))

        # 内台阶虚线（如果有）
        for seg in st.hole_segments:
            r_seg = mm(seg.diameter) / 2
            if abs(r_seg - r_inner) > 0.2:
                parts.append(circ(cx, cy, r_seg, stroke="#666", sw=0.6, dash="4,4"))

    # 标注
    parts.append(text(cx, cy - r_outer - 14, f"D={D:.2f}", fs=9, anchor="middle", bold=True))
    if not st.is_solid:
        parts.append(text(cx, cy + r_outer + 16, f"d={st.max_hole_dia:.2f}", fs=9, anchor="middle", fill="#555"))
    if st.is_blind:
        parts.append(text(cx, cy + r_outer + 30, "(盲孔)", fs=8, anchor="middle", fill="#c62828"))

    return "\n".join(parts)


def draw_right_section(st: StationData, cx: float, cy: float) -> str:
    """右视图 — 横截面视图"""
    D = st.outer_dia
    r_outer = mm(D) / 2

    parts = []
    parts.append(cross_centerlines(cx, cy, r_outer, ext=12))

    if st.is_solid:
        # 实心：满圆 + 剖面线
        parts.append(circ(cx, cy, r_outer, fill="url(#h45)", stroke="#111", sw=2.0))
        parts.append(text(cx, cy - r_outer - 16, "实心截面", fs=9, anchor="middle", fill="#c62828", bold=True))
    elif st.is_blind:
        # 盲孔：底部截面 = 实心圆 + 剖面线
        parts.append(circ(cx, cy, r_outer, fill="url(#h45)", stroke="#111", sw=2.0))
        parts.append(text(cx, cy - r_outer - 16, "底部截面 (实心)", fs=9, anchor="middle", fill="#c62828", bold=True))
        # 内孔虚线参考
        r_inner = mm(st.max_hole_dia) / 2
        parts.append(circ(cx, cy, r_inner, stroke="#888", sw=0.5, dash="5,4"))
        parts.append(text(cx, cy + r_outer + 18, f"盲孔 d={st.max_hole_dia:.1f}", fs=8, anchor="middle", fill="#888"))
    else:
        # 通孔：圆环
        r_inner = mm(st.max_hole_dia) / 2
        parts.append(circ(cx, cy, r_outer, fill="url(#h45)", stroke="#111", sw=2.0))
        parts.append(circ(cx, cy, r_inner, fill="#fff", stroke="#111", sw=1.2))
        parts.append(text(cx, cy - r_outer - 16, "通孔截面", fs=9, anchor="middle", fill="#2e7d32", bold=True))

    # 外径标注
    parts.append(text(cx + r_outer + 14, cy, f"D={D:.2f}", fs=9, anchor="start"))

    return "\n".join(parts)


# ============================================================
# 布局 + 整体 SVG 组装
# ============================================================

def compose_three_views(st: StationData) -> str:
    """为单个工位组装完整三视图 SVG（第三角投影法）"""
    M = 50   # 边距
    G = 40   # 视图间距

    D = st.outer_dia
    L = st.length
    pw = mm(D)
    ph = mm(L)
    r_outer = mm(D) / 2

    # 主视图区域
    mv_w = pw + 140   # 零件宽度 + 尺寸标注空间
    mv_h = ph + 120   # 零件高度 + 尺寸标注空间

    # 俯视图 & 右视图区域（圆形视图）
    tv_size = (r_outer + 30) * 2  # 圆直径 + 标注空间
    tv_w = tv_h = tv_size
    rv_w = rv_h = tv_size

    # ---- 画布总尺寸 ----
    total_w = M + mv_w + G + rv_w + M
    # 标题区 + 俯视图区 + 间距 + 主视图区 + 底部
    title_h = 28
    total_h = M + title_h + G//2 + tv_h + G + mv_h + M

    # ---- 各视图精确位置 ----
    # 标题
    title_y = M + title_h

    # 俯视图（顶部居中于主视图上方）
    tv_cx = M + mv_w / 2
    tv_cy = title_y + G//2 + tv_h / 2

    # 主视图（左下）
    mv_x0 = M
    mv_y0 = tv_cy + tv_h/2 + G

    # 右视图（右下，垂直中心对齐主视图中心）
    rv_cx = M + mv_w + G + rv_w / 2
    rv_cy = mv_y0 + mv_h / 2

    # 确保画布够宽
    min_w = int(rv_cx + rv_w/2 + M)
    if min_w > total_w:
        total_w = min_w
    # 确保画布够高
    total_h = int(mv_y0 + mv_h + M)

    # ---- 绘制各视图 ----
    main_svg = draw_main_section(st, mv_x0 + 60, mv_y0 + 15)
    top_svg = draw_top_view(st, tv_cx, tv_cy)
    right_svg = draw_right_section(st, rv_cx, rv_cy)

    # 标题
    title = text(total_w/2, M + 18,
                 f"{st.name}  {st.label}  —  机械三视图",
                 fs=15, anchor="middle", fill="#1a237e", bold=True)

    # 视图标签
    tv_label = text(tv_cx, tv_cy - r_outer - 14,
                    "俯视图 (Top View)", fs=9, anchor="middle", fill="#666")
    mv_label = text(mv_x0 + mv_w/2, mv_y0 - 8,
                    "主视图 — 纵向全剖视 (Front / Full Section)", fs=9, anchor="middle", fill="#666")
    rv_label = text(rv_cx, rv_cy - r_outer - 30,
                    "右视图 — 横截面 (Right / Cross-Section)", fs=9, anchor="middle", fill="#666")

    # 图框
    frame = rect(8, 8, total_w - 16, total_h - 16, fill="none", stroke="#666", sw=1.2)

    # 标题栏（右下角）
    tb_w, tb_h = 220, 52
    tb_x = total_w - tb_w - 20
    tb_y = total_h - tb_h - 20
    title_block = (
        rect(tb_x, tb_y, tb_w, tb_h, fill="#fafafa", stroke="#333", sw=1.0) + "\n" +
        text(tb_x + 8, tb_y + 16, f"零件: {st.name} {st.label}", fs=8, fill="#222") + "\n" +
        text(tb_x + 8, tb_y + 29, f"材料: ML40Cr | D={st.outer_dia:.2f} L={st.length:.2f}", fs=8, fill="#555") + "\n" +
        text(tb_x + 8, tb_y + 42, "冷镦机助手 v2.0 | 第三角投影法 (mm)", fs=7, fill="#999")
    )

    # 说明文字
    notes = ""
    if st.is_solid:
        notes = text(M + 10, total_h - 18, "注: 实心圆柱坯料，无内孔，后续工位将进行反挤压。", fs=8, fill="#888")
    elif st.is_blind:
        notes = text(M + 10, total_h - 18,
                     f"注: 盲孔套筒，底部连皮约 {st.bottom_thickness:.1f}mm，"
                     f"阶梯孔 {', '.join(f'{chr(0x3C6)}{s.diameter:.2f}' for s in st.hole_segments)}。",
                     fs=8, fill="#888")

    # ---- 组装 SVG ----
    svg_inner = (
        SVG_DEFS + "\n" +
        frame + "\n" +
        title + "\n" +
        tv_label + "\n" +
        top_svg + "\n" +
        mv_label + "\n" +
        main_svg + "\n" +
        rv_label + "\n" +
        right_svg + "\n" +
        title_block + "\n" +
        notes
    )

    svg_full = tag("svg", {
        "xmlns": "http://www.w3.org/2000/svg",
        "width": str(int(total_w)),
        "height": str(int(total_h)),
        "viewBox": f"0 0 {int(total_w)} {int(total_h)}",
        "style": "background:#fff; font-family:SimHei,'Microsoft YaHei',sans-serif;",
    }, content=svg_inner)

    return svg_full


# ============================================================
# 输出
# ============================================================

def save_svg(st: StationData, out_dir: str) -> str:
    """保存 SVG 到文件"""
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{st.name}_三视图.svg")
    svg = compose_three_views(st)
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)
    size = os.path.getsize(path)
    try:
        print(f"[OK] {path}  ({size:,} bytes)")
    except UnicodeEncodeError:
        print(f"[OK] {st.name} -> {size} bytes (SVG saved)")
    return svg


# ============================================================
# 主入口
# ============================================================

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="冷镦工位三视图 SVG 生成器")
    parser.add_argument("--station", "-s", type=str, default="",
                        help="工位编号，如 6 或 1,3,6")
    parser.add_argument("--out", "-o", type=str,
                        default=r"D:\cold_heading_die\output\svg_views",
                        help="输出目录")
    parser.add_argument("--print", "-p", action="store_true",
                        help="打印 SVG 代码到终端")
    args = parser.parse_args()

    if args.station:
        nums = [int(x.strip()) for x in args.station.split(",") if x.strip().isdigit()]
    else:
        nums = list(range(1, 7))

    last_svg = ""
    for n in nums:
        if n not in STATIONS:
            print(f"[SKIP] 工位 {n} 无数据")
            continue
        st = STATIONS[n]
        svg = save_svg(st, args.out)
        if n == nums[-1]:
            last_svg = svg

    if args.print and last_svg:
        print("\n" + "=" * 60)
        print(last_svg)
        print("=" * 60)

    print(f"\nDone. Output: {args.out}")
