"""
数据适配器：工艺计算器 → 模具结构绘图器
=========================================
桥接 process_calculator.py / cylindrical_calculator.py 与 render_die_views.py，
消除手工抄写尺寸时的笔误。

功能:
  1. 将 process_calculator 的六工位输出转为 render_die_views 的 StationData
  2. 将 cylindrical_calculator 的圆柱件输出转为 StationData
  3. 统一物理验算（支持等径件、法兰件、台阶件的分段求积）

用法:
  from station_adapter import adapt_hex_product, adapt_cylindrical_product, validate_volume

  # 六角螺母 → SVG 模具图
  data = adapt_hex_product(calc_result, product_type="nut")
  stations = data["stations"]  # dict[int, StationData]

  # 圆柱套筒 → SVG 模具图
  data = adapt_cylindrical_product(calc_result)

  # 独立物理验算
  ok, info = validate_volume(shape="flange_sleeve", ...)
"""

import math
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Tuple


# ============================================================
# 物理验算（通用分段求积）
# ============================================================

@dataclass
class VolumeSegment:
    """体积计算段：外径一致的一段"""
    outer_dia: float    # 外径 mm
    length: float       # 段长度 mm


def calc_volume_uniform(outer_dia: float, length: float, hole_dia: float = 0) -> float:
    """
    等径件体积（原公式，仅适用于无台阶件）。

    体积(mm³) = (π/4 × D² × L) - (π/4 × d² × L)
    """
    V_outer = math.pi * (outer_dia / 2) ** 2 * length
    V_hole = math.pi * (hole_dia / 2) ** 2 * length if hole_dia > 0 else 0
    return V_outer - V_hole


def calc_volume_segmented(
    segments: List[VolumeSegment],
    hole_dia: float = 0,
    total_length: float = 0,
) -> float:
    """
    分段求积（适用于法兰件、台阶件）。

    体积 = Σ(每段外径截面积 × 段长) - 内孔截面积 × 总长

    Args:
        segments: 各段外径和长度
        hole_dia: 通孔直径（0=实心）
        total_length: 总长（用于计算孔体积，默认取各段长度之和）

    Returns: 体积 mm³

    示例（法兰套筒）:
        segments = [
            VolumeSegment(26.0, 42.0),   # 主体段
            VolumeSegment(36.0, 6.0),    # 法兰段
        ]
        V = calc_volume_segmented(segments, hole_dia=14.0)
    """
    if total_length <= 0:
        total_length = sum(s.length for s in segments)

    V_outer = 0.0
    for seg in segments:
        V_outer += math.pi * (seg.outer_dia / 2) ** 2 * seg.length

    V_hole = 0.0
    if hole_dia > 0:
        V_hole = math.pi * (hole_dia / 2) ** 2 * total_length

    return V_outer - V_hole


def calc_volume_hex(af: float, height: float, hole_dia: float = 0,
                    cbore_dia: float = 0, cbore_depth: float = 0) -> float:
    """
    六角件体积。

    体积 = 0.866 × S² × H - 孔体积 - 沉孔体积
    """
    V_hex = 0.866 * af ** 2 * height
    V_hole = math.pi * (hole_dia / 2) ** 2 * height if hole_dia > 0 else 0
    V_cbore = 0.0
    if cbore_dia > 0 and cbore_depth > 0:
        V_cbore = math.pi * (cbore_dia / 2) ** 2 * cbore_depth
    return V_hex - V_hole - V_cbore


def validate_volume(
    shape: str,
    calculated_volume: float,
    given_weight_g: float,
    density: float = 7.85,
    loss_rate: float = 0.02,
) -> Tuple[bool, Dict]:
    """
    物理验算：计算重量 vs 标注重量。

    Args:
        shape: "hex" | "uniform" | "flange_sleeve"
        calculated_volume: 计算出的体积 mm³
        given_weight_g: 图纸/用户给的重量 g
        density: 材料密度 g/cm³（默认 7.85 钢）
        loss_rate: 允许的材料损耗率

    Returns:
        (passed, info_dict)
        info_dict 包含: theoretical_weight, deviation_pct, level, message
    """
    theoretical_weight = calculated_volume * density / 1000  # mm³ × g/cm³ → g
    if given_weight_g > 0:
        deviation = abs(theoretical_weight - given_weight_g) / given_weight_g * 100
    else:
        deviation = 0

    if deviation < 5:
        level, msg = "✅", "通过"
    elif deviation < 10:
        level, msg = "⚠️", "警告：偏差偏大但继续"
    else:
        level, msg = "🔴", "硬中断：偏差过大，请核实输入尺寸"

    return deviation < 10, {
        "calculated_volume_mm3": round(calculated_volume, 1),
        "theoretical_weight_g": round(theoretical_weight, 2),
        "given_weight_g": given_weight_g,
        "deviation_pct": round(deviation, 2),
        "level": level,
        "message": msg,
    }


