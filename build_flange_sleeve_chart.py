#!/usr/bin/env python3
"""
法兰套筒 6工位工序图生成器 v1.0
================================
产品: 法兰套筒
  主体外径: ø26mm
  法兰外径: ø36mm
  法兰厚度: 6mm（底部）
  总长: 48mm
  通孔: ø14mm
  材质: SWCH10A
  路线: A

生成内容:
  1. 三视图SVG（6个工位）→ svg_views/  主视图(全剖)+俯视图+右视图(横截面)
  2. 模具结构图SVG（6个工位）→ svg_die_views/  三视图+反挤压冲头详图

用法:
  python build_flange_sleeve_chart.py
"""

import os, sys, math
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

# ============================================================
# 数据模型
# ============================================================

@dataclass
class HoleSegment:
    diameter: float
    depth_from_top: float

@dataclass
class OuterStep:
    diameter: float
    length_from_top: float

@dataclass
class PunchData:
    d_work: float
    L_work: float
    d_root: float
    L_root: float
    L_transition: float
    d_holder: float
    L_holder: float
    R_root_fillet: float
    R_step_fillet: float
    L_total: float

    @property
    def needs_step(self) -> bool:
        return self.L_work / max(self.d_work, 0.01) > 2.5

@dataclass
class StationData:
    name: str
    label: str
    outer_dia: float
    length: float
    hole_segments: List[HoleSegment] = field(default_factory=list)
    outer_segments: List[OuterStep] = field(default_factory=list)
    bottom_thickness: float = 0.0
    punch: Optional[PunchData] = None
    material: str = "SWCH10A"

    @property
    def is_solid(self) -> bool:
        return len(self.hole_segments) == 0
    @property
    def max_hole_dia(self) -> float:
        return 0.0 if self.is_solid else max(s.diameter for s in self.hole_segments)
    @property
    def min_hole_dia(self) -> float:
        return 0.0 if self.is_solid else min(s.diameter for s in self.hole_segments)
    @property
    def max_hole_depth(self) -> float:
        return 0.0 if self.is_solid else self.hole_segments[-1].depth_from_top
    @property
    def is_blind(self) -> bool:
        return (not self.is_solid) and self.bottom_thickness > 0.01
    @property
    def max_outer_dia(self) -> float:
        if self.outer_segments:
            return max(s.diameter for s in self.outer_segments)
        return self.outer_dia
    @property
    def has_outer_steps(self) -> bool:
        return len(self.outer_segments) > 0


# ============================================================
# 冲头设计
# ============================================================
def design_stepped_punch(st: StationData) -> Optional[PunchData]:
    if st.is_solid:
        return None
    d_work = st.min_hole_dia - 0.02
    L_work = st.max_hole_depth + 4.0
    ld_ratio = L_work / max(d_work, 0.01)
    d_root_raw = d_work * 1.57
    d_root = round(d_root_raw * 2) / 2
    if d_root - d_work < 6.0:
        d_root = d_work + 6.0
        d_root = round(d_root * 2) / 2
    L_root = max(round(L_work * 0.35, 1), 20.0)
    L_transition = max(round((d_root - d_work) * 0.6, 1), 4.0)
    R_root_fillet = max(4.0, round(d_root * 0.18, 1))
    R_step_fillet = max(3.0, round((d_root - d_work) * 0.3, 1))
    d_holder = round((d_root + 6.0) * 2) / 2
    L_holder = 35.0
    L_total = L_work + L_transition + L_root + L_holder
    return PunchData(d_work=d_work, L_work=L_work, d_root=d_root, L_root=L_root,
                     L_transition=L_transition, d_holder=d_holder, L_holder=L_holder,
                     R_root_fillet=R_root_fillet, R_step_fillet=R_step_fillet, L_total=L_total)


# ============================================================
# 法兰套筒 6工位数据 — 路线A
# ============================================================
PRODUCT_INFO = {
    "name": "法兰套筒",
    "body_dia": 26.0,
    "flange_dia": 36.0,
    "flange_H": 6.0,
    "total_H": 48.0,
    "hole_dia": 14.0,
    "material": "SWCH10A",
    "material_sigma": 220,
    "route": "A",
    "wire_dia": 23.0,
    "cutoff_len": 52.1,
    "machine": "CNP-276S",
    "max_force_tons": 730,
}

# 主体长度 = 总长 - 法兰厚度 = 48 - 6 = 42mm
BODY_H = PRODUCT_INFO["total_H"] - PRODUCT_INFO["flange_H"]  # 42mm

