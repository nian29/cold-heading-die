#!/usr/bin/env python3
"""
冷镦模具结构制图 — 三视图 + 反挤压冲头 v3.0
============================================
为每个工位(#1D ~ #6D)生成标准机械工程图，包含：

  1. 主视图 — 纵向全剖视（剖面线 + 中心线）
  2. 俯视图 — 外圆/内孔同心圆 + 十字中心线
  3. 右视图 — 横截面（实心/空心状态 + 剖面线）
  4. 反挤压冲头详图 — 阶梯式设计 + R≥4mm 过渡圆角
  5. 完整尺寸标注（外径、内径、长度、连皮厚度）

冲头设计要点：
  - ML40Cr 反挤压冲头长径比超过安全值 → 采用阶梯式冲头
  - 冲头根部 R≥4mm 过渡圆角
  - 根部粗、头部细，标注完整尺寸供 CAD 直接绘图

用法:
  python render_die_views.py                    # 生成全部 6 个工位
  python render_die_views.py --station 6        # 仅生成 #6D
  python render_die_views.py -s 6 -p            # 生成 #6D 并打印 SVG

输出: D:/cold_heading_die/output/svg_die_views/#6D_模具结构图.svg
"""

import os
import sys
import math
import argparse
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

# ============================================================
# 数据模型
# ============================================================

@dataclass
class HoleSegment:
    """内孔的一段：直径 + 从顶面算起的深度"""
    diameter: float      # mm
    depth_from_top: float  # mm


@dataclass
class PunchData:
    """反挤压冲头几何数据 — 阶梯式设计"""
    # 工作段（头部，细）
    d_work: float         # 工作直径 mm
    L_work: float         # 工作段长度 mm
    # 根部（粗）
    d_root: float         # 根部直径 mm
    L_root: float         # 根部长度 mm
    # 过渡段
    L_transition: float   # 过渡段长度 mm
    d_holder: float       # 夹持段直径 mm
    L_holder: float       # 夹持段长度 mm
    # 圆角
    R_root_fillet: float  # 根部过渡圆角半径 mm（≥4mm）
    R_step_fillet: float  # 阶梯过渡圆角半径 mm
    # 总长
    L_total: float        # 冲头总长 mm

    @property
    def needs_step(self) -> bool:
        """是否需要阶梯设计"""
        return self.L_work / max(self.d_work, 0.01) > 2.5


@dataclass
class OuterStep:
    """外轮廓的一段台阶（用于法兰等异形件）"""
    diameter: float       # 该段外径 mm
    length_from_top: float  # 从顶面算起的该段结束位置 mm


@dataclass
class StationData:
    """单个工位的完整几何数据"""
    name: str
    label: str
    outer_dia: float
    length: float
    hole_segments: List[HoleSegment] = field(default_factory=list)
    outer_segments: List[OuterStep] = field(default_factory=list)
    bottom_thickness: float = 0.0
    punch: Optional[PunchData] = None

    @property
    def is_solid(self) -> bool:
        return len(self.hole_segments) == 0

    @property
    def max_hole_dia(self) -> float:
        if self.is_solid:
            return 0.0
        return max(s.diameter for s in self.hole_segments)

    @property
    def min_hole_dia(self) -> float:
        if self.is_solid:
            return 0.0
        return min(s.diameter for s in self.hole_segments)

    @property
    def max_hole_depth(self) -> float:
        if self.is_solid:
            return 0.0
        return self.hole_segments[-1].depth_from_top

    @property
    def is_blind(self) -> bool:
        return (not self.is_solid) and self.bottom_thickness > 0.01

    @property
    def max_outer_dia(self) -> float:
        """最大外径（考虑台阶）"""
        if self.outer_segments:
            return max(s.diameter for s in self.outer_segments)
        return self.outer_dia

    @property
    def has_outer_steps(self) -> bool:
        return len(self.outer_segments) > 0


# ============================================================
# 反挤压冲头设计计算
# ============================================================

def design_stepped_punch(st: StationData) -> Optional[PunchData]:
    """
    根据工位内孔数据，自动计算阶梯式反挤压冲头尺寸。

    设计原则：
      1. 工作直径 = 最小孔径 - 0.02mm（成形间隙）
      2. 长径比 L/D > 2.5 → 必须采用阶梯式
      3. 根部直径 ≥ 工作直径 × 1.5
      4. 根部过渡圆角 R ≥ 4mm（按 ML40Cr 要求）
      5. 阶梯过渡圆角 R ≥ max(3mm, 直径差的 25%)
    """
    if st.is_solid:
        return None

    # 工作段：取最小孔径
    d_work = st.min_hole_dia - 0.02
    hole_depth = st.max_hole_depth

    # 工作段长度 = 孔深 + 余量（考虑材料弹性回复和冲头导向）
    L_work = hole_depth + 4.0

    # 长径比检查
    ld_ratio = L_work / max(d_work, 0.01)

    # 阶梯式设计
    # 根部直径按 1.5~1.8 倍工作直径（取 1.57 ≈ π/2，工程常用比例）
    d_root_raw = d_work * 1.57
    # 圆整到 0.5mm
    d_root = round(d_root_raw * 2) / 2
    # 确保最小直径差 ≥ 6mm（保证阶梯有效）
    if d_root - d_work < 6.0:
        d_root = d_work + 6.0
        d_root = round(d_root * 2) / 2

    # 根部长度 = 总长 × 35%（经验比例，保证根部提供足够支撑）
    L_root = round(L_work * 0.35, 1)
    if L_root < 20:
        L_root = 20.0

    # 过渡段长度（锥形过渡）
    L_transition = round((d_root - d_work) * 0.6, 1)
    if L_transition < 4.0:
        L_transition = 4.0

    # 过渡圆角
    R_root_fillet = max(4.0, round(d_root * 0.18, 1))   # 根部 R≥4mm
    R_step_fillet = max(3.0, round((d_root - d_work) * 0.3, 1))  # 阶梯过渡 R

    # 夹持段
    d_holder = d_root + 6.0
    d_holder = round(d_holder * 2) / 2
    L_holder = 35.0   # 标准夹持长度

    # 总长
    L_total = L_work + L_transition + L_root + L_holder

    return PunchData(
        d_work=d_work,
        L_work=L_work,
        d_root=d_root,
        L_root=L_root,
        L_transition=L_transition,
        d_holder=d_holder,
        L_holder=L_holder,
        R_root_fillet=R_root_fillet,
        R_step_fillet=R_step_fillet,
        L_total=L_total,
    )


# ============================================================
# 产品数据 — 支持多种产品类型
# ============================================================

def build_stations(product: str = "hml16am") -> dict:
    """
    构建工位数据并自动设计冲头。

    product 可选:
      "hml16am"      — ML40Cr 盲孔套筒（原项目）
      "flange_sleeve" — 法兰套筒（圆柱体+法兰边+通孔）
    """
    if product == "flange_sleeve":
        raw = _build_flange_sleeve_stations()
    else:
        raw = _build_hml16am_stations()

    for st in raw.values():
        st.punch = design_stepped_punch(st)

    return raw