# ============================================================
# 适配器：六角件 process_calculator → render_die_views
# ============================================================

def _hex_to_outer_dia(af: float) -> float:
    """六角对边 → 外接圆直径（凹模内径）"""
    return 2 * af / math.sqrt(3)


def _estimate_hole_depth(station_index: int, total_length: float,
                         is_blind: bool = False) -> float:
    """根据工位序号估算内孔深度"""
    if station_index <= 2:
        return 0  # #1D~#3D 无孔或仅引导孔
    elif station_index == 3:
        return total_length * 0.35  # #4D 孔深约 35%
    elif station_index == 4:
        return total_length * 0.75  # #5D 孔深约 75%
    else:
        return total_length if not is_blind else total_length * 0.90  # #6D


def adapt_hex_product(calc_result: dict, product_type: str = "nut",
                      is_blind: bool = False) -> dict:
    """
    将 process_calculator.calculate() 的输出转为 render_die_views 可用的数据。

    Args:
        calc_result: process_calculator.calculate() 的返回字典
        product_type: "nut" (六角螺母) | "sleeve" (套筒)
        is_blind: 是否盲孔（默认 False=通孔）

    Returns:
        {
            "product_name": str,
            "material": str,
            "product": {...},    # 原始产品参数
            "wire": {...},       # 线材信息
            "volume_check": {...},  # 物理验算结果
            "stations": {1: StationData, 2: ..., 6: ...},  # 适配后的工位数据
        }
    """
    from render_die_views import StationData, HoleSegment, OuterStep

    product = calc_result["product"]
    calc_stations = calc_result["stations"]

    # 物理验算
    V_calc = calc_volume_hex(
        af=product["S"], height=product["H"],
        hole_dia=product.get("hole", 0),
        cbore_dia=product.get("cbore", 0),
        cbore_depth=product.get("cbore_depth", 0),
    )
    # 估算单重（与计算器输出一致）
    theoretical_weight = V_calc * 7.85 / 1000
    vol_check = {
        "volume_mm3": round(V_calc, 1),
        "weight_g": round(theoretical_weight, 2),
        "formula": "六角体积 = 0.866×S²×H - 孔体积 - 沉孔体积",
    }

    # 转换工位
    adapted = {}
    for i, st in enumerate(calc_stations):
        idx = i + 1  # 工位编号 1-6

        # 外径：六角→外接圆
        if st["af"] is not None:
            outer_dia = _hex_to_outer_dia(st["af"])
        else:
            # #1D 无六角，用线径推算
            outer_dia = calc_result["wire"]["wire_dia"] * 1.05

        # 长度
        length = st["h_approx"]

        # 内孔段
        hole_segments = []
        if st["hole"] is not None and st["hole"] > 0:
            depth = _estimate_hole_depth(idx, product["H"], is_blind)
            if depth > 0:
                hole_segments.append(HoleSegment(
                    diameter=st["hole"],
                    depth_from_top=depth,
                ))
                # 如果有沉孔，加一个台阶
                if product.get("cbore", 0) > 0 and idx >= 4:
                    cbore_depth = min(product.get("cbore_depth", 0), depth)
                    hole_segments.insert(0, HoleSegment(
                        diameter=product["cbore"],
                        depth_from_top=cbore_depth,
                    ))

        # 连皮厚度（盲孔）
        bottom_thickness = 0.0
        if is_blind and hole_segments:
            last_depth = hole_segments[-1].depth_from_top
            bottom_thickness = max(0, length - last_depth)

        # 标签
        labels = {
            1: "初成形 (实心圆柱)", 2: "预成形",
            3: "成形中", 4: "精整",
            5: "半精整", 6: "成品",
        }

        adapted[idx] = StationData(
            name=f"#{idx}D",
            label=labels.get(idx, st["desc"]),
            outer_dia=round(outer_dia, 2),
            length=round(length, 2),
            hole_segments=hole_segments,
            outer_segments=[],   # 六角件无外台阶
            bottom_thickness=round(bottom_thickness, 2),
        )

    return {
        "product_name": f"{product_type}_{product['S']:.0f}x{product['H']:.0f}",
        "material": product.get("material", "ML08AL"),
        "product": product,
        "wire": calc_result["wire"],
        "volume_check": vol_check,
        "stations": adapted,
    }