def build_stations() -> dict:
    """构建路线A 6工位法兰套筒数据"""
    raw = {
        1: StationData(name="#1D", label="初成形 (镦粗坯料)",
                       outer_dia=23.9, length=47.5,
                       material="SWCH10A"),
        2: StationData(name="#2D", label="法兰预成形",
                       outer_dia=25.0, length=47.0,
                       outer_segments=[
                           OuterStep(25.0, BODY_H),
                           OuterStep(30.0, 47.0),
                       ],
                       material="SWCH10A"),
        3: StationData(name="#3D", label="法兰成形 + 反挤压开始",
                       outer_dia=26.0, length=47.5,
                       outer_segments=[
                           OuterStep(26.0, BODY_H),       # 42mm
                           OuterStep(33.0, 47.5),
                       ],
                       hole_segments=[HoleSegment(12.0, 18.0)],
                       bottom_thickness=29.5,
                       material="SWCH10A"),
        4: StationData(name="#4D", label="法兰精整 + 孔加深",
                       outer_dia=26.0, length=48.0,
                       outer_segments=[
                           OuterStep(26.0, BODY_H),
                           OuterStep(35.0, 48.0),
                       ],
                       hole_segments=[HoleSegment(13.0, 32.0)],
                       bottom_thickness=16.0,
                       material="SWCH10A"),
        5: StationData(name="#5D", label="冲孔穿透 + 尺寸接近",
                       outer_dia=26.0, length=48.0,
                       outer_segments=[
                           OuterStep(26.0, BODY_H),
                           OuterStep(36.0, 48.0),
                       ],
                       hole_segments=[HoleSegment(13.8, 48.0)],
                       bottom_thickness=0.0,
                       material="SWCH10A"),
        6: StationData(name="#6D", label="成品 (法兰套筒)",
                       outer_dia=26.0, length=48.0,
                       outer_segments=[
                           OuterStep(26.0, BODY_H),
                           OuterStep(36.0, 48.0),
                       ],
                       hole_segments=[HoleSegment(14.0, 48.0)],
                       bottom_thickness=0.0,
                       material="SWCH10A"),
    }
    for st in raw.values():
        st.punch = design_stepped_punch(st)
    return raw


STATIONS = build_stations()


# ============================================================
# SVG 工具函数
# ============================================================

SCALE = 5.0
SCALE_PUNCH = 4.5

def mm(val: float, s: float = SCALE) -> float:
    return val * s

def tag(name: str, attrs: dict = None, content: str = "", self_close: bool = False) -> str:
    if attrs is None: attrs = {}
    attr_str = " ".join(f'{k}="{v}"' for k, v in attrs.items() if v is not None)
    if self_close: return f"<{name} {attr_str}/>"
    return f"<{name} {attr_str}>{content}</{name}>"

def line(x1, y1, x2, y2, stroke="#111", sw=1.0, dash=None, opacity=None) -> str:
    attrs = {"x1": f"{x1:.1f}", "y1": f"{y1:.1f}", "x2": f"{x2:.1f}", "y2": f"{y2:.1f}",
             "stroke": stroke, "stroke-width": f"{sw:.2f}"}
    if dash: attrs["stroke-dasharray"] = dash
    if opacity: attrs["opacity"] = str(opacity)
    return tag("line", attrs, self_close=True)

def circ(cx, cy, r, fill="none", stroke="#111", sw=1.0, dash=None) -> str:
    attrs = {"cx": f"{cx:.1f}", "cy": f"{cy:.1f}", "r": f"{r:.1f}",
             "fill": fill, "stroke": stroke, "stroke-width": f"{sw:.2f}"}
    if dash: attrs["stroke-dasharray"] = dash
    return tag("circle", attrs, self_close=True)

def rect(x, y, w, h, fill="none", stroke="#111", sw=1.0, rx=0, **extra) -> str:
    attrs = {"x": f"{x:.1f}", "y": f"{y:.1f}", "width": f"{w:.1f}", "height": f"{h:.1f}",
             "fill": fill, "stroke": stroke, "stroke-width": f"{sw:.2f}"}
    if rx > 0: attrs["rx"] = f"{rx:.1f}"
    attrs.update({k.replace("_", "-"): str(v) for k, v in extra.items()})
    return tag("rect", attrs, self_close=True)

def text(x, y, txt, fs=10, fill="#111", anchor="start", bold=False, tx=None,
         font_family="SimHei,'Microsoft YaHei',sans-serif") -> str:
    attrs = {"x": f"{x:.1f}", "y": f"{y:.1f}", "font-size": str(fs), "fill": fill,
             "text-anchor": anchor, "font-weight": "bold" if bold else "normal",
             "font-family": font_family}
    if tx: attrs["transform"] = tx
    return tag("text", attrs, content=str(txt))

def polygon(pts: str, fill="#111", stroke="none", sw=0) -> str:
    attrs = {"points": pts, "fill": fill}
    if stroke != "none": attrs["stroke"] = stroke; attrs["stroke-width"] = f"{sw:.2f}"
    return tag("polygon", attrs, self_close=True)

def path(d: str, fill="none", stroke="#111", sw=1.0, dash=None) -> str:
    attrs = {"d": d, "fill": fill, "stroke": stroke, "stroke-width": f"{sw:.2f}"}
    if dash: attrs["stroke-dasharray"] = dash
    return tag("path", attrs, self_close=True)

def group(content: str, **attrs) -> str:
    a = {k.replace("_", "-"): str(v) for k, v in attrs.items()}
    return tag("g", a, content="\n" + content + "\n")

SVG_DEFS = """<defs>
    <pattern id="hatch45" patternUnits="userSpaceOnUse" width="5" height="5"
             patternTransform="rotate(45)">
      <line x1="0" y1="0" x2="0" y2="5" stroke="#555" stroke-width="0.4"/>
    </pattern>
    <pattern id="hatch135" patternUnits="userSpaceOnUse" width="5" height="5"
             patternTransform="rotate(-45)">
      <line x1="0" y1="0" x2="0" y2="5" stroke="#555" stroke-width="0.4"/>
    </pattern>
    <pattern id="hatch_punch" patternUnits="userSpaceOnUse" width="4" height="4"
             patternTransform="rotate(45)">
      <line x1="0" y1="0" x2="0" y2="4" stroke="#c62828" stroke-width="0.3"/>
    </pattern>
  </defs>"""


def centerline_v(x, y1, y2, ext=15) -> str:
    return line(x, y1 - ext, x, y2 + ext, stroke="#666", sw=0.7, dash="14,3,2,3")