def _build_hml16am_stations() -> dict:
    """HML-16AM ML40Cr 盲孔套筒 — 6工位"""
    return {
        1: StationData(name="#1D", label="初成形 (实心圆柱)",
                       outer_dia=28.85, length=41.66),
        2: StationData(name="#2D", label="反挤压开始",
                       outer_dia=28.88, length=40.88,
                       hole_segments=[HoleSegment(14.15, 30.0)],
                       bottom_thickness=10.88),
        3: StationData(name="#3D", label="反挤压深化 + 外侧台阶",
                       outer_dia=28.92, length=42.45,
                       hole_segments=[HoleSegment(14.20, 35.0)],
                       bottom_thickness=7.45),
        4: StationData(name="#4D", label="内台阶成形",
                       outer_dia=28.96, length=44.50,
                       hole_segments=[HoleSegment(14.16, 7.5),
                                      HoleSegment(13.80, 37.0)],
                       bottom_thickness=7.5),
        5: StationData(name="#5D", label="盲孔精整",
                       outer_dia=28.98, length=52.55,
                       hole_segments=[HoleSegment(14.16, 36.0),
                                      HoleSegment(14.12, 48.0)],
                       bottom_thickness=4.55),
        6: StationData(name="#6D", label="成品 (盲孔套筒)",
                       outer_dia=29.02, length=52.55,
                       hole_segments=[HoleSegment(14.15, 36.0),
                                      HoleSegment(14.02, 48.0)],
                       bottom_thickness=4.55),
    }


def _build_flange_sleeve_stations() -> dict:
    """法兰套筒（ø26 主体 + ø36 法兰 + ø14 通孔）— 6工位"""
    return {
        1: StationData(name="#1D", label="初成形 (镦粗坯料)",
                       outer_dia=23.0, length=48.0),
        2: StationData(name="#2D", label="法兰预成形",
                       outer_dia=27.0, length=46.0,
                       outer_segments=[
                           OuterStep(27.0, 40.0),
                           OuterStep(30.0, 46.0),
                       ]),
        3: StationData(name="#3D", label="法兰成形 + 反挤压开始",
                       outer_dia=26.0, length=47.0,
                       outer_segments=[
                           OuterStep(26.0, 41.0),
                           OuterStep(33.0, 47.0),
                       ],
                       hole_segments=[HoleSegment(12.0, 18.0)],
                       bottom_thickness=29.0),
        4: StationData(name="#4D", label="法兰精整 + 孔加深",
                       outer_dia=26.0, length=48.0,
                       outer_segments=[
                           OuterStep(26.0, 42.0),
                           OuterStep(35.0, 48.0),
                       ],
                       hole_segments=[HoleSegment(13.0, 32.0)],
                       bottom_thickness=16.0),
        5: StationData(name="#5D", label="冲孔穿透 + 尺寸接近",
                       outer_dia=26.0, length=48.0,
                       outer_segments=[
                           OuterStep(26.0, 42.0),
                           OuterStep(36.0, 48.0),
                       ],
                       hole_segments=[HoleSegment(13.8, 48.0)],
                       bottom_thickness=0.0),
        6: StationData(name="#6D", label="成品 (法兰套筒)",
                       outer_dia=26.0, length=48.0,
                       outer_segments=[
                           OuterStep(26.0, 42.0),
                           OuterStep(36.0, 48.0),
                       ],
                       hole_segments=[HoleSegment(14.0, 48.0)],
                       bottom_thickness=0.0),
    }


def build_stations_from_data(render_data: dict) -> dict:
    """
    从 station_adapter 的输出构建工位数据（替代硬编码的 _build_*_stations）。

    用法:
        from station_adapter import build_product_data_from_calc
        data = build_product_data_from_calc(calc_result, product_type="nut")
        stations = build_stations_from_data(data["render_data"])

    Args:
        render_data: station_adapter 返回的 render_data 字典，
                     包含 stations: {1: StationData, 2: ..., 6: ...}

    Returns:
        {1: StationData, 2: ..., 6: ...} 带冲头设计
    """
    raw = render_data["stations"]
    for st in raw.values():
        st.punch = design_stepped_punch(st)
    return raw


STATIONS = build_stations("hml16am")  # 默认产品，运行时可覆盖


# ============================================================
# SVG 工具函数（纯字符串拼接，无外部依赖）
# ============================================================

SCALE = 5.0       # px/mm — 主视图比例
SCALE_PUNCH = 4.5  # px/mm — 冲头详图比例（稍大以显示细节）

def mm(val: float, s: float = SCALE) -> float:
    return val * s

def tag(name: str, attrs: dict = None, content: str = "", self_close: bool = False) -> str:
    if attrs is None:
        attrs = {}
    attr_str = " ".join(f'{k}="{v}"' for k, v in attrs.items() if v is not None)
    if self_close:
        return f"<{name} {attr_str}/>"
    return f"<{name} {attr_str}>{content}</{name}>"

def line(x1, y1, x2, y2, stroke="#111", sw=1.0, dash=None, opacity=None) -> str:
    attrs = {"x1": f"{x1:.1f}", "y1": f"{y1:.1f}",
             "x2": f"{x2:.1f}", "y2": f"{y2:.1f}",
             "stroke": stroke, "stroke-width": f"{sw:.2f}"}
    if dash:
        attrs["stroke-dasharray"] = dash
    if opacity:
        attrs["opacity"] = str(opacity)
    return tag("line", attrs, self_close=True)

def circ(cx, cy, r, fill="none", stroke="#111", sw=1.0, dash=None) -> str:
    attrs = {"cx": f"{cx:.1f}", "cy": f"{cy:.1f}", "r": f"{r:.1f}",
             "fill": fill, "stroke": stroke, "stroke-width": f"{sw:.2f}"}
    if dash:
        attrs["stroke-dasharray"] = dash
    return tag("circle", attrs, self_close=True)

def rect(x, y, w, h, fill="none", stroke="#111", sw=1.0, rx=0, **extra) -> str:
    attrs = {"x": f"{x:.1f}", "y": f"{y:.1f}",
             "width": f"{w:.1f}", "height": f"{h:.1f}",
             "fill": fill, "stroke": stroke, "stroke-width": f"{sw:.2f}"}
    if rx > 0:
        attrs["rx"] = f"{rx:.1f}"
    attrs.update({k.replace("_", "-"): str(v) for k, v in extra.items()})
    return tag("rect", attrs, self_close=True)

def text(x, y, txt, fs=10, fill="#111", anchor="start", bold=False, tx=None,
         font_family="SimHei,'Microsoft YaHei',sans-serif") -> str:
    attrs = {"x": f"{x:.1f}", "y": f"{y:.1f}",
             "font-size": str(fs), "fill": fill,
             "text-anchor": anchor,
             "font-weight": "bold" if bold else "normal",
             "font-family": font_family}
    if tx:
        attrs["transform"] = tx
    return tag("text", attrs, content=str(txt))

def polygon(pts: str, fill="#111", stroke="none", sw=0) -> str:
    attrs = {"points": pts, "fill": fill}
    if stroke != "none":
        attrs["stroke"] = stroke
        attrs["stroke-width"] = f"{sw:.2f}"
    return tag("polygon", attrs, self_close=True)

def group(content: str, **attrs) -> str:
    a = {k.replace("_", "-"): str(v) for k, v in attrs.items()}
    return tag("g", a, content="\n" + content + "\n")

def path(d: str, fill="none", stroke="#111", sw=1.0, dash=None) -> str:
    attrs = {"d": d, "fill": fill, "stroke": stroke, "stroke-width": f"{sw:.2f}"}
    if dash:
        attrs["stroke-dasharray"] = dash
    return tag("path", attrs, self_close=True)


# ============================================================
# SVG 定义（剖面线图案、箭头标记）
# ============================================================