# ============================================================
# 适配器：圆柱件 cylindrical_calculator → render_die_views
# ============================================================

def adapt_cylindrical_product(calc_result: dict,
                              outer_segments: List[dict] = None) -> dict:
    """
    将 cylindrical_calculator.calculate_cylindrical() 的输出转为 StationData。

    Args:
        calc_result: calculate_cylindrical() 的返回字典
        outer_segments: 外台阶定义 [{"dia": 36.0, "length_from_top": 48.0}, ...]
                        法兰件必须提供，等径件省略

    Returns:
        同 adapt_hex_product 的结构
    """
    from render_die_views import StationData, HoleSegment, OuterStep

    product = calc_result["product"]
    calc_stations = calc_result["stations"]

    # 物理验算（分段求积）
    if outer_segments:
        # 兼容两种格式: {"dia"/"outer_dia", "length_from_top"/"length"}
        segs = []
        for s in outer_segments:
            d = s.get("dia") or s.get("outer_dia", 0)
            l = s.get("length_from_top") or s.get("length", 0)
            segs.append(VolumeSegment(outer_dia=d, length=l))
        V_calc = calc_volume_segmented(
            segs,
            hole_dia=product.get("id_small", 0),
            total_length=product["total_len"],
        )
        vol_formula = "分段求积: Σ(π/4×D²×段长) - 孔体积"
    else:
        V_calc = calc_volume_uniform(
            outer_dia=product["od"],
            length=product["total_len"],
            hole_dia=product.get("id_small", 0),
        )
        vol_formula = "等径: π/4×D²×L - 孔体积"

    theoretical_weight = V_calc * 7.85 / 1000
    vol_check = {
        "volume_mm3": round(V_calc, 1),
        "weight_g": round(theoretical_weight, 2),
        "formula": vol_formula,
    }

    # 转换外台阶（兼容两种键名）
    outer_steps = []
    if outer_segments:
        for s in outer_segments:
            d = s.get("dia") or s.get("outer_dia", 0)
            l = s.get("length_from_top") or s.get("length", 0)
            outer_steps.append(OuterStep(
                diameter=d,
                length_from_top=l,
            ))

    # 转换工位
    adapted = {}
    for i, st in enumerate(calc_stations):
        idx = i + 1

        outer_dia = st["od"]
        length = st["len"]

        # 内孔
        hole_segments = []
        if st["id"] is not None and st["id"] > 0:
            hole_segments.append(HoleSegment(
                diameter=st["id"],
                depth_from_top=length if idx >= 5 else length * 0.5,
            ))

        # 盲孔判断
        is_blind = product.get("id_small", 0) == 0
        bottom_thickness = 4.0 if is_blind and hole_segments else 0.0

        labels = {
            1: "初成形", 2: "预成形", 3: "成形中",
            4: "精整", 5: "冲孔", 6: "成品",
        }

        # 外台阶（仅法兰件且后几个工位）
        station_outer_steps = outer_steps if (outer_segments and idx >= 3) else []

        adapted[idx] = StationData(
            name=f"#{idx}D",
            label=labels.get(idx, st["name"]),
            outer_dia=round(outer_dia, 2),
            length=round(length, 2),
            hole_segments=hole_segments,
            outer_segments=station_outer_steps,
            bottom_thickness=round(bottom_thickness, 2),
        )

    return {
        "product_name": f"cylindrical_{product['od']:.0f}x{product['total_len']:.0f}",
        "material": calc_result.get("material", "ML08AL"),
        "product": product,
        "wire": calc_result["wire"],
        "volume_check": vol_check,
        "stations": adapted,
    }