def centerline_h(y, x1, x2, ext=15) -> str:
    return line(x1 - ext, y, x2 + ext, y, stroke="#666", sw=0.7, dash="14,3,2,3")

def cross_centerlines(cx, cy, r, ext=10) -> str:
    return (centerline_h(cy, cx - r, cx + r, ext) + "\n" +
            centerline_v(cx, cy - r, cy + r, ext))

def dim_horizontal(x1, x2, y, label: str, offset=22, above=True) -> str:
    aw, ah = 6, 3.5
    y_off = y + offset if above else y - offset
    mid = (x1 + x2) / 2
    return (
        line(x1, y, x1, y_off, stroke="#111", sw=0.4) + "\n" +
        line(x2, y, x2, y_off, stroke="#111", sw=0.4) + "\n" +
        line(x1, y_off, x2, y_off, stroke="#111", sw=0.5) + "\n" +
        polygon(f"{x1:.0f},{y_off:.0f} {x1+aw:.0f},{y_off-ah:.0f} {x1+aw:.0f},{y_off+ah:.0f}") + "\n" +
        polygon(f"{x2:.0f},{y_off:.0f} {x2-aw:.0f},{y_off-ah:.0f} {x2-aw:.0f},{y_off+ah:.0f}") + "\n" +
        text(mid, y_off - 7, label, fs=9, anchor="middle")
    )

def dim_vertical(y1, y2, x, label: str, offset=28, right=True) -> str:
    aw, ah = 6, 3.5
    x_off = x + offset if right else x - offset
    mid = (y1 + y2) / 2
    return (
        line(x, y1, x_off, y1, stroke="#111", sw=0.4) + "\n" +
        line(x, y2, x_off, y2, stroke="#111", sw=0.4) + "\n" +
        line(x_off, y1, x_off, y2, stroke="#111", sw=0.5) + "\n" +
        polygon(f"{x_off:.0f},{y1:.0f} {x_off-ah:.0f},{y1+aw:.0f} {x_off+ah:.0f},{y1+aw:.0f}") + "\n" +
        polygon(f"{x_off:.0f},{y2:.0f} {x_off-ah:.0f},{y2-aw:.0f} {x_off+ah:.0f},{y2-aw:.0f}") + "\n" +
        text(x_off + 4, mid, label, fs=9, anchor="middle",
             tx=f"rotate(90,{x_off+4:.0f},{mid:.0f})")
    )

def dim_leader_h(x, y, label: str, to_left=True) -> str:
    off = 32 if to_left else -32
    return (
        line(x, y, x - off, y, stroke="#111", sw=0.4) + "\n" +
        text(x - off - 4, y + 3, label, fs=8, anchor="end" if to_left else "start")
    )