SVG_DEFS = """<defs>
    <!-- 45° 剖面线（左侧壁） -->
    <pattern id="hatch45" patternUnits="userSpaceOnUse" width="5" height="5"
             patternTransform="rotate(45)">
      <line x1="0" y1="0" x2="0" y2="5" stroke="#555" stroke-width="0.4"/>
    </pattern>
    <!-- -45° 剖面线（右侧壁） -->
    <pattern id="hatch135" patternUnits="userSpaceOnUse" width="5" height="5"
             patternTransform="rotate(-45)">
      <line x1="0" y1="0" x2="0" y2="5" stroke="#555" stroke-width="0.4"/>
    </pattern>
    <!-- 冲头剖面线（更密） -->
    <pattern id="hatch_punch" patternUnits="userSpaceOnUse" width="4" height="4"
             patternTransform="rotate(45)">
      <line x1="0" y1="0" x2="0" y2="4" stroke="#c62828" stroke-width="0.3"/>
    </pattern>
    <!-- 尺寸箭头 -->
    <marker id="arrow_start" markerWidth="8" markerHeight="6" refX="0" refY="3"
            orient="auto" markerUnits="userSpaceOnUse">
      <polygon points="8,0 0,3 8,6" fill="#111"/>
    </marker>
    <marker id="arrow_end" markerWidth="8" markerHeight="6" refX="8" refY="3"
            orient="auto" markerUnits="userSpaceOnUse">
      <polygon points="0,0 8,3 0,6" fill="#111"/>
    </marker>
  </defs>"""


# ============================================================
# 绘图基元 — 中心线、尺寸标注
# ============================================================

def centerline_v(x, y1, y2, ext=15) -> str:
    """垂直中心线（点划线），用于回转体主视图"""
    return line(x, y1 - ext, x, y2 + ext, stroke="#666", sw=0.7, dash="14,3,2,3")

def centerline_h(y, x1, x2, ext=15) -> str:
    """水平中心线"""
    return line(x1 - ext, y, x2 + ext, y, stroke="#666", sw=0.7, dash="14,3,2,3")

def cross_centerlines(cx, cy, r, ext=10) -> str:
    """十字中心线（用于圆视图）"""
    return (centerline_h(cy, cx - r, cx + r, ext) + "\n" +
            centerline_v(cx, cy - r, cy + r, ext))

def dim_horizontal(x1, x2, y, label: str, offset=22, above=True) -> str:
    """水平尺寸标注（带箭头）"""
    aw, ah = 6, 3.5
    y_off = y + offset if above else y - offset
    mid = (x1 + x2) / 2
    return (
        line(x1, y, x1, y_off, stroke="#111", sw=0.4) + "\n" +
        line(x2, y, x2, y_off, stroke="#111", sw=0.4) + "\n" +
        line(x1, y_off, x2, y_off, stroke="#111", sw=0.5,
             dash=None) + "\n" +
        # 左箭头
        polygon(f"{x1:.0f},{y_off:.0f} {x1+aw:.0f},{y_off-ah:.0f} {x1+aw:.0f},{y_off+ah:.0f}") + "\n" +
        # 右箭头
        polygon(f"{x2:.0f},{y_off:.0f} {x2-aw:.0f},{y_off-ah:.0f} {x2-aw:.0f},{y_off+ah:.0f}") + "\n" +
        text(mid, y_off - 7, label, fs=9, anchor="middle")
    )

def dim_vertical(y1, y2, x, label: str, offset=28, right=True) -> str:
    """垂直尺寸标注（带箭头）"""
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
    """水平引出线标注"""
    off = 32 if to_left else -32
    return (
        line(x, y, x - off, y, stroke="#111", sw=0.4) + "\n" +
        text(x - off - 4, y + 3, label, fs=8, anchor="end" if to_left else "start")
    )

def dim_radius(cx, cy, r, angle_deg, label: str) -> str:
    """半径标注"""
    rad = math.radians(angle_deg)
    tx = cx + r * math.cos(rad)
    ty = cy - r * math.sin(rad)
    ex = tx + 20 * math.cos(rad)
    ey = ty - 20 * math.sin(rad)
    return (
        line(tx, ty, ex, ey, stroke="#111", sw=0.4) + "\n" +
        text(ex + 4, ey + 3, label, fs=8, anchor="start")
    )


# ============================================================
# 视图 1：主视图 — 纵向全剖视 + 冲头虚线位置
# ============================================================

