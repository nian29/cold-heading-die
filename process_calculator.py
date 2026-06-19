"""
冷镦工艺参数计算器 v1.0
========================
输入产品尺寸 → 输出全套工艺参数

功能:
  1. 线材计算（直径 + 切料长度）
  2. 六工位参数分配（S/H/hole 逐工位）
  3. 冷镦力验证（是否超CNP-276S能力）
  4. 镦锻比校核（判断是否需要多工位分配）

用法:
  import process_calculator as pc
  result = pc.calculate(product_specs, machine='CNP-276S')
  pc.print_report(result)
"""

import math

# ============================================================
# 机器参数库
# ============================================================
MACHINES = {
    "CNP-276S": {
        "name": "CNP-276S",
        "stations": 6,
        "max_force_tons": 730,
        "max_cut_dia": 41.0,     # mm
        "max_cut_len": 160.0,     # mm
        "punch_stroke": 45.0,     # mm
        "die_stroke": 165.0,      # mm
        "punch_dia": 138.0,       # mm (max OD)
        "die_dia": 178.0,         # mm (max OD)
        "die_pitch": 190.0,       # mm
        "max_speed": 60,          # pcs/min
    },
    "CNP-206S": {
        "name": "CNP-206S",
        "stations": 6,
        "max_force_tons": 390,
        "max_cut_dia": 30.0,
        "max_cut_len": 120.0,
        "punch_stroke": 35.0,
        "die_stroke": 120.0,
        "max_speed": 80,
    },
    "CNP-306S": {
        "name": "CNP-306S",
        "stations": 6,
        "max_force_tons": 560,
        "max_cut_dia": 36.0,
        "max_cut_len": 140.0,
        "punch_stroke": 40.0,
        "die_stroke": 145.0,
        "max_speed": 70,
    },
    "CNP-416S": {
        "name": "CNP-416S",
        "stations": 4,
        "max_force_tons": 200,
        "max_cut_dia": 20.0,
        "max_cut_len": 80.0,
        "punch_stroke": 25.0,
        "die_stroke": 90.0,
        "max_speed": 100,
    },
    "DBF-254S": {
        "name": "DBF-254S",
        "stations": 4,
        "max_force_tons": 450,
        "max_cut_dia": 28.0,
        "max_cut_len": 110.0,
        "max_speed": 70,
    },
    "DBP-205L": {
        "name": "DBP-205L",
        "stations": 5,
        "max_force_tons": 350,
        "max_cut_dia": 25.0,
        "max_cut_len": 100.0,
        "max_speed": 75,
    },
    "CBP-206I": {
        "name": "CBP-206I",
        "stations": 6,
        "max_force_tons": 450,
        "max_cut_dia": 35.0,
        "max_cut_len": 140.0,
        "punch_stroke": 38.0,
        "die_stroke": 140.0,
        "punch_dia": 120.0,
        "die_dia": 160.0,
        "die_pitch": 170.0,
        "max_speed": 70,
    },
}

# 材料屈服强度 (MPa) — 退火态或冷镦态
MATERIAL_SIGMA = {
    # 低碳冷镦钢
    "ML08AL": 200,
    "ML10AL": 220,
    "ML15AL": 280,
    "SWCH10A": 220,
    "SWCH12A": 280,
    "SWCH15A": 300,
    # 中碳冷镦钢
    "SWCH45K": 400,
    "ML35": 350,
    "ML40Cr": 550,        # 退火态
    # 合金钢
    "SCM435": 800,        # 未经球化退火
    "SCM435_退火": 450,   # 球化退火后
    "SCM440": 850,
    # 硼钢
    "10B21": 300,
    "10B33": 420,
    # 不锈钢
    "304": 520,
    "304HC": 480,         # 冷镦专用304
    "316": 550,
    "302HQ": 450,         # 冷镦专用不锈钢(含3.5%Cu)
    # 铜/铝
    "H62黄铜": 150,
    "6061铝": 100,
}