# ============================================================
# 主视图 — 纵向全剖视（支持外台阶）
# ============================================================
def draw_main_section(st: StationData, x0: float, y0: float) -> Tuple[str, dict]:
    L = st.length
    ph = mm(L)
    max_dia = st.max_outer_dia
    max_pw = mm(max_dia)
    cx = max_pw / 2
    parts = []

    # 剖面线
    if st.has_outer_steps:
        prev_y = y0
        prev_hw = mm(st.outer_segments[0].diameter) / 2
        for step in st.outer_segments:
            step_y = y0 + mm(step.length_from_top)
            step_hw = mm(step.diameter) / 2
            seg_h = step_y - prev_y
            if seg_h > 0:
                parts.append(rect(x0 + cx - step_hw, prev_y, step_hw, seg_h,
                                  fill="url(#hatch45)", stroke="none"))
                parts.append(rect(x0 + cx, prev_y, step_hw, seg_h,
                                  fill="url(#hatch135)", stroke="none"))
                if step_hw < prev_hw:
                    parts.append(rect(x0 + cx - prev_hw, prev_y, prev_hw - step_hw, seg_h,
                                      fill="#fff", stroke="none"))
                    parts.append(rect(x0 + cx + step_hw, prev_y, prev_hw - step_hw, seg_h,
                                      fill="#fff", stroke="none"))
            prev_y = step_y
            prev_hw = step_hw
    else:
        pw_simple = mm(st.outer_dia)
        cx_simple = pw_simple / 2
        parts.append(rect(x0, y0, cx_simple, ph, fill="url(#hatch45)", stroke="none"))
        parts.append(rect(x0 + cx_simple, y0, cx_simple, ph, fill="url(#hatch135)", stroke="none"))
        cx = cx_simple

    # 挖掉内孔
    for seg in st.hole_segments:
        hd = mm(seg.diameter) / 2
        hh = mm(seg.depth_from_top)
        parts.append(rect(x0 + cx - hd, y0, hd * 2, hh, fill="#fff", stroke="none"))

    # 外轮廓（粗实线）
    sw_o = 2.0
    if st.has_outer_steps:
        prev_y = y0
        prev_hw = mm(st.outer_segments[0].diameter) / 2
        parts.append(line(x0 + cx - prev_hw, y0, x0 + cx + prev_hw, y0, stroke="#111", sw=sw_o))
        for step in st.outer_segments:
            step_y = y0 + mm(step.length_from_top)
            step_hw = mm(step.diameter) / 2
            if step_hw != prev_hw:
                parts.append(line(x0 + cx - prev_hw, prev_y, x0 + cx - prev_hw, step_y, stroke="#111", sw=sw_o))
                parts.append(line(x0 + cx + prev_hw, prev_y, x0 + cx + prev_hw, step_y, stroke="#111", sw=sw_o))
                parts.append(line(x0 + cx - prev_hw, step_y, x0 + cx - step_hw, step_y, stroke="#111", sw=sw_o))
                parts.append(line(x0 + cx + prev_hw, step_y, x0 + cx + step_hw, step_y, stroke="#111", sw=sw_o))
            else:
                parts.append(line(x0 + cx - step_hw, prev_y, x0 + cx - step_hw, step_y, stroke="#111", sw=sw_o))
                parts.append(line(x0 + cx + step_hw, prev_y, x0 + cx + step_hw, step_y, stroke="#111", sw=sw_o))
            prev_y = step_y
            prev_hw = step_hw
        parts.append(line(x0 + cx - prev_hw, y0 + ph, x0 + cx + prev_hw, y0 + ph, stroke="#111", sw=sw_o))
    else:
        pw_s = mm(st.outer_dia)
        parts.append(line(x0, y0, x0, y0 + ph, stroke="#111", sw=sw_o))
        parts.append(line(x0 + pw_s, y0, x0 + pw_s, y0 + ph, stroke="#111", sw=sw_o))
        parts.append(line(x0, y0, x0 + pw_s, y0, stroke="#111", sw=sw_o))
        parts.append(line(x0, y0 + ph, x0 + pw_s, y0 + ph, stroke="#111", sw=sw_o))

    # 内孔轮廓
    for i, seg in enumerate(st.hole_segments):
        hd = mm(seg.diameter) / 2
        hy = y0 + mm(seg.depth_from_top)
        parts.append(line(x0 + cx - hd, y0, x0 + cx - hd, hy, stroke="#111", sw=1.2))
        parts.append(line(x0 + cx + hd, y0, x0 + cx + hd, hy, stroke="#111", sw=1.2))
        if i == len(st.hole_segments) - 1:
            if st.is_blind:
                parts.append(line(x0 + cx - hd, hy, x0 + cx + hd, hy, stroke="#111", sw=1.2))
        if i < len(st.hole_segments) - 1:
            seg_next = st.hole_segments[i + 1]
            lhd = mm(seg_next.diameter) / 2
            uhd = mm(seg.diameter) / 2
            step_y = y0 + mm(seg.depth_from_top)
            parts.append(line(x0 + cx - lhd, step_y, x0 + cx + lhd, step_y, stroke="#111", sw=1.0))
            if abs(uhd - lhd) > 0.1:
                parts.append(line(x0 + cx - uhd, step_y, x0 + cx - lhd, step_y, stroke="#111", sw=1.0))
                parts.append(line(x0 + cx + uhd, step_y, x0 + cx + lhd, step_y, stroke="#111", sw=1.0))

    # 盲孔底部剖面线
    if st.is_blind:
        last_seg = st.hole_segments[-1]
        bot_h = mm(st.bottom_thickness)
        bot_y = y0 + mm(last_seg.depth_from_top)
        hd_last = mm(last_seg.diameter) / 2
        parts.append(rect(x0, bot_y, cx - hd_last, bot_h, fill="url(#hatch45)", stroke="none"))
        parts.append(rect(x0 + cx + hd_last, bot_y, cx - hd_last, bot_h, fill="url(#hatch135)", stroke="none"))
        parts.append(rect(x0 + cx - hd_last, bot_y, hd_last * 2, bot_h, fill="url(#hatch45)", stroke="none"))

    # 中心线
    parts.append(centerline_v(x0 + cx, y0, y0 + ph, ext=18))

    # 冲头虚线
    if st.punch:
        p = st.punch
        punch_r = mm(p.d_work) / 2
        punch_top = y0 - mm(8)
        punch_bot = y0 + mm(p.L_work - 5)
        parts.append(line(x0 + cx - punch_r, punch_top, x0 + cx - punch_r, punch_bot,
                          stroke="#c62828", sw=1.0, dash="6,3"))
        parts.append(line(x0 + cx + punch_r, punch_top, x0 + cx + punch_r, punch_bot,
                          stroke="#c62828", sw=1.0, dash="6,3"))
        parts.append(line(x0 + cx - punch_r, punch_bot, x0 + cx + punch_r, punch_bot,
                          stroke="#c62828", sw=1.0, dash="6,3"))
        parts.append(text(x0 + cx + punch_r + 8, punch_top + 15,
                          "反挤压冲头", fs=8, fill="#c62828"))

    # 尺寸标注
    if st.has_outer_steps:
        for i, step in enumerate(st.outer_segments):
            step_hw = mm(step.diameter) / 2
            if i == 0:
                prev_y = y0
            else:
                prev_y = y0 + mm(st.outer_segments[i-1].length_from_top)
            step_y = y0 + mm(step.length_from_top)
            seg_mid_y = (prev_y + step_y) / 2
            x_left = x0 + cx - step_hw
            parts.append(dim_leader_h(x_left, seg_mid_y, f"φ{step.diameter:.1f}", to_left=True))
        if len(st.outer_segments) > 1:
            for i in range(1, len(st.outer_segments)):
                ps = st.outer_segments[i-1]
                cs = st.outer_segments[i]
                step_y = y0 + mm(ps.length_from_top)
                flange_h = cs.length_from_top - ps.length_from_top
                parts.append(dim_vertical(step_y, y0 + mm(cs.length_from_top),
                                          x0 + cx + max_pw/2 + 10,
                                          f"{flange_h:.1f}", offset=18))
        parts.append(dim_horizontal(x0 + cx - max_pw/2, x0 + cx + max_pw/2,
                                    y0 + ph + 10, f"φ{max_dia:.1f}", offset=20))
    else:
        pw_s = mm(st.outer_dia)
        parts.append(dim_horizontal(x0, x0 + pw_s, y0 + ph + 10, f"φ{st.outer_dia:.2f}", offset=20))

    dim_x_right = x0 + cx + max_pw / 2 + 10 if st.has_outer_steps else x0 + mm(st.outer_dia) + 10
    parts.append(dim_vertical(y0, y0 + ph, dim_x_right, f"{L:.2f}", offset=28))

    # 内孔标注
    if not st.is_solid:
        top_seg = st.hole_segments[0]
        top_d = mm(top_seg.diameter) / 2
        label_y = y0 + mm(top_seg.depth_from_top) / 2
        parts.append(dim_leader_h(x0 + cx - top_d, label_y, f"φ{top_seg.diameter:.2f}", to_left=True))
        if st.is_blind:
            bot_y = y0 + mm(st.hole_segments[-1].depth_from_top)
            bot_end = y0 + ph
            parts.append(dim_vertical(bot_y, bot_end, dim_x_right + 28,
                                      f"连皮{st.bottom_thickness:.2f}", offset=18))

    eff_w = max_pw if st.has_outer_steps else mm(st.outer_dia)
    bounds = {
        "x_left": x0 - 40, "x_right": x0 + eff_w + 170,
        "y_top": y0 - 70, "y_bot": y0 + ph + 50,
        "width": eff_w + 210, "height": ph + 120,
        "cx_part": x0 + cx,
    }
    return "\n".join(parts), bounds