def draw_main_section(st: StationData, x0: float, y0: float) -> Tuple[str, dict]:
    """
    主视图：零件轴垂直（站立），沿中心线全剖。
    同时在剖面内用虚线绘制反挤压冲头的位置。
    返回 (SVG片段, 边界信息)。
    """
    D = st.outer_dia
    L = st.length
    pw = mm(D)       # 零件宽度（基础外径）
    ph = mm(L)       # 零件高度

    # 计算实际最大宽度（考虑外台阶）
    max_dia = st.max_outer_dia
    max_pw = mm(max_dia)
    cx = max_pw / 2    # 中心线 X（相对）

    parts = []

    # ---- 剖面线填充 ----
    if st.has_outer_steps:
        # 有外台阶：分段画剖面线
        prev_y = y0
        prev_hw = mm(st.outer_segments[0].diameter) / 2
        for step in st.outer_segments:
            step_y = y0 + mm(step.length_from_top)
            step_hw = mm(step.diameter) / 2
            seg_h = step_y - prev_y

            # 这段的剖面线（左侧和右侧分别画）
            if seg_h > 0:
                # 左侧：从中心线到左轮廓
                parts.append(rect(x0 + cx - step_hw, prev_y, step_hw, seg_h,
                                  fill="url(#hatch45)", stroke="none"))
                # 右侧：从中心线到右轮廓
                parts.append(rect(x0 + cx, prev_y, step_hw, seg_h,
                                  fill="url(#hatch135)", stroke="none"))
                # 如果这段比上一段窄，多了的部分需要白色覆盖（台阶凹陷处）
                if step_hw < prev_hw:
                    parts.append(rect(x0 + cx - prev_hw, prev_y, prev_hw - step_hw, seg_h,
                                      fill="#fff", stroke="none"))
                    parts.append(rect(x0 + cx + step_hw, prev_y, prev_hw - step_hw, seg_h,
                                      fill="#fff", stroke="none"))

            prev_y = step_y
            prev_hw = step_hw
    else:
        # 简单圆柱：原有逻辑
        pw_simple = mm(D)
        cx_simple = pw_simple / 2
        parts.append(rect(x0, y0, cx_simple, ph, fill="url(#hatch45)", stroke="none"))
        parts.append(rect(x0 + cx_simple, y0, cx_simple, ph, fill="url(#hatch135)", stroke="none"))
        cx = cx_simple  # 保持兼容

    # 挖掉内孔区域（白色）
    for seg in st.hole_segments:
        hd = mm(seg.diameter) / 2
        hh = mm(seg.depth_from_top)
        parts.append(rect(x0 + cx - hd, y0, hd * 2, hh, fill="#fff", stroke="none"))

    # ---- 外轮廓（粗实线）----
    sw_o = 2.0
    if st.has_outer_steps:
        # 画外台阶轮廓
        prev_y = y0
        prev_hw = mm(st.outer_segments[0].diameter) / 2
        # 顶线
        parts.append(line(x0 + cx - prev_hw, y0, x0 + cx + prev_hw, y0, stroke="#111", sw=sw_o))
        for step in st.outer_segments:
            step_y = y0 + mm(step.length_from_top)
            step_hw = mm(step.diameter) / 2
            # 竖线
            if step_hw != prev_hw:
                # 台阶处：横线 + 竖线
                parts.append(line(x0 + cx - prev_hw, prev_y, x0 + cx - prev_hw, step_y, stroke="#111", sw=sw_o))
                parts.append(line(x0 + cx + prev_hw, prev_y, x0 + cx + prev_hw, step_y, stroke="#111", sw=sw_o))
                parts.append(line(x0 + cx - prev_hw, step_y, x0 + cx - step_hw, step_y, stroke="#111", sw=sw_o))
                parts.append(line(x0 + cx + prev_hw, step_y, x0 + cx + step_hw, step_y, stroke="#111", sw=sw_o))
            else:
                parts.append(line(x0 + cx - step_hw, prev_y, x0 + cx - step_hw, step_y, stroke="#111", sw=sw_o))
                parts.append(line(x0 + cx + step_hw, prev_y, x0 + cx + step_hw, step_y, stroke="#111", sw=sw_o))
            prev_y = step_y
            prev_hw = step_hw
        # 底线
        parts.append(line(x0 + cx - prev_hw, y0 + ph, x0 + cx + prev_hw, y0 + ph, stroke="#111", sw=sw_o))
    else:
        # 简单圆柱
        pw_simple = mm(D)
        parts.append(line(x0, y0, x0, y0 + ph, stroke="#111", sw=sw_o))
        parts.append(line(x0 + pw_simple, y0, x0 + pw_simple, y0 + ph, stroke="#111", sw=sw_o))
        parts.append(line(x0, y0, x0 + pw_simple, y0, stroke="#111", sw=sw_o))
        parts.append(line(x0, y0 + ph, x0 + pw_simple, y0 + ph, stroke="#111", sw=sw_o))

    # ---- 内孔轮廓 ----
    for i, seg in enumerate(st.hole_segments):
        hd = mm(seg.diameter) / 2
        hy = y0 + mm(seg.depth_from_top)
        # 孔壁
        parts.append(line(x0 + cx - hd, y0, x0 + cx - hd, hy, stroke="#111", sw=1.2))
        parts.append(line(x0 + cx + hd, y0, x0 + cx + hd, hy, stroke="#111", sw=1.2))
        # 孔底横线（仅最末段，且为盲孔时）
        if i == len(st.hole_segments) - 1:
            if st.is_blind:
                parts.append(line(x0 + cx - hd, hy, x0 + cx + hd, hy, stroke="#111", sw=1.2))

        # 台阶过渡线
        if i < len(st.hole_segments) - 1:
            seg_next = st.hole_segments[i + 1]
            lhd = mm(seg_next.diameter) / 2
            uhd = mm(seg.diameter) / 2
            step_y = y0 + mm(seg.depth_from_top)
            # 台阶横线
            parts.append(line(x0 + cx - lhd, step_y, x0 + cx + lhd, step_y, stroke="#111", sw=1.0))
            # 直径差竖线
            if abs(uhd - lhd) > 0.1:
                parts.append(line(x0 + cx - uhd, step_y, x0 + cx - lhd, step_y, stroke="#111", sw=1.0))
                parts.append(line(x0 + cx + uhd, step_y, x0 + cx + lhd, step_y, stroke="#111", sw=1.0))

    # 盲孔底部 — 添加剖面线
    if st.is_blind:
        last_seg = st.hole_segments[-1]
        bot_h = mm(st.bottom_thickness)
        bot_y = y0 + mm(last_seg.depth_from_top)
        hd_last = mm(last_seg.diameter) / 2
        # 左右壁底部剖面线
        parts.append(rect(x0, bot_y, cx - hd_last, bot_h, fill="url(#hatch45)", stroke="none"))
        parts.append(rect(x0 + cx + hd_last, bot_y, cx - hd_last, bot_h, fill="url(#hatch135)", stroke="none"))
        # 孔底中央剖面线
        parts.append(rect(x0 + cx - hd_last, bot_y, hd_last * 2, bot_h, fill="url(#hatch45)", stroke="none"))

    # ---- 中心线 ----
    parts.append(centerline_v(x0 + cx, y0, y0 + ph, ext=18))

    # ---- 反挤压冲头虚线位置 ----
    if st.punch:
        p = st.punch
        # 冲头工作段轮廓（虚线），在零件内部
        punch_r = mm(p.d_work) / 2
        punch_top = y0 - mm(8)      # 冲头伸出零件上方
        punch_bot = y0 + mm(p.L_work - 5)  # 冲头到达接近底部

        # 冲头左侧轮廓虚线
        parts.append(line(x0 + cx - punch_r, punch_top,
                          x0 + cx - punch_r, punch_bot,
                          stroke="#c62828", sw=1.0, dash="6,3"))
        # 冲头右侧轮廓虚线
        parts.append(line(x0 + cx + punch_r, punch_top,
                          x0 + cx + punch_r, punch_bot,
                          stroke="#c62828", sw=1.0, dash="6,3"))
        # 冲头底端虚线
        parts.append(line(x0 + cx - punch_r, punch_bot,
                          x0 + cx + punch_r, punch_bot,
                          stroke="#c62828", sw=1.0, dash="6,3"))

        # 冲头标识文字
        parts.append(text(x0 + cx + punch_r + 8, punch_top + 15,
                          "← 反挤压冲头", fs=8, fill="#c62828"))

    # ---- 尺寸标注 ----
    # 外径
    if st.has_outer_steps:
        # 标注每段外径
        for i, step in enumerate(st.outer_segments):
            step_hw = mm(step.diameter) / 2
            step_y = y0 + mm(step.length_from_top)
            if i == 0:
                prev_y = y0
            else:
                prev_y = y0 + mm(st.outer_segments[i-1].length_from_top)
            seg_mid_y = (prev_y + step_y) / 2
            # 引出线标注直径
            x_left = x0 + cx - step_hw
            parts.append(dim_leader_h(x_left, seg_mid_y,
                                      f"φ{step.diameter:.1f}", to_left=True))
        # 法兰台阶高度标注
        if len(st.outer_segments) > 1:
            for i in range(1, len(st.outer_segments)):
                prev_step = st.outer_segments[i-1]
                curr_step = st.outer_segments[i]
                step_y = y0 + mm(prev_step.length_from_top)
                flange_h = curr_step.length_from_top - prev_step.length_from_top
                parts.append(dim_vertical(step_y, y0 + mm(curr_step.length_from_top),
                                          x0 + cx + max_pw/2 + 10,
                                          f"{flange_h:.1f}", offset=18))
        parts.append(dim_horizontal(x0 + cx - max_pw/2, x0 + cx + max_pw/2,
                                    y0 + ph + 10, f"φ{max_dia:.1f}", offset=20))
    else:
        parts.append(dim_horizontal(x0, x0 + pw_simple, y0 + ph + 10, f"φ{D:.2f}", offset=20))
    # 总长
    dim_x_right = x0 + cx + max_pw / 2 + 10 if st.has_outer_steps else x0 + pw_simple + 10
    parts.append(dim_vertical(y0, y0 + ph, dim_x_right, f"{L:.2f}", offset=28))

    # 内孔直径标注
    if not st.is_solid:
        # 标注最上层内孔（最大孔径）
        top_seg = st.hole_segments[0]
        top_d = mm(top_seg.diameter) / 2
        label_y = y0 + mm(top_seg.depth_from_top) / 2
        parts.append(dim_leader_h(x0 + cx - top_d, label_y,
                                  f"φ{top_seg.diameter:.2f}", to_left=True))

        # 标注最下层内孔（如果是阶梯孔）
        if len(st.hole_segments) > 1:
            last_seg = st.hole_segments[-1]
            last_d = mm(last_seg.diameter) / 2
            last_label_y = y0 + mm(last_seg.depth_from_top) - mm(5)
            parts.append(dim_leader_h(x0 + cx - last_d, last_label_y,
                                      f"φ{last_seg.diameter:.2f}", to_left=True))

        # 连皮厚度标注（盲孔）
        if st.is_blind:
            bot_y = y0 + mm(st.hole_segments[-1].depth_from_top)
            bot_end = y0 + ph
            parts.append(dim_vertical(bot_y, bot_end, dim_x_right + 28,
                                      f"连皮{st.bottom_thickness:.2f}", offset=18))

    # 台阶深度标注
    if len(st.hole_segments) > 1:
        first_seg = st.hole_segments[0]
        step_y = y0 + mm(first_seg.depth_from_top)
        parts.append(dim_vertical(y0, step_y, dim_x_right + 28,
                                  f"{first_seg.depth_from_top:.1f}", offset=16))

    # 计算有效绘图宽度
    eff_w = max_pw if st.has_outer_steps else pw_simple
    parts_max_x = x0 + eff_w + 170

    bounds = {
        "x_left": x0 - 40,
        "x_right": parts_max_x,
        "y_top": y0 - 70,
        "y_bot": y0 + ph + 50,
        "width": eff_w + 210,
        "height": ph + 120,
        "cx_part": x0 + cx,
    }

    return "\n".join(parts), bounds