# 许用变形程度 (一次冷镦不裂的最大变形率)
MAX_DEFORMATION = {
    "ML08AL": 0.80,
    "ML10AL": 0.80,
    "ML15AL": 0.78,
    "SWCH10A": 0.78,
    "SWCH12A": 0.76,
    "SWCH15A": 0.75,
    "SWCH45K": 0.70,
    "ML35": 0.73,
    "ML40Cr": 0.68,
    "SCM435": 0.70,
    "SCM435_退火": 0.75,
    "SCM440": 0.65,
    "10B21": 0.75,
    "10B33": 0.70,
    "304": 0.55,
    "304HC": 0.60,
    "316": 0.50,
    "302HQ": 0.62,
    "H62黄铜": 0.95,
    "6061铝": 0.95,
}


# ============================================================
# 计算核心
# ============================================================
def calc_wire(product_volume, product_S_max, material="ML08AL"):
    """
    计算线材直径和切料长度。

    参数:
      product_volume: 成品体积 (mm³)
      product_S_max:  成品最大对边 S (mm)
      material:       材料牌号

    返回:
      {
        "wire_dia": 推荐线径,
        "wire_dia_range": (最小, 最大),
        "cutoff_len": 切料长度,
        "L_d_ratio": 长径比,
        "volume_check": 线材体积 vs 成品体积,
      }
    """
    # 线径范围: 通常是 S_max × 0.88~0.95
    d_min = product_S_max * 0.88
    d_max = product_S_max * 0.95

    # 按标准线径圆整
    std_dias = [5.0, 5.5, 6.0, 6.5, 7.0, 7.5, 8.0, 8.5, 9.0, 9.5, 10.0,
                10.5, 11.0, 11.5, 12.0, 12.5, 13.0, 13.5, 14.0, 14.5, 15.0,
                15.5, 16.0, 16.5, 17.0, 17.5, 18.0, 18.5, 19.0, 19.5, 20.0,
                21.0, 22.0, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0,
                32.0, 34.0, 36.0, 38.0, 40.0]

    candidates = [d for d in std_dias if d_min <= d <= d_max]
    if not candidates:
        # 放宽范围
        candidates = [d for d in std_dias if product_S_max * 0.8 <= d <= product_S_max]

    wire_d = candidates[len(candidates)//2] if candidates else round(d_min, 1)

    # 切料长度 (体积不变+损耗)
    loss_rate = 0.02  # 2% 损耗
    V_target = product_volume * (1 + loss_rate)
    A_wire = math.pi * wire_d**2 / 4
    cutoff_L = V_target / A_wire

    # 长径比
    L_d_ratio = cutoff_L / wire_d

    return {
        "wire_dia": wire_d,
        "wire_dia_range": (round(d_min, 1), round(d_max, 1)),
        "cutoff_len": round(cutoff_L, 2),
        "L_d_ratio": round(L_d_ratio, 2),
        "volume_check": {
            "product_volume": product_volume,
            "wire_volume": A_wire * cutoff_L,
            "loss_included": True,
        },
    }


def calc_upset_ratio(wire_d, cutoff_L):
    """
    计算镦锻比 S = h₀/d₀
    S≤2.5 → 1次镦够
    2.5<S≤4.5 → 分2次
    S>4.5 → 分3次或先缩径
    """
    S = cutoff_L / wire_d
    if S <= 2.5:
        times = 1
        suggestion = "1次镦够，不需要预镦"
    elif S <= 4.5:
        times = 2
        suggestion = "分2次镦：第1次到60%，第2次完成"
    else:
        times = 3
        suggestion = "分3次镦：50%→30%→20%，或先缩径再镦"

    return {
        "upset_ratio": round(S, 2),
        "upset_times": times,
        "suggestion": suggestion,
    }


def calc_station_params(wire_d, cutoff_L, product_S, product_H, product_hole,
                         product_cbore=0, product_cbore_depth=0):
    """计算六工位参数分配。

    参数:
      wire_d: 线材直径 (mm)
      cutoff_L: 切料长度 (mm)
      product_S: 成品对边 S (mm)
      product_H: 成品高度 H (mm)
      product_hole: 成品通孔直径 (mm)
      product_cbore: 沉孔直径 (mm, 无则0)
      product_cbore_depth: 沉孔深度 (mm)

    返回: 6 个工位的 [{name, af, ac, hole, h_approx, delta_s}, ...]

    注意: 终镦工位S = 成品S - 胀方补偿（冲孔后S会胀大0.1~0.3mm）
    """
    # 胀方补偿：M16以下0.12mm, M17~M24 0.18mm, M27+ 0.25mm
    if product_S < 17:
        expansion = 0.12
    elif product_S < 27:
        expansion = 0.18
    else:
        expansion = 0.25
    die_S = round(product_S - expansion, 2)  # 凹模对边 = 成品S - 补偿

    stations = []

    # 工位形状分配（终镦用 die_S 而不是 product_S）
    S_steps = _distribute_hex(S_start=wire_d * 1.05, S_end=die_S, n_stations=6)

    # H分配 (体积不变)
    H_steps = _distribute_height(V_target=math.pi*wire_d**2/4*cutoff_L,
                                  S_steps=S_steps,
                                  H_final=product_H)

    # 孔径分配
    hole_steps = _distribute_hole(wire_d, product_hole, product_cbore,
                                   product_cbore_depth)

    # 组装
    names = ["#1D", "#2D", "#3D", "#4D", "#5D", "#6D"]
    descs = ["初成形", "预成形", "成形中", "精整", "半精整", "成品"]

    for i in range(6):
        af_val = S_steps[i] if i >= 1 else None  # #1D 还没成六角
        hole_val = hole_steps[i]

        delta = None
        if i >= 2 and S_steps[i-1] is not None and af_val is not None:
            delta = round(af_val - S_steps[i-1], 2)

        stations.append({
            "name": names[i],
            "desc": descs[i],
            "af": af_val,
            "ac": round(2 * af_val / math.sqrt(3), 2) if af_val else None,
            "hole": hole_val,
            "h_approx": round(H_steps[i], 2),
            "delta_s": delta,
        })

    return stations


def _distribute_hex(S_start, S_end, n_stations=6):
    """按线性增量分配六方对边"""
    hex_start_station = 1  # 从 #2D 开始有六角
    hex_stations = n_stations - hex_start_station  # 5 个工位做六角
    total_growth = S_end - S_start
    step = total_growth / hex_stations if hex_stations > 0 else 0

    S_vals = [None] * n_stations
    for i in range(n_stations):
        if i == 0:
            S_vals[i] = None  # #1D 无六角
        else:
            progress = i - hex_start_station + 1
            S_vals[i] = round(S_start + step * progress, 2)

    S_vals[-1] = S_end  # 最后一工位精确等于成品规格
    return S_vals


def _distribute_height(V_target, S_steps, H_final):
    """按体积不变分配各工位高度"""
    H_vals = []
    for i, S in enumerate(S_steps):
        if i == 0 or S is None:
            # #1D: 近似为圆柱
            H_vals.append(round(V_target / (math.pi * (S_steps[1] or 18)**2 / 4), 2)
                          if S_steps[1] else 10)
        else:
            # 六角体积: V = 0.866 × S² × H
            h = V_target / (0.866 * S**2)
            H_vals.append(round(h, 2))

    H_vals[-1] = H_final  # 最后工位精确等于成品高度
    return H_vals


def _distribute_hole(wire_d, product_hole, product_cbore=0, cbore_depth=0):
    """分配各工位孔径"""
    # 孔径逐步从小到大
    # #1D~#2D: 无孔或引导孔
    # #3D: 引导孔（≈成品孔×0.88）
    # #4D: 预冲大孔（≈成品孔×1.15, 实测数据修正, 见PND-005/CASE-013）
    # #5D: 精整孔
    # #6D: 成品孔
    guide_hole = product_hole * 0.8 if product_hole > 0 else None

    if product_cbore > 0:
        return [
            guide_hole,     # #1D
            guide_hole,     # #2D
            guide_hole,     # #3D
            product_cbore,  # #4D 沉孔
            product_cbore,  # #5D 沉孔
            product_hole,   # #6D 成品孔
        ]
    else:
        return [
            guide_hole,     # #1D
            guide_hole,     # #2D
            guide_hole * 1.1 if guide_hole else None,  # #3D
            product_hole * 1.15 if product_hole else None,  # #4D 预冲大孔 (1.15×, 实测修正)
            product_hole,   # #5D
            product_hole,   # #6D
        ]


def calc_force(material, max_diameter, stage="final"):
    """
    冷镦力估算 — Siebel公式修正版
    P = β × σs × A / 1000 → kN
    P(吨) = P(kN) / 9.81

    六角螺母投影面积 A ≈ 0.866 × S² (mm²)
    """
    import math
    beta_map = {"upset": 3.0, "hex_form": 5.0, "final": 5.5, "punch": 7.0}
    beta = beta_map.get(stage, 5.5)
    sigma = MATERIAL_SIGMA.get(material, 400)

    # 投影面积（六角 = 0.866 * S², 非六角 = π*D²/4）
    if stage in ("hex_form", "final"):
        area = 0.866 * max_diameter ** 2  # mm²
    else:
        area = math.pi * max_diameter ** 2 / 4  # mm² 圆形

    P_kN = beta * sigma * area / 1000  # 结果直接是 kN
    P_tons = round(P_kN / 9.81, 1)

    return {
        "force_tons": P_tons,
        "force_kN": round(P_kN, 1),
        "material": material,
        "sigma_MPa": sigma,
        "max_dia_mm": max_diameter,
        "beta": beta,
        "stage": stage,
    }


def validate(result, machine_name="CNP-276S"):
    """验证计算结果：机器约束 + 冲孔应变 + 胀方补偿"""
    import math
    machine = MACHINES.get(machine_name, MACHINES["CNP-276S"])
    warnings = []
    errors = []

    wire = result.get("wire", {})
    force = result.get("force", {})
    product = result.get("product", {})
    stations = result.get("stations", [])

    # --- 机器约束 ---
    if wire.get("wire_dia", 0) > machine["max_cut_dia"]:
        errors.append(f"线径 {wire['wire_dia']}mm > 最大剪断直径 {machine['max_cut_dia']}mm")
    if wire.get("cutoff_len", 0) > machine["max_cut_len"]:
        errors.append(f"切料长度 {wire['cutoff_len']}mm > 最大剪断长度 {machine['max_cut_len']}mm")

    # 冷镦力（大规格M24+用满额定力是正常的，阈值放宽）
    product_S = product.get("S", 0)
    threshold = 0.95 if product_S >= 36 else 0.90 if product_S >= 27 else 0.80
    ft = force.get("force_tons", 0)
    maxf = machine["max_force_tons"]
    if ft > maxf:
        errors.append(f"冷镦力 {ft}t > 机器额定力 {maxf}t")
    elif ft > maxf * threshold:
        if product_S >= 36:
            warnings.append(f"冷镦力 {ft}t 接近额定力（{ft/maxf*100:.0f}%），大规格正常但请密切关注模具状态")
        else:
            warnings.append(f"冷镦力 {ft}t 超过额定力的{threshold*100:.0f}%（{ft/maxf*100:.0f}%），注意安全余量")

    # 镦锻比
    upset = result.get("upset", {})
    if upset.get("upset_ratio", 0) > 6.5:
        errors.append(f"镦锻比 {upset['upset_ratio']} > 6.5，需要先缩径")

    # ★ 反挤压变形率校核（冲孔开裂第一原因）
    hole = product.get("hole", 0)
    if hole > 0 and product_S > 0:
        # 反挤压变形率 = (孔径² / 成品对边内切圆直径²) × 100%
        inner_dia = 2 * product_S / math.sqrt(3)  # 六角内切圆
        extrusion_ratio = (hole ** 2) / (inner_dia ** 2) * 100
        if extrusion_ratio > 75:
            errors.append(f"反挤压变形率 {extrusion_ratio:.0f}% > 75%，冲孔必裂！→ 分两次冲孔或增大内切圆")
        elif extrusion_ratio > 65:
            warnings.append(f"反挤压变形率 {extrusion_ratio:.0f}% 偏高（>65%），建议关注冲孔质量")

    # ★ 深径比校核
    if hole > 0 and product.get("H", 0) > 0:
        depth_ratio = product["H"] / hole
        if depth_ratio > 3.5:
            errors.append(f"深径比 H/φ={depth_ratio:.1f} > 3.5，冲头弯折/断裂风险高！→ 分两次冲孔")
        elif depth_ratio > 2.8:
            warnings.append(f"深径比 H/φ={depth_ratio:.1f} 偏高（>2.8），建议关注冲头状态")

    # ★ 最小壁厚检查
    if hole > 0:
        wall = (2 * product_S / math.sqrt(3) - hole) / 2  # 内切圆半径-孔半径
        if wall < 2.0:
            errors.append(f"壁厚仅{wall:.1f}mm！冲孔后壁太薄必裂 → 减小孔径或增大对边")
        elif wall < 3.5 and product_S >= 24:
            warnings.append(f"壁厚{wall:.1f}mm偏薄（<3.5mm），大规格螺母有开裂风险")

    # ★ 冲孔胀方补偿检查
    last_station = stations[-1] if stations else {}
    last_af = last_station.get("af")
    if last_af is not None and product_S > 0:
        if abs(last_af - product_S) < 0.01:
            warnings.append("终镦工位S=成品S，未考虑冲孔胀方（冲孔后S会胀大0.1~0.3mm）。建议终镦S比成品S小0.15~0.25mm")

    ok = len(errors) == 0
    return {"ok": ok, "warnings": warnings, "errors": errors, "machine": machine["name"]}


# ============================================================
# 主入口
# ============================================================
def calculate(product_S, product_H, product_hole,
              product_cbore=0, product_cbore_depth=0,
              material="ML08AL",
              machine_name="CNP-276S"):
    """
    一键计算全套工艺参数。

    参数:
      product_S:     成品六方对边 (mm) — 必填
      product_H:     成品高度 (mm) — 必填
      product_hole:  成品通孔直径 (mm) — 必填
      product_cbore: 沉孔直径 (mm)
      product_cbore_depth: 沉孔深度 (mm)
      material:      材料牌号
      machine_name:  机器型号

    返回: 完整计算结果字典
    """
    # 1. 成品体积估算
    # 六方体积: V = 0.866 × S² × H — 减去孔的体积
    V_hex = 0.866 * product_S**2 * product_H
    V_hole = math.pi * (product_hole / 2)**2 * product_H
    V_cbore = 0
    if product_cbore > 0 and product_cbore_depth > 0:
        V_cbore = math.pi * (product_cbore / 2)**2 * product_cbore_depth
    V_product = V_hex - V_hole - V_cbore

    # 2. 线材
    wire = calc_wire(V_product, product_S, material)

    # 3. 镦锻比
    upset = calc_upset_ratio(wire["wire_dia"], wire["cutoff_len"])

    # 4. 工位参数
    stations = calc_station_params(
        wire["wire_dia"], wire["cutoff_len"],
        product_S, product_H, product_hole,
        product_cbore, product_cbore_depth
    )

    # 5. 冷镦力
    # 取最大截面直径：镦球阶段的最大直径
    max_station_dia = max(
        (s["af"] for s in stations if s["af"] is not None),
        default=product_S
    )
    force = calc_force(material, max_station_dia)

    # 产品名推断
    if product_S <= 13: product_name = "M6-M8"
    elif product_S <= 17: product_name = "M10"
    elif product_S <= 19: product_name = "M12"
    elif product_S <= 22: product_name = "M14"
    elif product_S <= 24: product_name = "M16"
    elif product_S <= 27: product_name = "M18-M20"
    elif product_S <= 32: product_name = "M22-M24"
    elif product_S <= 41: product_name = "M27-M30"
    else: product_name = f"S{product_S}"

    # 6. 查历史修正
    feedback_applied = []
    try:
        from feedback_db import lookup as fb_lookup
        history = fb_lookup(product_name, material)
        if history.get("found") and history.get("corrections"):
            for param, delta in history["corrections"].items():
                if param == "wire_dia":
                    old = wire["wire_dia"]
                    wire["wire_dia"] = round(old + delta, 2)
                    feedback_applied.append(f"根据历史试模，线径 {old}→{wire['wire_dia']}mm (修正{delta:+.2f})")
    except ImportError:
        pass  # feedback_db 可能还没创建

    result = {
        "product": {
            "S": product_S,
            "H": product_H,
            "hole": product_hole,
            "cbore": product_cbore,
            "cbore_depth": product_cbore_depth,
            "material": material,
            "volume": round(V_product, 2),
            "machine": machine_name,
        },
        "wire": wire,
        "upset": upset,
        "stations": stations,
        "force": force,
        "feedback_applied": feedback_applied,
    }

    # 7. 验证
    result["validation"] = validate(result, machine_name)

    return result


# ============================================================
# 螺栓计算
# ============================================================
def calculate_bolt(head_type, head_dia, head_H, shank_dia, shank_len,
                   thread_len=0, flange_dia=0, flange_H=0,
                   material="ML08AL", machine_name="CNP-276S"):
    """
    螺栓冷镦工艺计算。

    参数:
      head_type: "hex" 六角头 | "flange" 法兰面 | "socket" 内六角 | "round" 半圆头
      head_dia: 头部最大直径 (mm) — 六角头=对边S, 法兰=法兰外径
      head_H: 头部高度 (mm)
      shank_dia: 杆部直径 (mm) — 搓丝前杆径≈螺纹中径
      shank_len: 杆部长度 (mm) — 头部以下不含螺纹
      thread_len: 螺纹段长度 (mm, 无螺纹则为0)
      flange_dia: 法兰直径 (mm, 法兰螺栓才有)
      flange_H: 法兰厚度 (mm, 法兰螺栓才有)
      material: 材料牌号
      machine_name: 机器型号

    返回: 完整计算结果字典
    """
    import math

    # 1. 头部体积
    if head_type == "hex":
        V_head = 0.866 * head_dia**2 * head_H
    elif head_type == "flange":
        V_head = 0.866 * head_dia**2 * head_H  # 六角部分
        if flange_dia > 0 and flange_H > 0:
            V_head += math.pi * (flange_dia/2)**2 * flange_H  # 法兰部分
    elif head_type == "socket":
        V_head = math.pi * (head_dia/2)**2 * head_H * 0.85  # 内六角减孔
    elif head_type == "round":
        V_head = math.pi * (head_dia/2)**2 * head_H * 0.9
    else:
        V_head = 0.866 * head_dia**2 * head_H

    # 2. 杆部体积
    V_shank = math.pi * (shank_dia/2)**2 * shank_len

    # 3. 螺纹段体积（近似，按中径）
    if thread_len > 0:
        V_thread = math.pi * (shank_dia/2)**2 * thread_len
    else:
        V_thread = 0

    # 4. 总体积 + 损耗
    V_total = (V_head + V_shank + V_thread) * 1.03  # 3%损耗

    # 5. 线径（基于杆径，头部通过镦粗成形）
    # 螺栓线径通常等于或略小于杆径
    wire_d = max(shank_dia * 0.95, shank_dia - 0.5)
    # 圆整到标准线径
    std_dias = [5.0,5.5,6.0,6.5,7.0,7.5,8.0,8.5,9.0,9.5,10.0,10.5,11.0,11.5,12.0,
                12.5,13.0,13.5,14.0,14.5,15.0,15.5,16.0,16.5,17.0,17.5,18.0,18.5,19.0,
                19.5,20.0,21.0,22.0,23.0,24.0,25.0,26.0,27.0,28.0,29.0,30.0,32.0,34.0,36.0,38.0,40.0]
    candidates = [d for d in std_dias if d >= wire_d - 0.5 and d <= wire_d + 0.5]
    wire_d = min(candidates, key=lambda d: abs(d-wire_d)) if candidates else round(wire_d, 1)

    # 6. 切料长度
    A_wire = math.pi * wire_d**2 / 4
    cutoff_L = V_total / A_wire

    # 7. 镦锻比（头部成形）
    upset_ratio = cutoff_L / wire_d
    if upset_ratio <= 2.5:
        upset_times, upset_note = 1, "一次镦粗够"
    elif upset_ratio <= 4.5:
        upset_times, upset_note = 2, "分两次镦粗"
    else:
        upset_times, upset_note = 3, "分三次镦粗或先缩径"

    # 8. 冷镦力（头部成形阶段）
    head_force = calc_force(material, head_dia, stage="hex_form")

    # 9. 工位分配
    stations = []
    names = ["切料", "#1D预镦", "#2D头部成形", "#3D精整", "#4D缩径", "#5D成品"]
    for i in range(6):
        if i == 0:
            s_info = {"name": names[i], "desc": "切料",
                      "dia": round(wire_d, 2), "len": round(cutoff_L, 2)}
        elif i == 1:
            s_info = {"name": names[i], "desc": "预镦头部",
                      "dia": round(wire_d * 1.3, 1), "len": round(cutoff_L * 0.7, 1)}
        elif i == 2:
            s_info = {"name": names[i], "desc": "头部成形",
                      "dia": round(head_dia, 1), "len": round(head_H, 1)}
        elif i == 3:
            s_info = {"name": names[i], "desc": "精整头部",
                      "dia": round(head_dia, 1), "len": round(head_H, 1)}
        elif i == 4:
            s_info = {"name": names[i], "desc": "缩径杆部",
                      "dia": round(shank_dia, 1), "len": round(shank_len, 1)}
        else:
            s_info = {"name": names[i], "desc": "成品", "dia": "—", "len": "—"}
        stations.append(s_info)

    result = {
        "product_type": "bolt",
        "head_type": head_type,
        "head": {"dia": head_dia, "H": head_H, "flange_dia": flange_dia, "flange_H": flange_H},
        "shank": {"dia": shank_dia, "len": shank_len, "thread_len": thread_len},
        "material": material,
        "machine": machine_name,
        "wire": {"wire_dia": round(wire_d, 2), "cutoff_len": round(cutoff_L, 2),
                 "L_d_ratio": round(cutoff_L / wire_d, 2) if wire_d > 0 else 0},
        "volume": {"head": round(V_head, 0), "shank": round(V_shank, 0),
                   "thread": round(V_thread, 0), "total": round(V_total, 0)},
        "upset": {"ratio": round(upset_ratio, 2), "times": upset_times, "note": upset_note},
        "force": head_force,
        "stations": stations,
    }

    # 10. 验证
    machine = MACHINES.get(machine_name, MACHINES["CNP-276S"])
    errors, warnings = [], []

    if wire_d > machine["max_cut_dia"]:
        errors.append(f"线径{wire_d}mm超机器最大剪断直径{machine['max_cut_dia']}mm")
    if cutoff_L > machine["max_cut_len"]:
        errors.append(f"切料长度{cutoff_L:.0f}mm超最大长度{machine['max_cut_len']}mm")
    if head_force["force_tons"] > machine["max_force_tons"]:
        errors.append(f"冷镦力{head_force['force_tons']}t超额定力{machine['max_force_tons']}t")
    elif head_force["force_tons"] > machine["max_force_tons"] * 0.85:
        warnings.append(f"冷镦力接近额定力（{head_force['force_tons']/machine['max_force_tons']*100:.0f}%）")

    # 头部镦粗比
    upset_area_ratio = (head_dia / wire_d) ** 2
    if upset_area_ratio > 4:
        errors.append(f"头部镦粗比{upset_area_ratio:.1f}倍>4倍，需要预镦+多次聚积")
    elif upset_area_ratio > 2.5:
        warnings.append(f"头部镦粗比{upset_area_ratio:.1f}倍>2.5，建议分次成形")

    result["validation"] = {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "machine": machine["name"],
    }

    return result


def print_bolt_report(result):
    """打印螺栓计算报告"""
    r = result
    v = r['validation']
    print("=" * 60)
    print(f"  螺栓冷镦工艺计算报告")
    print(f"  类型: {r['head_type']} | 材料: {r['material']} | 机器: {r['machine']}")
    print("=" * 60)

    print(f"\n【产品】")
    if r['head_type'] == 'flange':
        print(f"  法兰螺栓: 头部S={r['head']['dia']} H={r['head']['H']}")
        print(f"  法兰: φ{r['head']['flange_dia']}×{r['head']['flange_H']}mm")
    else:
        print(f"  {r['head_type']}头螺栓: 头部D={r['head']['dia']} H={r['head']['H']}")
    print(f"  杆部: φ{r['shank']['dia']} L={r['shank']['len']}mm 螺纹{r['shank']['thread_len']}mm")

    w = r['wire']
    print(f"\n【线材】")
    print(f"  线径: φ{w['wire_dia']}mm | 切料长度: {w['cutoff_len']:.1f}mm")
    print(f"  长径比: {w['L_d_ratio']}")

    u = r['upset']
    print(f"\n【镦粗】")
    print(f"  镦锻比: {u['ratio']} → {u['note']}")

    f = r['force']
    print(f"\n【冷镦力】")
    print(f"  {f['force_tons']}t ({f['force_kN']}kN) | β={f['beta']} | 材料σs={f['sigma_MPa']}MPa")

    print(f"\n【工位流程】")
    for s in r['stations']:
        dia = s.get('dia', '—')
        le = s.get('len', '—')
        print(f"  {s['name']:<12} {s['desc']:<10} D={dia} L={le}")

    print(f"\n【验证】")
    status = "✅ 通过" if v['ok'] else "❌ 有问题"
    print(f"  {status}")
    for e in v['errors']: print(f"  ❌ {e}")
    for w in v['warnings']: print(f"  ⚠️ {w}")
    print("=" * 60)


# ============================================================
# 输出格式化
# ============================================================
def print_report(result):
    """打印美化的计算报告"""
    p = result["product"]
    w = result["wire"]
    u = result["upset"]
    f = result["force"]
    v = result["validation"]

    print("=" * 60)
    print(f"  冷镦工艺参数计算报告")
    print(f"  机器: {p['machine']}  |  材料: {p['material']}")
    print("=" * 60)

    print(f"\n【产品规格】")
    print(f"  对边 S = {p['S']} mm")
    print(f"  高度 H = {p['H']} mm")
    print(f"  通孔 φ = {p['hole']} mm", end="")
    if p['cbore'] > 0:
        print(f"  |  沉孔 φ{p['cbore']}×深{p['cbore_depth']}mm")
    else:
        print()
    print(f"  成品体积 ≈ {p['volume']:.0f} mm³")

    print(f"\n【线材】")
    print(f"  推荐线径: φ{w['wire_dia']} mm")
    print(f"  线径范围: φ{w['wire_dia_range'][0]}~{w['wire_dia_range'][1]} mm")
    print(f"  切料长度: {w['cutoff_len']} mm")
    print(f"  长径比 L/d = {w['L_d_ratio']}")

    print(f"\n【镦锻比】")
    print(f"  S = h₀/d₀ = {u['upset_ratio']}")
    print(f"  需要镦粗次数: {u['upset_times']}")
    print(f"  建议: {u['suggestion']}")

    print(f"\n【六工位参数】")
    print(f"  {'工位':<8} {'对边S':>8} {'对角e':>8} {'孔径φ':>8} {'ΔS':>8} {'H≈':>8}")
    print(f"  {'-'*50}")
    for s in result["stations"]:
        af_str = f"{s['af']:.2f}" if s['af'] else "—"
        ac_str = f"{s['ac']:.2f}" if s['ac'] else "—"
        hole_str = f"{s['hole']:.2f}" if s['hole'] else "—"
        delta_str = f"{s['delta_s']:.2f}" if s['delta_s'] else "—"
        h_str = f"{s['h_approx']:.2f}"
        print(f"  {s['name']:<6} {af_str:>8} {ac_str:>8} {hole_str:>8} {delta_str:>8} {h_str:>8}")

    print(f"\n【冷镦力】")
    print(f"  估算冷镦力: {f['force_tons']} 吨 ({f['force_kN']} kN)")
    print(f"  材料屈服强度 σs = {f['sigma_MPa']} MPa")
    print(f"  机器额定力 {MACHINES[p['machine']]['max_force_tons']} 吨 → "
          f"使用率 {f['force_tons']/MACHINES[p['machine']]['max_force_tons']*100:.1f}%")

    print(f"\n【约束验证】")
    if v["ok"]:
        print(f"  ✅ 所有约束通过")
    else:
        for e in v["errors"]:
            print(f"  ❌ {e}")
    for w in v.get("warnings", []):
        print(f"  ⚠️  {w}")

    print("=" * 60)


# ============================================================
# 命令行入口
# ============================================================
if __name__ == "__main__":
    # 示例：DL-16 数据
    result = calculate(
        product_S=18.90,
        product_H=15.70,
        product_hole=10.20,
        product_cbore=14.55,
        product_cbore_depth=2.37,
        material="ML08AL",
        machine_name="CNP-276S",
    )
    print_report(result)