# ============================================================
# 俯视图
# ============================================================
def draw_top_view(st: StationData, cx: float, cy: float) -> str:
    D = st.max_outer_dia
    r_outer = mm(D) / 2
    parts = []
    parts.append(cross_centerlines(cx, cy, r_outer, ext=12))
    parts.append(circ(cx, cy, r_outer, stroke="#111", sw=2.0))
    if st.has_outer_steps:
        for step in st.outer_segments:
            r_step = mm(step.diameter) / 2
            if abs(r_step - r_outer) > 0.3:
                parts.append(circ(cx, cy, r_step, stroke="#666", sw=0.5, dash="4,4"))
    if not st.is_solid:
        max_d = st.max_hole_dia
        r_max = mm(max_d) / 2
        parts.append(circ(cx, cy, r_max, stroke="#111", sw=1.2))
        for seg in st.hole_segments:
            r_seg = mm(seg.diameter) / 2
            if abs(r_seg - r_max) > 0.3:
                parts.append(circ(cx, cy, r_seg, stroke="#666", sw=0.5, dash="4,4"))
    parts.append(text(cx, cy - r_outer - 14, f"ø{D:.2f}", fs=9, anchor="middle", bold=True))
    if not st.is_solid:
        parts.append(text(cx, cy + r_outer + 28, f"内孔ø{st.max_hole_dia:.2f}",
                          fs=8, anchor="middle", fill="#555"))
        if st.is_blind:
            parts.append(text(cx, cy + r_outer + 40, "(盲孔)", fs=8, anchor="middle", fill="#c62828"))
    return "\n".join(parts)


# ============================================================
# 右视图 — 横截面
# ============================================================
def draw_right_section(st: StationData, cx: float, cy: float) -> str:
    D = st.max_outer_dia
    r_outer = mm(D) / 2
    parts = []
    parts.append(cross_centerlines(cx, cy, r_outer, ext=12))
    if st.is_solid:
        parts.append(circ(cx, cy, r_outer, fill="url(#hatch45)", stroke="#111", sw=2.0))
        parts.append(text(cx, cy + r_outer + 20, "实心截面", fs=9, anchor="middle", fill="#c62828", bold=True))
    elif st.is_blind:
        parts.append(circ(cx, cy, r_outer, fill="url(#hatch45)", stroke="#111", sw=2.0))
        parts.append(text(cx, cy + r_outer + 20, f"底部截面 (实心, t={st.bottom_thickness:.1f})",
                          fs=8, anchor="middle", fill="#c62828"))
        r_inner = mm(st.max_hole_dia) / 2
        parts.append(circ(cx, cy, r_inner, stroke="#888", sw=0.5, dash="5,4"))
    else:
        r_inner = mm(st.max_hole_dia) / 2
        parts.append(circ(cx, cy, r_outer, fill="url(#hatch45)", stroke="#111", sw=2.0))
        parts.append(circ(cx, cy, r_inner, fill="#fff", stroke="#111", sw=1.2))
        parts.append(text(cx, cy + r_outer + 20, "通孔截面", fs=9, anchor="middle", fill="#2e7d32", bold=True))
    parts.append(text(cx + r_outer + 18, cy, f"ø{D:.2f}", fs=9, anchor="start"))
    return "\n".join(parts)