# ============================================================
# 产品数据字典（直接喂给 render_die_views）
# ============================================================

def build_product_data_from_calc(
    calc_result: dict,
    product_type: str = "nut",
    flange_segments: List[dict] = None,
) -> dict:
    """
    一站式转换：计算器输出 → render_die_views ready 的产品数据字典。

    这是推荐入口——AI 在输出工艺参数时，同步生成这个字典，
    直接传给 render_die_views.build_stations_from_data()，
    避免手工抄写任何数字。

    Args:
        calc_result: process_calculator.calculate() 或 cylindrical_calculator 的结果
        product_type: "nut" | "sleeve" | "flange_sleeve" | "cylindrical"
        flange_segments: 法兰台阶数据（仅 flange_sleeve 需要）

    Returns:
        {
            "type": "nut",
            "product_spec": {...},
            "wire_spec": {...},
            "volume_check": {...},
            "station_params": [...],   # 人类可读的六工位参数表
            "render_data": {...},      # 直接喂给 render_die_views
        }
    """
    if product_type in ("nut", "sleeve"):
        adapted = adapt_hex_product(calc_result, product_type)
    elif product_type in ("flange_sleeve", "cylindrical"):
        adapted = adapt_cylindrical_product(calc_result, flange_segments)
    else:
        raise ValueError(f"不支持的产品类型: {product_type}")

    # 人类可读的工位参数表
    param_table = []
    for idx in range(1, 7):
        st = adapted["stations"][idx]
        hole_str = "实心"
        if st.hole_segments:
            holes = [f"φ{h.diameter:.1f}×{h.depth_from_top:.0f}" for h in st.hole_segments]
            hole_str = " + ".join(holes)
        outer_str = f"φ{st.outer_dia:.1f}"
        if st.outer_segments:
            steps = [f"φ{s.diameter:.1f}@{s.length_from_top:.0f}" for s in st.outer_segments]
            outer_str += " [" + ", ".join(steps) + "]"
        param_table.append({
            "station": f"#{idx}D",
            "label": st.label,
            "outer": outer_str,
            "length": f"{st.length:.1f}",
            "hole": hole_str,
            "bottom": f"{st.bottom_thickness:.1f}" if st.bottom_thickness > 0 else "通孔",
        })

    return {
        "type": product_type,
        "product_spec": adapted["product"],
        "wire_spec": adapted["wire"],
        "volume_check": adapted["volume_check"],
        "station_params": param_table,
        "render_data": adapted,
    }


# ============================================================
# 自然语言描述解析器 v1.0
# ============================================================

# 已知材料牌号
KNOWN_MATERIALS = [
    "ML08AL", "ML10AL", "ML15AL", "ML35", "ML40Cr",
    "SWCH10A", "SWCH12A", "SWCH15A", "SWCH45K",
    "SCM435", "SCM440", "SCM435_退火",
    "10B21", "10B33", "20CrMnTi", "20CrMo",
    "45#钢", "40Cr", "45钢",
    "304", "304HC", "316", "302HQ",
    "H62黄铜", "6061铝", "C1022",
]