# ============================================================
# 视图 2：俯视图
# ============================================================

def draw_top_view(st: StationData, cx: float, cy: float) -> str:
    """俯视图：外圆 + 内孔同心圆 + 十字中心线"""
    D = st.max_outer_dia
    r_outer = mm(D) / 2
    parts = []

    # 十字中心线
    parts.append(cross_centerlines(cx, cy, r_outer, ext=12))

    # 外圆（粗实线）
    parts.append(circ(cx, cy, r_outer, stroke="#111", sw=2.0))

    # 如果有外台阶，画台阶虚线
    if st.has_outer_steps:
        for step in st.outer_segments:
            r_step = mm(step.diameter) / 2
            if abs(r_step - r_outer) > 0.3:
                parts.append(circ(cx, cy, r_step, stroke="#666", sw=0.5, dash="4,4"))

    # 内孔圆
    if not st.is_solid:
        max_d = st.max_hole_dia
        r_max = mm(max_d) / 2
        parts.append(circ(cx, cy, r_max, stroke="#111", sw=1.2))

        # 阶梯内孔虚线
        for seg in st.hole_segments:
            r_seg = mm(seg.diameter) / 2
            if abs(r_seg - r_max) > 0.3:
                parts.append(circ(cx, cy, r_seg, stroke="#666", sw=0.5, dash="4,4"))

    # 标注
    parts.append(text(cx, cy - r_outer - 14, f"ø{D:.2f}", fs=9, anchor="middle", bold=True))
    if st.has_outer_steps:
        for step in st.outer_segments:
            if abs(step.diameter - D) > 0.3:
                parts.append(text(cx, cy + r_outer + 15,
                                  f"台阶ø{step.diameter:.1f}",
                                  fs=8, anchor="middle", fill="#555"))
    if not st.is_solid:
        parts.append(text(cx, cy + r_outer + 28, f"内孔ø{st.max_hole_dia:.2f}",
                          fs=8, anchor="middle", fill="#555"))
        if st.is_blind:
            parts.append(text(cx, cy + r_outer + 40, "(盲孔)", fs=8, anchor="middle", fill="#c62828"))

    return "\n".join(parts)


# ============================================================
# 视图 3：右视图 — 横截面
# ============================================================

def draw_right_section(st: StationData, cx: float, cy: float) -> str:
    """右视图：横截面（最大外径处截面）"""
    D = st.max_outer_dia
    r_outer = mm(D) / 2
    parts = []

    parts.append(cross_centerlines(cx, cy, r_outer, ext=12))

    if st.is_solid:
        parts.append(circ(cx, cy, r_outer, fill="url(#hatch45)", stroke="#111", sw=2.0))
        parts.append(text(cx, cy + r_outer + 20, "实心截面", fs=9, anchor="middle", fill="#c62828", bold=True))
    elif st.is_blind:
        # 底部截面：实心
        parts.append(circ(cx, cy, r_outer, fill="url(#hatch45)", stroke="#111", sw=2.0))
        parts.append(text(cx, cy + r_outer + 20, f"底部截面 (实心, t={st.bottom_thickness:.1f})",
                          fs=8, anchor="middle", fill="#c62828"))
        # 内孔虚线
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
# 视图 4：反挤压冲头详图 — 阶梯式设计
# ============================================================