# ============================================================
# 三视图组装
# ============================================================
def compose_three_views(st: StationData) -> str:
    M = 50; G = 40
    D = st.max_outer_dia; L = st.length
    pw = mm(D); ph = mm(L)
    r_outer = mm(D) / 2

    mv_w = pw + 250
    mv_h = ph + 130
    tv_size = (r_outer + 35) * 2
    tv_w = tv_h = tv_size

    title_h = 30
    total_w = M + mv_w + G + tv_size + M
    total_h = M + title_h + G//2 + tv_h + G + mv_h + M

    title_y = M + title_h
    tv_cx = M + mv_w / 2
    tv_cy = title_y + G//2 + tv_h / 2
    mv_x0 = M
    mv_y0 = tv_cy + tv_h/2 + G
    rv_cx = M + mv_w + G + tv_size / 2
    rv_cy = mv_y0 + mv_h / 2

    total_h = int(mv_y0 + mv_h + M)

    main_svg, _ = draw_main_section(st, mv_x0 + 80, mv_y0 + 15)
    top_svg = draw_top_view(st, tv_cx, tv_cy)
    right_svg = draw_right_section(st, rv_cx, rv_cy)

    title = text(total_w/2, M + 18,
                 f"{st.name}  {st.label}  —  机械三视图 (第三角投影法)",
                 fs=15, anchor="middle", fill="#1a237e", bold=True)
    tv_label = text(tv_cx, tv_cy - r_outer - 14, "俯视图 (Top View)", fs=9, anchor="middle", fill="#666")
    mv_label = text(mv_x0 + mv_w/2, mv_y0 - 8,
                    "主视图 — 纵向全剖视 (Front — Full Section)", fs=9, anchor="middle", fill="#666")
    rv_label = text(rv_cx, rv_cy - r_outer - 30,
                    "右视图 — 横截面 (Right — Cross-Section)", fs=9, anchor="middle", fill="#666")

    frame = rect(8, 8, total_w - 16, total_h - 16, fill="none", stroke="#666", sw=1.2)

    tb_w, tb_h_box = 260, 52
    tb_x = total_w - tb_w - 20
    tb_y = total_h - tb_h_box - 20
    title_block = (
        rect(tb_x, tb_y, tb_w, tb_h_box, fill="#fafafa", stroke="#333", sw=1.0) + "\n" +
        text(tb_x + 8, tb_y + 13, f"零件: 法兰套筒 | {st.name}  {st.label}", fs=8, fill="#222") + "\n" +
        text(tb_x + 8, tb_y + 26,
             f"材质: SWCH10A | 主体ø26 法兰ø36×6 | 总长48 通孔ø14 | 路线A",
             fs=8, fill="#555") + "\n" +
        text(tb_x + 8, tb_y + 39,
             "冷镦模具工序图 v1.0 | 第三角投影法 | 单位: mm", fs=7, fill="#999")
    )

    notes = ""
    if st.is_solid:
        notes = text(M + 10, total_h - 18,
                     "注: 实心圆柱坯料，无内孔。本工位为镦粗成形。", fs=8, fill="#888")
    elif st.is_blind:
        notes = text(M + 10, total_h - 18,
                     f"注: 盲孔阶段。连皮厚{st.bottom_thickness:.1f}mm。反挤压冲头在后续工位继续加深。",
                     fs=8, fill="#888")
    else:
        notes = text(M + 10, total_h - 18,
                     "注: 通孔已穿透。本工位为尺寸精整。", fs=8, fill="#888")

    svg_inner = (
        SVG_DEFS + "\n" + frame + "\n" + title + "\n" +
        tv_label + "\n" + top_svg + "\n" +
        mv_label + "\n" + main_svg + "\n" +
        rv_label + "\n" + right_svg + "\n" +
        title_block + "\n" + notes
    )

    svg_full = tag("svg", {
        "xmlns": "http://www.w3.org/2000/svg",
        "width": str(int(total_w)), "height": str(int(total_h)),
        "viewBox": f"0 0 {int(total_w)} {int(total_h)}",
        "style": "background:#fff; font-family:SimHei,'Microsoft YaHei',sans-serif;",
    }, content=svg_inner)
    return svg_full