def parse_product_description(text: str) -> dict:
    """
    从自然语言描述中自动解析产品类型和尺寸参数。

    支持格式:
      "M20螺母 S=30 H=16 孔17.5 ML08AL"
      "法兰套筒 φ26×42 + φ36法兰×6 通孔φ14 40Cr"
      "套筒 φ34×130 孔φ16 20CrMo"
      "螺栓 六角头S=30 H=20 杆φ16长80 螺纹30 ML08AL"
      "螺母 对边18.9 高15.7 孔10.2 沉孔14.55深2.37 ML08AL"

    Returns:
        {
            "product_type": "nut" | "flange_sleeve" | "plain_sleeve" | "bolt" | "unknown",
            "product_name": "自动生成的产品名",
            "material": "ML08AL",
            "dimensions": {...},
            "segments": [...],     # 若有法兰/台阶
            "notes": [...],        # 解析过程中的注意事项
            "confidence": 0-100,   # 解析置信度
        }
    """
    import re

    result = {
        "product_type": "unknown",
        "product_name": "",
        "material": "ML08AL",
        "dimensions": {},
        "segments": [],
        "notes": [],
        "confidence": 100,
    }

    original = text
    text = text.strip()

    # ---- Step 1: 提取材料 ----
    for mat in sorted(KNOWN_MATERIALS, key=len, reverse=True):
        if mat in text:
            result["material"] = mat
            text = text.replace(mat, " ")
            break

    # ---- Step 2: 判定产品类型 ----
    text_lower = text.lower()

    if any(kw in text_lower for kw in ["法兰套筒", "法兰套管", "法兰"]):
        result["product_type"] = "flange_sleeve"
    elif any(kw in text_lower for kw in ["螺栓", "螺钉", "杆部", "螺纹"]):
        result["product_type"] = "bolt"
    elif any(kw in text_lower for kw in ["螺母", "螺帽", "对边", "六角", "S=", "s="]):
        result["product_type"] = "nut"
    elif any(kw in text_lower for kw in ["套筒", "衬套", "套管", "轴套", "管"]):
        result["product_type"] = "plain_sleeve"
    else:
        result["product_type"] = "unknown"
        result["notes"].append("无法自动判定产品类型，请手工确认")
        result["confidence"] -= 40

    # ---- Step 3: 提取 M 前缀（螺母规格） ----
    m_match = re.search(r'M(\d+)', text)
    if m_match:
        result["dimensions"]["M"] = int(m_match.group(1))

    # ---- Step 4: 提取 φ直径×长度 模式 ----
    # 模式: φ26×42, φ36×6, φ14×48 等
    dia_len_matches = re.findall(r'[φφ](\d+\.?\d*)\s*[×xX]\s*(\d+\.?\d*)', text)
    dia_single_matches = re.findall(r'[φφ](\d+\.?\d*)', text)

    # ---- Step 5: 按产品类型提取参数 ----

    if result["product_type"] == "nut":
        _parse_nut(text, result)

    elif result["product_type"] == "flange_sleeve":
        _parse_flange_sleeve(text, dia_len_matches, result)

    elif result["product_type"] == "plain_sleeve":
        _parse_plain_sleeve(text, dia_len_matches, result)

    elif result["product_type"] == "bolt":
        _parse_bolt(text, result)

    # ---- Step 6: 提取通用参数 ----
    # 孔
    hole_match = re.search(r'(?:通孔|孔[径]?)\s*[φφ]?\s*(\d+\.?\d*)', text)
    if not hole_match:
        hole_match = re.search(r'(?:hole|孔径)\s*[=＝:：]\s*(\d+\.?\d*)', text)
    if hole_match:
        result["dimensions"]["hole"] = float(hole_match.group(1))

    # 沉孔
    cbore_match = re.search(r'沉孔\s*[φφ]?\s*(\d+\.?\d*)\s*[×xX深]\s*(\d+\.?\d*)', text)
    if cbore_match:
        result["dimensions"]["cbore"] = float(cbore_match.group(1))
        result["dimensions"]["cbore_depth"] = float(cbore_match.group(2))

    # ---- Step 7: 构建法兰分段数据 ----
    if result["product_type"] == "flange_sleeve":
        _build_flange_segments(result)

    # ---- Step 8: 生成产品名 ----
    dims = result["dimensions"]
    if result["product_type"] == "nut":
        m = dims.get("M", "")
        s = dims.get("S", "")
        h = dims.get("H", "")
        result["product_name"] = f"M{m}螺母_S{s}xH{h}" if m else f"螺母_S{s}xH{h}"
    elif result["product_type"] == "flange_sleeve":
        bd = dims.get("body_dia", "")
        bl = dims.get("body_len", "")
        fd = dims.get("flange_dia", "")
        ft = dims.get("flange_thick", "")
        ho = dims.get("hole", "")
        result["product_name"] = f"法兰套筒_φ{bd}x{bl}+φ{fd}法兰x{ft}_孔{ho}"
    elif result["product_type"] == "plain_sleeve":
        od = dims.get("outer_dia", "")
        le = dims.get("length", "")
        ho = dims.get("hole", "")
        result["product_name"] = f"套筒_φ{od}x{le}_孔{ho}"
    elif result["product_type"] == "bolt":
        hd = dims.get("head_dia", "")
        sd = dims.get("shank_dia", "")
        sl = dims.get("shank_len", "")
        result["product_name"] = f"螺栓_头{hd}_杆φ{sd}x{sl}"

    # ---- Step 9: 置信度修正 ----
    dim_count = len([v for v in result["dimensions"].values() if v])
    if dim_count < 3:
        result["confidence"] -= 30
        result["notes"].append(f"仅提取到{dim_count}个尺寸参数，建议人工复核")

    result["confidence"] = max(0, min(100, result["confidence"]))
    result["tags"] = _generate_tags(result)

    return result