def draw_punch_detail(st: StationData, x0: float, y0: float) -> Tuple[str, dict]:
    """
    反挤压冲头详图。
    阶梯式设计：根部粗（增强刚性）、头部细（成形工作面）。
    标注完整尺寸，含 R≥4mm 过渡圆角。
    """
    if st.punch is None:
        return "", {"width": 0, "height": 0}

    p = st.punch
    sp = SCALE_PUNCH
    cx = 0  # 相对于 x0 的中心线偏移

    # 冲头各部分尺寸（绘图坐标）
    # 夹持段（最上方）
    hold_w = sp * p.d_holder
    hold_h = sp * p.L_holder
    # 根部
    root_w = sp * p.d_root
    root_h = sp * p.L_root
    # 过渡段
    trans_h = sp * p.L_transition
    # 工作段
    work_w = sp * p.d_work
    work_h = sp * p.L_work

    total_h = hold_h + root_h + trans_h + work_h
    max_w = max(hold_w, root_w, work_w)

    # 冲头中心线 X
    punch_cx = x0 + max_w / 2 + 40  # 左边留标注空间
    # 冲头从顶部开始
    punch_top = y0 + 20

    parts = []

    # ---- 冲头剖面轮廓 ----
    # 夹持段
    hw = hold_w / 2
    y_hold_top = punch_top
    y_hold_bot = punch_top + hold_h
    parts.append(rect(punch_cx - hw, y_hold_top, hold_w, hold_h,
                      fill="url(#hatch_punch)", stroke="#111", sw=1.5))
    parts.append(line(punch_cx - hw, y_hold_top, punch_cx + hw, y_hold_top, stroke="#111", sw=2.0))

    # 根部
    rw = root_w / 2
    y_root_top = y_hold_bot
    y_root_bot = y_root_top + root_h
    parts.append(rect(punch_cx - rw, y_root_top, root_w, root_h,
                      fill="url(#hatch_punch)", stroke="#111", sw=1.5))

    # 根部 → 工作段过渡（锥形 + 圆角）
    rw_small = work_w / 2
    y_trans_top = y_root_bot
    y_trans_bot = y_trans_top + trans_h
    # 使用多边形表示过渡段梯形
    parts.append(polygon(
        f"{punch_cx - rw:.0f},{y_trans_top:.0f} "
        f"{punch_cx + rw:.0f},{y_trans_top:.0f} "
        f"{punch_cx + rw_small:.0f},{y_trans_bot:.0f} "
        f"{punch_cx - rw_small:.0f},{y_trans_bot:.0f}",
        fill="url(#hatch_punch)", stroke="#111", sw=1.2
    ))

    # 工作段（细）
    y_work_top = y_trans_bot
    y_work_bot = y_work_top + work_h
    parts.append(rect(punch_cx - rw_small, y_work_top, work_w, work_h,
                      fill="url(#hatch_punch)", stroke="#111", sw=1.5))
    # 冲头底端
    parts.append(line(punch_cx - rw_small, y_work_bot,
                      punch_cx + rw_small, y_work_bot, stroke="#111", sw=2.0))

    # ---- 过渡圆角绘制 ----
    # 根部圆角 R_root_fillet（夹持段→根部过渡）
    rr = sp * p.R_root_fillet
    # 左上圆角
    parts.append(path(
        f"M{punch_cx - hw:.0f},{y_hold_bot:.0f} "
        f"L{punch_cx - rw:.0f},{y_hold_bot - rr:.0f} "
        f"A{rr:.0f},{rr:.0f} 0 0,0 {punch_cx - rw + rr:.0f},{y_hold_bot:.0f}",
        stroke="#c62828", sw=1.2
    ))
    # 右上圆角
    parts.append(path(
        f"M{punch_cx + hw:.0f},{y_hold_bot:.0f} "
        f"L{punch_cx + rw:.0f},{y_hold_bot - rr:.0f} "
        f"A{rr:.0f},{rr:.0f} 0 0,1 {punch_cx + rw - rr:.0f},{y_hold_bot:.0f}",
        stroke="#c62828", sw=1.2
    ))

    # 阶梯过渡圆角 R_step_fillet
    rs = sp * p.R_step_fillet
    # 左下过渡圆角
    parts.append(path(
        f"M{punch_cx - rw:.0f},{y_trans_top:.0f} "
        f"Q{punch_cx - rw:.0f},{y_trans_top + rs:.0f} "
        f"{punch_cx - rw_small:.0f},{y_trans_top + rs:.0f}",
        stroke="#c62828", sw=1.0, dash="3,2"
    ))
    # 右下过渡圆角
    parts.append(path(
        f"M{punch_cx + rw:.0f},{y_trans_top:.0f} "
        f"Q{punch_cx + rw:.0f},{y_trans_top + rs:.0f} "
        f"{punch_cx + rw_small:.0f},{y_trans_top + rs:.0f}",
        stroke="#c62828", sw=1.0, dash="3,2"
    ))

    # ---- 中心线 ----
    parts.append(centerline_v(punch_cx, punch_top - 15, y_work_bot, ext=15))

    # ---- 冲头尺寸标注 ----
    dim_x_right = punch_cx + max_w / 2 + 60

    # 夹持段直径
    parts.append(dim_horizontal(punch_cx - hw, punch_cx + hw,
                                y_hold_top - 10, f"ø{p.d_holder:.1f}", offset=15))

    # 根部直径
    parts.append(dim_horizontal(punch_cx - rw, punch_cx + rw,
                                y_root_top + root_h / 2,
                                f"ø{p.d_root:.1f}", offset=22))

    # 工作段直径
    parts.append(dim_horizontal(punch_cx - rw_small, punch_cx + rw_small,
                                y_work_top + work_h / 2,
                                f"ø{p.d_work:.2f}", offset=22))

    # 各段长度标注（右侧）— h_px 用于位置，h_mm 用于标签
    cur_y = punch_top
    for label, h_px, h_mm in [
        ("夹持段", hold_h, p.L_holder),
        ("根部", root_h, p.L_root),
        ("过渡段", trans_h, p.L_transition),
        ("工作段", work_h, p.L_work),
    ]:
        parts.append(dim_vertical(cur_y, cur_y + h_px, dim_x_right,
                                  f"{label}\n{h_mm:.1f}", offset=12))
        cur_y += h_px

    # 总长
    parts.append(dim_vertical(punch_top, y_work_bot, dim_x_right + 30,
                              f"总长{p.L_total:.1f}", offset=14))

    # ---- 圆角标注 ----
    # 根部圆角 R
    r_label_y = y_hold_bot - rr - 8
    parts.append(dim_radius(punch_cx - rw, y_hold_bot, rr, 135,
                             f"R{p.R_root_fillet:.1f}"))
    parts.append(dim_radius(punch_cx + rw, y_hold_bot, rr, 45,
                             f"R{p.R_root_fillet:.1f}"))

    # 阶梯过渡圆角 R
    rs_label_y = y_trans_top + rs + 15
    parts.append(text(punch_cx - rw - 45, rs_label_y,
                      f"R{p.R_step_fillet:.1f}", fs=8, fill="#c62828"))

    # ---- 冲头特征标注 ----
    # 阶梯设计说明
    parts.append(text(punch_cx, y_work_bot + 30,
                      f"阶梯式反挤压冲头", fs=11, anchor="middle", bold=True, fill="#1a237e"))
    parts.append(text(punch_cx, y_work_bot + 44,
                      f"L/D={p.L_work / max(p.d_work, 0.01):.1f} | ML40Cr | "
                      f"根部R≥{p.R_root_fillet:.0f}mm",
                      fs=8, anchor="middle", fill="#555"))

    # 材料流入方向箭头
    arrow_y = y_work_top + work_h * 0.4
    for side in [-1, 1]:
        ax = punch_cx + side * (rw_small + 14)
        parts.append(line(ax, arrow_y + 20, ax, arrow_y, stroke="#1565c0", sw=1.5))
        # 箭头头部
        parts.append(polygon(
            f"{ax-4:.0f},{arrow_y+6:.0f} {ax:.0f},{arrow_y:.0f} {ax+4:.0f},{arrow_y+6:.0f}",
            fill="#1565c0"))
    parts.append(text(punch_cx + rw_small + 20, arrow_y + 10,
                      "材料\n流动", fs=7, anchor="middle", fill="#1565c0"))

    bounds = {
        "x_left": punch_cx - max_w / 2 - 50,
        "x_right": dim_x_right + 60,
        "y_top": punch_top - 40,
        "y_bot": y_work_bot + 60,
        "width": max_w + 200,
        "height": total_h + 140,
    }

    return "\n".join(parts), bounds


# ============================================================
# 图纸组装 — 单工位完整工程图
# ============================================================