# ============================================================
# 冲头详图 (精简版)
# ============================================================
def draw_punch_detail(st: StationData, x0: float, y0: float) -> Tuple[str, dict]:
    if st.punch is None:
        return "", {"width": 0, "height": 0, "x_right": x0, "y_bot": y0}

    p = st.punch; sp = SCALE_PUNCH
    hold_w = sp * p.d_holder; hold_h = sp * p.L_holder
    root_w = sp * p.d_root; root_h = sp * p.L_root
    trans_h = sp * p.L_transition
    work_w = sp * p.d_work; work_h = sp * p.L_work
    total_h = hold_h + root_h + trans_h + work_h
    max_w = max(hold_w, root_w, work_w)

    punch_cx = x0 + max_w / 2 + 40
    punch_top = y0 + 20
    parts = []

    hw = hold_w / 2; rw = root_w / 2; ww = work_w / 2
    y_hold_top = punch_top; y_hold_bot = punch_top + hold_h
    parts.append(rect(punch_cx - hw, y_hold_top, hold_w, hold_h,
                      fill="url(#hatch_punch)", stroke="#111", sw=1.5))
    parts.append(line(punch_cx - hw, y_hold_top, punch_cx + hw, y_hold_top, stroke="#111", sw=2.0))

    y_root_top = y_hold_bot; y_root_bot = y_root_top + root_h
    parts.append(rect(punch_cx - rw, y_root_top, root_w, root_h,
                      fill="url(#hatch_punch)", stroke="#111", sw=1.5))

    y_trans_top = y_root_bot; y_trans_bot = y_trans_top + trans_h
    parts.append(polygon(
        f"{punch_cx - rw:.0f},{y_trans_top:.0f} {punch_cx + rw:.0f},{y_trans_top:.0f} "
        f"{punch_cx + ww:.0f},{y_trans_bot:.0f} {punch_cx - ww:.0f},{y_trans_bot:.0f}",
        fill="url(#hatch_punch)", stroke="#111", sw=1.2))

    y_work_top = y_trans_bot; y_work_bot = y_work_top + work_h
    parts.append(rect(punch_cx - ww, y_work_top, work_w, work_h,
                      fill="url(#hatch_punch)", stroke="#111", sw=1.5))
    parts.append(line(punch_cx - ww, y_work_bot, punch_cx + ww, y_work_bot, stroke="#111", sw=2.0))

    # 过渡圆角
    rr = sp * p.R_root_fillet
    for sign in [-1, 1]:
        px = punch_cx + sign * hw
        parts.append(path(
            f"M{px:.0f},{y_hold_bot:.0f} L{punch_cx + sign * rw:.0f},{y_hold_bot - rr:.0f} "
            f"A{rr:.0f},{rr:.0f} 0 0,{0 if sign<0 else 1} "
            f"{punch_cx + sign * (rw - rr):.0f},{y_hold_bot:.0f}",
            stroke="#c62828", sw=1.2))

    rs = sp * p.R_step_fillet
    for sign in [-1, 1]:
        parts.append(path(
            f"M{punch_cx + sign * rw:.0f},{y_trans_top:.0f} "
            f"Q{punch_cx + sign * rw:.0f},{y_trans_top + rs:.0f} "
            f"{punch_cx + sign * ww:.0f},{y_trans_top + rs:.0f}",
            stroke="#c62828", sw=1.0, dash="3,2"))

    parts.append(centerline_v(punch_cx, punch_top - 15, y_work_bot, ext=15))

    dim_x_right = punch_cx + max_w / 2 + 60
    parts.append(dim_horizontal(punch_cx - hw, punch_cx + hw, y_hold_top - 10,
                                f"ø{p.d_holder:.1f}", offset=15))
    parts.append(dim_horizontal(punch_cx - rw, punch_cx + rw, y_root_top + root_h/2,
                                f"ø{p.d_root:.1f}", offset=22))
    parts.append(dim_horizontal(punch_cx - ww, punch_cx + ww, y_work_top + work_h/2,
                                f"ø{p.d_work:.2f}", offset=22))

    cur_y = punch_top
    for label, h_px, h_mm in [
        ("夹持段", hold_h, p.L_holder), ("根部", root_h, p.L_root),
        ("过渡段", trans_h, p.L_transition), ("工作段", work_h, p.L_work),
    ]:
        parts.append(dim_vertical(cur_y, cur_y + h_px, dim_x_right,
                                  f"{label}\n{h_mm:.1f}", offset=12))
        cur_y += h_px
    parts.append(dim_vertical(punch_top, y_work_bot, dim_x_right + 30,
                              f"总长{p.L_total:.1f}", offset=14))

    parts.append(text(punch_cx, y_work_bot + 30,
                      f"阶梯式反挤压冲头  L/D={p.L_work/max(p.d_work,0.01):.1f}",
                      fs=11, anchor="middle", bold=True, fill="#1a237e"))

    bounds = {
        "x_left": punch_cx - max_w/2 - 50, "x_right": dim_x_right + 60,
        "y_top": punch_top - 40, "y_bot": y_work_bot + 60,
        "width": max_w + 200, "height": total_h + 140,
    }
    return "\n".join(parts), bounds


# ============================================================
# 模具结构图组装 (4合1: 主视图+俯视图+右视图+冲头详图)
# ============================================================
def compose_die_drawing(st: StationData) -> str:
    M = 40; G = 30
    D = st.max_outer_dia; L = st.length
    r_outer = mm(D) / 2
    tv_r = r_outer + 35
    tv_w = tv_h = tv_r * 2 + 10

    mv_w = mm(D) + 260
    mv_h = mm(L) + 130

    has_punch = st.punch is not None
    if has_punch:
        pv_w = mm(st.punch.d_root, SCALE_PUNCH) + 240
        pv_h = mm(st.punch.L_total, SCALE_PUNCH) + 140
    else:
        pv_w = 200; pv_h = 100

    top_h = max(tv_h, tv_h) + G
    bot_h = max(mv_h, pv_h) + G
    tb_h = 55; title_h = 35

    col1_w = max(tv_w, mv_w)
    col2_w = max(tv_w, pv_w)

    total_w = M + col1_w + G + col2_w + M
    total_h = M + title_h + G + top_h + G + bot_h + G + tb_h + M

    # 各视图位置
    title_y_base = M + title_h
    tv_cx = M + col1_w / 2
    tv_cy = title_y_base + G + tv_h / 2
    rv_cx = M + col1_w + G + col2_w / 2
    rv_cy = tv_cy

    mv_x0 = M + 10
    mv_y0 = tv_cy + tv_h / 2 + G

    # 冲头详图: 右下角，与主视图同行
    pv_x0 = M + col1_w + G + 10
    pv_y0 = mv_y0

    main_svg, _ = draw_main_section(st, mv_x0 + 50, mv_y0 + 15)
    top_svg = draw_top_view(st, tv_cx, tv_cy)
    right_svg = draw_right_section(st, rv_cx, rv_cy)

    punch_svg = ""
    if has_punch:
        punch_svg, _ = draw_punch_detail(st, pv_x0, pv_y0)
    else:
        punch_svg = text(pv_x0 + 50, pv_y0 + 80,
                         "(实心坯料，无反挤压冲头)\n本工位仅完成镦粗成形",
                         fs=10, fill="#888", anchor="middle")

    title_text = text(total_w / 2, M + 18,
                 f"{st.name}  {st.label}  —  模具结构工程图 (含反挤压冲头)",
                 fs=16, anchor="middle", fill="#1a237e", bold=True)

    tv_label = text(tv_cx, tv_cy - tv_h/2 + 10, "俯视图", fs=9, anchor="middle", fill="#666")
    rv_label = text(rv_cx, rv_cy - tv_h/2 + 10, "右视图 — 横截面", fs=9, anchor="middle", fill="#666")
    mv_label = text(mv_x0 + col1_w/2, mv_y0 - 10,
                    "主视图 — 纵向全剖视", fs=9, anchor="middle", fill="#666")
    pv_label = ""
    if has_punch:
        pv_label = text(pv_x0 + col2_w/2, pv_y0 - 10,
                        "反挤压冲头 — 阶梯式结构详图",
                        fs=9, anchor="middle", fill="#c62828")

    frame = rect(8, 8, total_w - 16, total_h - 16, fill="none", stroke="#555", sw=1.2)

    tb_w_box, tb_h_box = 300, 52
    tb_x = total_w - tb_w_box - 20
    tb_y = total_h - tb_h_box - 20
    title_block = (
        rect(tb_x, tb_y, tb_w_box, tb_h_box, fill="#fafafa", stroke="#333", sw=1.0) + "\n" +
        text(tb_x + 8, tb_y + 13, f"零件: 法兰套筒 | {st.name}  {st.label}", fs=8, fill="#222") + "\n" +
        text(tb_x + 8, tb_y + 26,
             f"材质: SWCH10A | 主体ø26 法兰ø36×6 | 总长48 通孔ø14 | 路线A",
             fs=8, fill="#555") + "\n" +
        text(tb_x + 8, tb_y + 39,
             "冷镦模具结构制图 v1.0 | 第三角投影法 | 单位: mm", fs=7, fill="#999")
    )

    notes = text(M + 10, total_h - 18,
                 f"材质: SWCH10A (σs=220MPa) | 机器: CNP-276S (730t) | 路线A",
                 fs=8, fill="#888")

    svg_inner = (
        SVG_DEFS + "\n" + frame + "\n" + title_text + "\n" +
        tv_label + "\n" + top_svg + "\n" +
        rv_label + "\n" + right_svg + "\n" +
        mv_label + "\n" + main_svg + "\n" +
        (pv_label + "\n" if has_punch else "") +
        punch_svg + "\n" +
        title_block + "\n" + notes
    )

    svg_full = tag("svg", {
        "xmlns": "http://www.w3.org/2000/svg",
        "width": str(int(total_w)), "height": str(int(total_h)),
        "viewBox": f"0 0 {int(total_w)} {int(total_h)}",
        "style": "background:#fff; font-family:SimHei,'Microsoft YaHei',sans-serif;",
    }, content=svg_inner)
    return svg_full