def _parse_nut(text: str, result: dict):
    """解析螺母参数。"""
    import re

    # S=30 / 对边30 / S:30
    s_match = re.search(r'(?:S|s|对边)\s*[=＝:：]?\s*(\d+\.?\d*)', text)
    if s_match:
        result["dimensions"]["S"] = float(s_match.group(1))

    # H=16 / 高16 / H:16
    h_match = re.search(r'(?:H|h|高|高度)\s*[=＝:：]?\s*(\d+\.?\d*)', text)
    if h_match:
        result["dimensions"]["H"] = float(h_match.group(1))

    # M 规格→ 推断 S（如果没给 S）
    if "S" not in result["dimensions"] and "M" in result["dimensions"]:
        m = result["dimensions"]["M"]
        # M6→S10, M8→S13, M10→S17, M12→S19, M14→S22, M16→S24, M20→S30, M24→S36
        m_to_s = {6: 10, 8: 13, 10: 17, 12: 19, 14: 22, 16: 24, 18: 27, 20: 30, 22: 32, 24: 36, 27: 41, 30: 46}
        if m in m_to_s:
            result["dimensions"]["S"] = float(m_to_s[m])
            result["notes"].append(f"由M{m}自动推断对边S={m_to_s[m]}mm，请核对")


def _parse_flange_sleeve(text: str, dia_len_matches: list, result: dict):
    """解析法兰套筒参数。"""
    import re

    dims = result["dimensions"]

    # 从 φ直径×长度 配对中分析
    # 策略：找两个 φD×L 对，大的D是法兰，小的是主体
    if len(dia_len_matches) >= 2:
        pairs = [(float(d), float(l)) for d, l in dia_len_matches]
        pairs.sort(key=lambda x: x[0])  # 按直径从小到大

        # 最小直径×最大长度 → 主体
        # 最大直径×最小长度 → 法兰
        body_d, body_l = pairs[0]
        flange_d, flange_l = pairs[-1]

        # 如果第一个对的长度比直径大很多，是主体
        if body_l > body_d * 1.2:
            dims["body_dia"] = body_d
            dims["body_len"] = body_l
            dims["flange_dia"] = flange_d
            dims["flange_thick"] = flange_l
        else:
            # 否则按位置：φD×L 中长的那个是主体
            sorted_by_len = sorted(pairs, key=lambda x: -x[1])
            dims["body_dia"] = sorted_by_len[0][0]
            dims["body_len"] = sorted_by_len[0][1]
            if len(sorted_by_len) > 1:
                dims["flange_dia"] = sorted_by_len[1][0]
                dims["flange_thick"] = sorted_by_len[1][1]

    # 法兰单独声明（"φ36法兰×6" 或 "法兰φ36×6" 或 "+ φ36法兰×6"）
    flange_match = re.search(r'[+＋]\s*[φφ]?\s*(\d+\.?\d*)\s*法兰\s*[×xX]\s*(\d+\.?\d*)', text)
    if not flange_match:
        flange_match = re.search(r'法兰\s*[φφ]?\s*(\d+\.?\d*)\s*[×xX厚]\s*(\d+\.?\d*)', text)
    if flange_match:
        dims["flange_dia"] = float(flange_match.group(1))
        dims["flange_thick"] = float(flange_match.group(2))

    # 主体声明
    body_match = re.search(r'(?:主体|本体)?\s*[φφ]?\s*(\d+\.?\d*)\s*[×xX]\s*(\d+\.?\d*)', text)
    if body_match:
        # 取第一个匹配作为主体
        d, l = float(body_match.group(1)), float(body_match.group(2))
        if "body_dia" not in dims:
            dims["body_dia"] = d
        if "body_len" not in dims:
            dims["body_len"] = l

    # 总长
    total_match = re.search(r'(?:总长|全长)\s*[=＝:：]?\s*(\d+\.?\d*)', text)
    if total_match and "body_len" in dims:
        dims["total_len"] = float(total_match.group(1))

    # 未指定总长时，body_len 即为总长
    if "total_len" not in dims and "body_len" in dims:
        dims["total_len"] = dims["body_len"]