def compose_die_drawing(st: StationData) -> str:
    """
    为单个工位组装完整模具结构工程图 SVG。
    布局：
      ┌──────────┬──────────┐
      │  俯视图   │  右视图   │
      ├──────────┼──────────┤
      │  主视图   │  冲头详图 │
      │ (全剖视)  │ (阶梯式)  │
      ├──────────┴──────────┤
      │     标题栏 / 注记     │
      └─────────────────────┘
    """
    M = 40     # 页边距
    G = 30     # 视图间距

    D = st.max_outer_dia   # 使用最大外径（含法兰）
    L = st.length

    # ---- 预估各视图大小 ----
    # 俯视图 & 右视图（方形区域，使用最大外径）
    r_outer = mm(D) / 2
    tv_r = r_outer + 35
    tv_w = tv_h = tv_r * 2 + 10

    # 主视图
    mv_w = mm(D) + 240     # 外台阶需要更多标注空间
    mv_h = mm(L) + 120

    # 冲头详图
    has_punch = st.punch is not None
    if has_punch:
        pv_w = mm(st.punch.d_root, SCALE_PUNCH) + 240
        pv_h = mm(st.punch.L_total, SCALE_PUNCH) + 140
    else:
        pv_w = 0
        pv_h = 0

    # ---- 画布尺寸 ----
    # 上半行：俯视图 + 右视图
    top_h = max(tv_h, tv_h) + G
    # 下半行：主视图 + 冲头详图
    bot_h = max(mv_h, pv_h) + G
    # 标题栏
    tb_h = 55
    title_h = 30

    row1_h = top_h
    row2_h = bot_h

    # 列宽
    col1_w = max(tv_w, mv_w)
    col2_w = max(tv_w, pv_w)

    total_w = M + col1_w + G + col2_w + M
    total_h = M + title_h + G + row1_h + G + row2_h + G + tb_h + M

    # ---- 各视图位置 ----
    # 标题
    title_y = M + title_h

    # 俯视图（左上）
    tv_cx = M + col1_w / 2
    tv_cy = title_y + G + tv_h / 2

    # 右视图（右上）
    rv_cx = M + col1_w + G + col2_w / 2
    rv_cy = tv_cy

    # 主视图（左下）
    mv_x0 = M + 10
    mv_y0 = tv_cy + tv_h / 2 + G

    # 冲头详图（右下）
    if has_punch:
        pv_x0 = M + col1_w + G + 10
        pv_y0 = mv_y0
    else:
        pv_x0 = 0
        pv_y0 = 0

    # ---- 绘制各视图 ----
    main_svg, main_bounds = draw_main_section(st, mv_x0 + 30, mv_y0 + 15)
    top_svg = draw_top_view(st, tv_cx, tv_cy)
    right_svg = draw_right_section(st, rv_cx, rv_cy)

    if has_punch:
        punch_svg, punch_bounds = draw_punch_detail(st, pv_x0, pv_y0)
    else:
        punch_svg = text(pv_x0 + 50, pv_y0 + 80,
                         "（实心坯料，无反挤压冲头）\n本工位仅完成镦粗成形",
                         fs=10, fill="#888", anchor="middle")

    # ---- 标题 ----
    title = text(total_w / 2, M + 18,
                 f"{st.name}  {st.label}  —  模具结构工程图（含反挤压冲头）",
                 fs=16, anchor="middle", fill="#1a237e", bold=True)

    # ---- 视图标签 ----
    tv_label = text(tv_cx, tv_cy - tv_h / 2 + 10,
                    "俯视图 (Top View)", fs=9, anchor="middle", fill="#666")
    rv_label = text(rv_cx, rv_cy - tv_h / 2 + 10,
                    "右视图 — 横截面 (Right View)", fs=9, anchor="middle", fill="#666")
    mv_label = text(mv_x0 + col1_w / 2, mv_y0 - 10,
                    "主视图 — 纵向全剖视 (Front — Full Section)", fs=9, anchor="middle", fill="#666")
    if has_punch:
        pv_label = text(pv_x0 + col2_w / 2, pv_y0 - 10,
                        "反挤压冲头 — 阶梯式结构详图 (Punch Detail)", fs=9, anchor="middle", fill="#c62828")

    # ---- 图框 ----
    frame = rect(8, 8, total_w - 16, total_h - 16, fill="none", stroke="#555", sw=1.2)

    # ---- 标题栏 ----
    tb_w, tb_h_box = 300, 52
    tb_x = total_w - tb_w - 20
    tb_y = total_h - tb_h_box - 20
    title_block = (
        rect(tb_x, tb_y, tb_w, tb_h_box, fill="#fafafa", stroke="#333", sw=1.0) + "\n" +
        text(tb_x + 8, tb_y + 13, f"零件: {st.name}  {st.label}", fs=8, fill="#222") + "\n" +
        text(tb_x + 8, tb_y + 26,
             f"材料: ML40Cr | 外径ø{D:.2f} | 长度{L:.2f}",
             fs=8, fill="#555") + "\n" +
        text(tb_x + 8, tb_y + 39,
             "冷镦模具结构制图 v3.0 | 第三角投影法 | 单位: mm", fs=7, fill="#999")
    )

    # ---- 注记 ----
    notes = ""
    if st.is_solid:
        notes = text(M + 10, total_h - 18,
                     "注: 实心圆柱坯料，无内孔。本工位为镦粗成形，后续工位进行反挤压。",
                     fs=8, fill="#888")
    elif st.is_blind:
        segs_desc = " / ".join(f"ø{s.diameter:.2f}×{s.depth_from_top:.0f}"
                               for s in st.hole_segments)
        notes = text(M + 10, total_h - 18,
                     f"注: 盲孔套筒，连皮厚{st.bottom_thickness:.1f}mm。"
                     f"内孔: {segs_desc}。"
                     f"冲头L/D={st.punch.L_work / max(st.punch.d_work, 0.01):.1f}，采用阶梯式设计。",
                     fs=8, fill="#888")

    # 冲头安全提示
    if has_punch and st.punch.needs_step:
        ld = st.punch.L_work / max(st.punch.d_work, 0.01)
        warn = text(M + 10, total_h - 32,
                    f"⚠ 安全提示: 反挤压冲头长径比 L/D={ld:.1f}>2.5，"
                    f"必须采用阶梯式冲头！根部R≥{st.punch.R_root_fillet:.0f}mm，"
                    f"热处理后硬度HRC 58-62。",
                    fs=8, fill="#c62828", bold=True)
        notes = warn + "\n" + notes

    # ---- 组装 ----
    svg_inner = (
        SVG_DEFS + "\n" +
        frame + "\n" +
        title + "\n" +
        tv_label + "\n" +
        top_svg + "\n" +
        rv_label + "\n" +
        right_svg + "\n" +
        mv_label + "\n" +
        main_svg + "\n" +
        (pv_label + "\n" if has_punch else "") +
        punch_svg + "\n" +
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
# 冲头独立详图 — 大比例（单独一页，供 CAD 参考）
# ============================================================

def compose_punch_only(st: StationData) -> str:
    """
    单独生成冲头详图（大比例），方便直接在 CAD 中照图绘制。
    包含所有关键尺寸标注、公差参考、圆角细节。
    """
    if st.punch is None:
        return ""

    p = st.punch
    sp = 8.0  # 大比例 8px/mm，确保细节清晰

    M = 60
    # 冲头绘图尺寸
    hold_w = sp * p.d_holder
    root_w = sp * p.d_root
    work_w = sp * p.d_work
    hold_h = sp * p.L_holder
    root_h = sp * p.L_root
    trans_h = sp * p.L_transition
    work_h = sp * p.L_work
    total_draw_h = hold_h + root_h + trans_h + work_h
    max_w = max(hold_w, root_w, work_w)

    # 画布
    total_w = M + max_w + 350 + M
    total_h = M + 40 + total_draw_h + 80 + M

    punch_cx = M + max_w / 2 + 80   # 冲头中心 X
    punch_top = M + 30

    parts = []

    # ---- 冲头轮廓（线框 + 剖面线） ----
    hw = hold_w / 2
    rw = root_w / 2
    ww = work_w / 2

    # 夹持段
    y1, y2 = punch_top, punch_top + hold_h
    parts.append(rect(punch_cx - hw, y1, hold_w, hold_h,
                      fill="url(#hatch_punch)", stroke="#111", sw=2.0))
    # 根部
    y3 = y2 + root_h
    parts.append(rect(punch_cx - rw, y2, root_w, root_h,
                      fill="url(#hatch_punch)", stroke="#111", sw=2.0))
    # 工作段
    y4 = y3 + trans_h
    y5 = y4 + work_h
    parts.append(rect(punch_cx - ww, y4, work_w, work_h,
                      fill="url(#hatch_punch)", stroke="#111", sw=2.0))

    # 过渡段梯形
    parts.append(polygon(
        f"{punch_cx - rw:.0f},{y3:.0f} {punch_cx + rw:.0f},{y3:.0f} "
        f"{punch_cx + ww:.0f},{y4:.0f} {punch_cx - ww:.0f},{y4:.0f}",
        fill="url(#hatch_punch)", stroke="#111", sw=1.5
    ))

    # 顶部横线
    parts.append(line(punch_cx - hw, y1, punch_cx + hw, y1, stroke="#111", sw=2.5))
    # 底部横线（冲头端面）
    parts.append(line(punch_cx - ww, y5, punch_cx + ww, y5, stroke="#111", sw=2.5))

    # ---- 过渡圆角（红色强调） ----
    rr = sp * p.R_root_fillet
    # 根部圆角（两侧）
    for sign in [-1, 1]:
        px = punch_cx + sign * hw
        parts.append(path(
            f"M{px:.0f},{y2:.0f} "
            f"L{punch_cx + sign * rw:.0f},{y2 - rr:.0f} "
            f"A{rr:.0f},{rr:.0f} 0 0,{0 if sign<0 else 1} "
            f"{punch_cx + sign * (rw - rr):.0f},{y2:.0f}",
            stroke="#c62828", sw=2.0
        ))

    # 阶梯过渡圆角
    rs = sp * p.R_step_fillet
    for sign in [-1, 1]:
        parts.append(path(
            f"M{punch_cx + sign * rw:.0f},{y3:.0f} "
            f"Q{punch_cx + sign * rw:.0f},{y3 + rs:.0f} "
            f"{punch_cx + sign * ww:.0f},{y3 + rs:.0f}",
            stroke="#c62828", sw=1.5, dash="4,3"
        ))

    # ---- 中心线 ----
    parts.append(centerline_v(punch_cx, y1 - 20, y5, ext=20))

    # ---- 尺寸标注 ----
    dim_x_left = punch_cx - max_w / 2 - 60
    dim_x_right = punch_cx + max_w / 2 + 60

    # 各段直径（左侧）
    for y_center, w_val, label in [
        (y1 + hold_h / 2, hold_w, f"ø{p.d_holder:.1f} (夹持)"),
        (y2 + root_h / 2, root_w, f"ø{p.d_root:.1f} (根部)"),
        (y4 + work_h / 2, work_w, f"ø{p.d_work:.2f} (工作)"),
    ]:
        half = w_val / 2
        parts.append(dim_horizontal(punch_cx - half, punch_cx + half,
                                    y_center, label, offset=18))

    # 各段长度（右侧）
    cur_y = y1
    for label, h_val in [
        (f"L1={p.L_holder:.1f}", hold_h),
        (f"L2={p.L_root:.1f}", root_h),
        (f"L3={p.L_transition:.1f}", trans_h),
        (f"L4={p.L_work:.1f}", work_h),
    ]:
        parts.append(dim_vertical(cur_y, cur_y + h_val, dim_x_right,
                                  label, offset=16))
        cur_y += h_val

    # 总长（最右侧）
    parts.append(dim_vertical(y1, y5, dim_x_right + 40,
                              f"总长 L={p.L_total:.1f}mm", offset=18))

    # 底部端面标注
    parts.append(text(punch_cx, y5 + 25, "冲头端面（平整，Ra≤0.4μm）",
                      fs=8, anchor="middle", fill="#555"))

    # ---- 圆角标注 ----
    # 根部圆角
    for sign, angle in [(-1, 135), (1, 45)]:
        cx_r = punch_cx + sign * rw
        parts.append(dim_radius(cx_r, y2, rr + 20, angle,
                                f"R{p.R_root_fillet:.1f}"))

    # 阶梯过渡圆角标注
    parts.append(text(punch_cx - rw - 50, y3 + rs + 12,
                      f"R{p.R_step_fillet:.1f}", fs=8, fill="#c62828"))

    # ---- 技术要求表 ----
    tech_x = punch_cx + max_w / 2 + 160
    tech_y = y1 + 20
    tech_lines = [
        "技术要求:",
        f"1. 材料: ML40Cr (模具钢)",
        f"2. 热处理: HRC 58-62",
        f"3. 根部圆角 R≥{p.R_root_fillet:.0f}mm",
        f"4. 阶梯过渡 R{p.R_step_fillet:.1f}mm",
        f"5. 工作面 Ra≤0.4μm",
        f"6. 同轴度 ≤0.02mm",
        f"7. 冲头长径比 L/D={p.L_work/max(p.d_work,0.01):.1f}",
    ]
    for i, line_text in enumerate(tech_lines):
        bold = (i == 0)
        parts.append(text(tech_x, tech_y + i * 14, line_text,
                          fs=8, fill="#222" if i == 0 else "#555", bold=bold))

    # ---- 标题 ----
    title = text(total_w / 2, M / 2 + 5,
                 f"{st.name} 反挤压冲头 — 阶梯式结构独立详图",
                 fs=15, anchor="middle", fill="#1a237e", bold=True)

    # ---- 图框 + 标题栏 ----
    frame = rect(8, 8, total_w - 16, total_h - 16, fill="none", stroke="#555", sw=1.2)

    tb_w, tb_h_box = 280, 42
    tb_x = total_w - tb_w - 20
    tb_y = total_h - tb_h_box - 16
    title_block = (
        rect(tb_x, tb_y, tb_w, tb_h_box, fill="#fafafa", stroke="#333", sw=1.0) + "\n" +
        text(tb_x + 8, tb_y + 14, f"冲头详图 | {st.name} | ML40Cr", fs=8, fill="#222") + "\n" +
        text(tb_x + 8, tb_y + 27, f"冷镦模具制图 v3.0 | 比例 {SCALE_PUNCH:.0f}:1 | mm",
             fs=7, fill="#999")
    )

    svg_inner = (
        SVG_DEFS + "\n" +
        frame + "\n" +
        title + "\n" +
        "\n".join(parts) + "\n" +
        title_block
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

def ensure_out_dir(path: str):
    os.makedirs(path, exist_ok=True)

def save_svg(content: str, filepath: str) -> str:
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    size = os.path.getsize(filepath)
    return filepath, size


# ============================================================
# 主入口
# ============================================================

def main():
    # Fix Windows stdout encoding
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

    parser = argparse.ArgumentParser(
        description="冷镦模具结构制图 — 三视图 + 反挤压冲头 SVG 生成器"
    )
    parser.add_argument("--product", "-P", type=str, default="hml16am",
                        help="产品类型: hml16am (盲孔套筒) / flange_sleeve (法兰套筒)")
    parser.add_argument("--station", "-s", type=str, default="",
                        help="工位编号，如 6 或 1,3,6（默认全部）")
    parser.add_argument("--out", "-o", type=str,
                        default=r"D:\cold_heading_die\output\svg_die_views",
                        help="输出目录")
    parser.add_argument("--print", "-p", action="store_true",
                        help="打印最后工位的 SVG 代码到终端")
    parser.add_argument("--punch-only", action="store_true",
                        help="仅生成冲头独立详图")
    args = parser.parse_args()

    # 解析工位列表
    if args.station:
        nums = [int(x.strip()) for x in args.station.split(",") if x.strip().isdigit()]
    else:
        nums = list(range(1, 7))

    # 根据产品类型构建数据
    stations = build_stations(args.product)
    product_label = {"hml16am": "HML-16AM 盲孔套筒", "flange_sleeve": "法兰套筒"}.get(args.product, args.product)
    print(f"产品: {product_label}")
    print(f"工位: {nums}")
    print()

    ensure_out_dir(args.out)

    last_content = ""
    for n in nums:
        if n not in stations:
            print(f"[SKIP] 工位 {n} 无数据")
            continue

        st = stations[n]

        if args.punch_only:
            if st.punch is None:
                print(f"[SKIP] 工位 {n} 无需反挤压冲头（实心坯料）")
                continue
            svg = compose_punch_only(st)
            fname = f"{st.name}_冲头详图.svg"
        else:
            svg = compose_die_drawing(st)
            fname = f"{st.name}_模具结构图.svg"

        filepath = os.path.join(args.out, fname)
        saved_path, size = save_svg(svg, filepath)
        print(f"[OK] {saved_path}  ({size:,} bytes)")

        if n == nums[-1]:
            last_content = svg

    if args.print and last_content:
        print("\n" + "=" * 70)
        print(last_content)
        print("=" * 70)

    print(f"\nDone. {len(nums)} drawing(s) -> {args.out}")


if __name__ == "__main__":
    main()