# ============================================================
# 输出
# ============================================================
def ensure_dir(path): os.makedirs(path, exist_ok=True)

def save_svg(content, filepath):
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    return os.path.getsize(filepath)


# ============================================================
# 主入口
# ============================================================
def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

    base_out = r"D:\cold_heading_die\output"

    # 输出目录
    dir_views = os.path.join(base_out, "svg_views")
    dir_die = os.path.join(base_out, "svg_die_views")
    ensure_dir(dir_views)
    ensure_dir(dir_die)

    info = PRODUCT_INFO
    print("=" * 65)
    print(f"  法兰套筒 6工位工序图生成器")
    print(f"  产品: 主体ø{info['body_dia']} 法兰ø{info['flange_dia']}×{info['flange_H']}")
    print(f"  总长: {info['total_H']}mm  通孔: ø{info['hole_dia']}mm")
    print(f"  材质: {info['material']} (σs={info['material_sigma']}MPa)")
    print(f"  路线: {info['route']}  机器: {info['machine']}")
    print(f"  线径: ø{info['wire_dia']}mm  切料: {info['cutoff_len']}mm")
    print("=" * 65)

    for n in range(1, 7):
        st = STATIONS[n]
        print(f"\n{'─'*50}")
        print(f"  {st.name}: {st.label}")
        print(f"  外径: ø{st.max_outer_dia:.1f}  长度: {st.length:.1f}mm")
        if st.has_outer_steps:
            steps_desc = " → ".join(f"ø{s.diameter:.0f}×{s.length_from_top:.0f}" for s in st.outer_segments)
            print(f"  外台阶: {steps_desc}")
        if not st.is_solid:
            status = "盲孔" if st.is_blind else "通孔"
            print(f"  内孔: {status}  ø{st.max_hole_dia:.1f}mm  深{st.max_hole_depth:.0f}mm")
            if st.is_blind:
                print(f"  连皮: {st.bottom_thickness:.1f}mm")
            if st.punch:
                p = st.punch
                print(f"  冲头: 工作ø{p.d_work:.2f}×{p.L_work:.1f}  L/D={p.L_work/max(p.d_work,0.01):.1f}")

        # 生成三视图
        svg3 = compose_three_views(st)
        path3 = os.path.join(dir_views, f"{st.name}_三视图.svg")
        sz3 = save_svg(svg3, path3)
        print(f"  [三视图] {path3} ({sz3:,} bytes)")

        # 生成模具结构图
        svg_die = compose_die_drawing(st)
        path_die = os.path.join(dir_die, f"{st.name}_模具结构图.svg")
        sz_die = save_svg(svg_die, path_die)
        print(f"  [模具图] {path_die} ({sz_die:,} bytes)")

    print(f"\n{'='*65}")
    print(f"  ✅ 全部完成！共生成 12 个 SVG 文件:")
    print(f"     三视图: {dir_views}\\  (6个)")
    print(f"     模具结构图: {dir_die}\\  (6个)")
    print(f"{'='*65}")


if __name__ == "__main__":
    main()