def _parse_plain_sleeve(text: str, dia_len_matches: list, result: dict):
    """解析圆柱套筒参数。"""
    import re

    dims = result["dimensions"]

    # φ外径×长度
    if dia_len_matches:
        dims["outer_dia"] = float(dia_len_matches[0][0])
        dims["length"] = float(dia_len_matches[0][1])

    # 外径单独声明
    od_match = re.search(r'(?:外径|OD)\s*[=＝:：]?\s*(\d+\.?\d*)', text)
    if od_match and "outer_dia" not in dims:
        dims["outer_dia"] = float(od_match.group(1))

    # 长度单独声明
    len_match = re.search(r'(?:长度|总长|全长|L)\s*[=＝:：]?\s*(\d+\.?\d*)', text)
    if len_match and "length" not in dims:
        dims["length"] = float(len_match.group(1))


def _parse_bolt(text: str, result: dict):
    """解析螺栓参数。"""
    import re

    dims = result["dimensions"]

    # 六角头 S= / 头径
    head_match = re.search(r'(?:六角头|头[部]?)\s*(?:S|D)?\s*[=＝:：]\s*(\d+\.?\d*)', text)
    if head_match:
        dims["head_dia"] = float(head_match.group(1))
        dims["head_type"] = "hex"

    # 头高
    head_h_match = re.search(r'(?:头高|头部H)\s*[=＝:：]\s*(\d+\.?\d*)', text)
    if head_h_match:
        dims["head_H"] = float(head_h_match.group(1))

    # 杆径
    shank_match = re.search(r'(?:杆[部径]?|杆径)\s*[φφ]?\s*(\d+\.?\d*)', text)
    if shank_match:
        dims["shank_dia"] = float(shank_match.group(1))

    # 杆长
    shank_len_match = re.search(r'(?:杆长|杆部[长L])\s*[=＝:：]?\s*(\d+\.?\d*)', text)
    if shank_len_match:
        dims["shank_len"] = float(shank_len_match.group(1))

    # 螺纹长
    thread_match = re.search(r'(?:螺纹|牙长)\s*[=＝:：]?\s*(\d+\.?\d*)', text)
    if thread_match:
        dims["thread_len"] = float(thread_match.group(1))


def _build_flange_segments(result: dict):
    """构建法兰分段数据（供 calc_volume_segmented 使用）。"""
    dims = result["dimensions"]
    body_dia = dims.get("body_dia")
    body_len = dims.get("body_len")
    flange_dia = dims.get("flange_dia")
    flange_thick = dims.get("flange_thick")
    total_len = dims.get("total_len", body_len or 0)

    if not all([body_dia, body_len, flange_dia, flange_thick]):
        return

    # 主体段
    seg_body_len = body_len - flange_thick if total_len == body_len else body_len
    result["segments"] = [
        {"outer_dia": body_dia, "length": seg_body_len},
    ]

    # 法兰段（主体外径到法兰外径的环 + 法兰段主体）
    if flange_dia > body_dia:
        result["segments"].append({
            "outer_dia": flange_dia,
            "length": flange_thick,
        })
    else:
        result["segments"].append({
            "outer_dia": body_dia,
            "length": flange_thick,
        })

    # 修正总长
    seg_total = sum(s["length"] for s in result["segments"])
    if total_len and abs(seg_total - total_len) > 1:
        result["notes"].append(f"分段长度之和({seg_total})与声明总长({total_len})不一致，以总长为准")


def _generate_tags(result: dict) -> list:
    """根据解析结果自动生成标签。"""
    tags = []
    pt = result.get("product_type", "unknown")
    tag_map = {
        "nut": ["螺母", "六角"],
        "flange_sleeve": ["法兰套筒", "外台阶", "分段求积"],
        "plain_sleeve": ["套筒", "圆柱"],
        "bolt": ["螺栓", "镦粗"],
    }
    tags.extend(tag_map.get(pt, []))

    dims = result.get("dimensions", {})
    # 规格标签
    s_or_d = dims.get("S") or dims.get("outer_dia") or dims.get("body_dia", 0)
    if s_or_d < 20:
        tags.append("小规格")
    elif s_or_d > 40:
        tags.append("大规格")
    else:
        tags.append("中规格")

    if dims.get("hole", 0) > 0:
        tags.append("通孔" if not dims.get("bottom_thickness") else "盲孔")
    if dims.get("cbore"):
        tags.append("沉孔")

    tags.append(result.get("material", ""))
    return tags


# ============================================================
# 自测
# ============================================================
if __name__ == "__main__":
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

    print("=" * 60)
    print("  数据适配器自测")
    print("=" * 60)

    # 测试 1：等径件体积
    V1 = calc_volume_uniform(26.0, 48.0, hole_dia=14.0)
    w1 = V1 * 7.85 / 1000
    print(f"\n[等径件] φ26×48 + φ14通孔")
    print(f"  体积: {V1:.0f} mm³  重量: {w1:.1f} g")

    # 测试 2：法兰件分段求积
    segs = [
        VolumeSegment(26.0, 42.0),   # 主体段
        VolumeSegment(36.0, 6.0),    # 法兰段
    ]
    V2 = calc_volume_segmented(segs, hole_dia=14.0, total_length=48.0)
    w2 = V2 * 7.85 / 1000
    print(f"\n[法兰件] φ26×42 + φ36法兰×6 + φ14通孔×48")
    print(f"  体积: {V2:.0f} mm³  重量: {w2:.1f} g")

    # 测试 3：六角件体积
    V3 = calc_volume_hex(30.0, 16.0, hole_dia=17.5)
    w3 = V3 * 7.85 / 1000
    print(f"\n[M20螺母] S=30 H=16 孔φ17.5")
    print(f"  体积: {V3:.0f} mm³  重量: {w3:.1f} g")

    # 测试 4：物理验算
    ok, info = validate_volume("flange_sleeve", V2, given_weight_g=w2)
    print(f"\n[验算] 计算{w2:.1f}g vs 标注{w2:.1f}g → {info['level']} {info['message']} "
          f"(偏差{info['deviation_pct']:.1f}%)")

    # 测试 5：错误偏差
    ok2, info2 = validate_volume("hex", V3, given_weight_g=300)
    print(f"[验算] 计算{w3:.1f}g vs 标注300g → {info2['level']} {info2['message']} "
          f"(偏差{info2['deviation_pct']:.1f}%)")

    # 测试 6：适配器集成
    print(f"\n--- 适配器集成测试 ---")
    try:
        from process_calculator import calculate
        calc = calculate(
            product_S=30.0, product_H=16.0, product_hole=17.5,
            material="ML08AL", machine_name="CNP-276S"
        )
        data = build_product_data_from_calc(calc, product_type="nut")
        print(f"  类型: {data['type']}")
        print(f"  线材: φ{data['wire_spec']['wire_dia']}mm × {data['wire_spec']['cutoff_len']}mm")
        print(f"  验算: {data['volume_check']['formula']}")
        print(f"  理论重量: {data['volume_check']['weight_g']}g")
        print(f"  工位参数表:")
        for row in data["station_params"]:
            print(f"    {row['station']} {row['label']:<8} {row['outer']:<22} "
                  f"L={row['length']:<6} {row['hole']:<16} {row['bottom']}")
        print(f"\n  ✅ 适配器输出 {len(data['render_data']['stations'])} 个工位 StationData")
    except Exception as e:
        print(f"  ❌ 集成测试失败: {e}")
        import traceback
        traceback.print_exc()

    print(f"\n{'=' * 60}")
    print("  自测完成")
