"""
冷镦机参数推荐器 v1.0
=====================
输入工艺计算结果 → 推荐最佳机器设定参数

用法:
  import machine_tuner
  result = machine_tuner.tune(process_result, machine='CNP-276S')

推荐内容:
  1. 最佳生产速度 (pcs/min)
  2. 离合器气压 (MPa)
  3. 各工位润滑油量
  4. 模具预热温度
  5. 安全提醒
"""

from process_calculator import MACHINES, MATERIAL_SIGMA

# ============================================================
# 速度推荐表（CNP-276S）
# 基于线径和材料等级的推荐速度
# ============================================================
SPEED_TABLE = {
    # 线径范围: (低碳钢速度, 中碳钢速度, 合金钢速度, 不锈钢速度) pcs/min
    (5, 10):   (55, 50, 42, 35),
    (11, 15):  (52, 47, 40, 32),
    (16, 20):  (48, 42, 35, 28),
    (21, 25):  (42, 36, 30, 22),
    (26, 30):  (35, 30, 24, 18),
    (31, 35):  (28, 24, 18, 14),
    (36, 41):  (22, 18, 14, 10),
}

# 离合器气压推荐（基于冷镦力占比）
# CNP-276S 离合器额定: 79~82 kg/cm² ≈ 7.7~8.0 MPa (原厂说明书)
PRESSURE_TABLE = [
    # (冷镦力/额定力 比例, 推荐气压 kg/cm²)
    (0.3,  79),
    (0.5,  80),
    (0.6,  80),
    (0.7,  81),
    (0.8,  81),
    (0.9,  82),
    (1.0,  82),
]

# 润滑油量推荐（基于线径和材料）
OIL_TABLE = {
    # 材料类型: (滴/分钟 参考值)
    "low_carbon":  30,
    "mid_carbon":  35,
    "alloy":       40,
    "stainless":   50,
    "copper_alum": 20,
}


def _get_material_type(material):
    """判断材料类型"""
    low = {"ML08AL", "ML10AL", "ML15AL", "SWCH10A", "SWCH12A", "SWCH15A"}
    mid = {"SWCH45K", "ML35"}
    alloy = {"ML40Cr", "SCM435", "SCM435_退火", "SCM440"}
    boron = {"10B21", "10B33"}
    stainless = {"304", "304HC", "316", "302HQ"}
    copper_alum = {"H62黄铜", "6061铝"}

    if material in low:
        return "low_carbon"
    elif material in mid:
        return "mid_carbon"
    elif material in alloy or material in boron:
        return "alloy"
    elif material in stainless:
        return "stainless"
    elif material in copper_alum:
        return "copper_alum"
    return "mid_carbon"


def _recommend_speed(wire_dia, material_type):
    """根据线径和材料类型推荐速度"""
    for (d_min, d_max), speeds in SPEED_TABLE.items():
        if d_min <= wire_dia <= d_max:
            if material_type == "low_carbon":
                return speeds[0]
            elif material_type == "mid_carbon":
                return speeds[1]
            elif material_type == "alloy":
                return speeds[2]
            elif material_type == "stainless":
                return speeds[3]
            elif material_type == "copper_alum":
                return min(speeds[0] + 10, 60)  # 铜铝可以更快
    return 30  # 默认值


def _recommend_pressure(force_tons, max_force_tons):
    """根据冷镦力占比推荐气压"""
    ratio = force_tons / max_force_tons if max_force_tons > 0 else 0.5
    for (r_max, p) in PRESSURE_TABLE:
        if ratio <= r_max:
            return p
    return 0.70


def _recommend_oil(wire_dia, material_type):
    """推荐润滑油量基准"""
    base = OIL_TABLE.get(material_type, 30)
    # 线径越大，油量越多
    factor = wire_dia / 20  # 以20mm为基准
    return round(base * factor)


def tune(process_result, machine_name="CNP-276S"):
    """
    根据工艺计算结果推荐机器设定参数。

    参数:
      process_result: process_calculator.calculate() 的返回值
      machine_name: 机器型号

    返回: 推荐参数字典
    """
    machine = MACHINES.get(machine_name, MACHINES["CNP-276S"])
    product = process_result.get("product", {})
    wire = process_result.get("wire", {})
    force = process_result.get("force", {})
    validation = process_result.get("validation", {})

    wire_dia = wire.get("wire_dia", 20)
    material = product.get("material", "ML08AL")
    force_tons = force.get("force_tons", 300)
    max_force_tons = machine["max_force_tons"]
    force_ratio = force_tons / max_force_tons

    material_type = _get_material_type(material)

    # 各项推荐
    speed = _recommend_speed(wire_dia, material_type)
    pressure = _recommend_pressure(force_tons, max_force_tons)
    oil_base = _recommend_oil(wire_dia, material_type)

    # 各工位油量分配（6工位）
    station_oil = []
    for i in range(6):
        if i == 0:
            # 切料工位：少油
            station_oil.append({"station": "切料", "oil_dpm": round(oil_base * 0.3)})
        elif i == 1:
            # #1D 初成形：多油
            station_oil.append({"station": "#1D 初成形", "oil_dpm": round(oil_base * 0.5)})
        elif i <= 3:
            # 中间工位：正常
            station_oil.append({"station": f"#{i}D", "oil_dpm": round(oil_base * 0.4)})
        else:
            # 最后两个工位：少油（保证精度）
            station_oil.append({"station": f"#{i}D", "oil_dpm": round(oil_base * 0.3)})

    # 模具预热（冬天）
    preheat = 50 if material_type in ("low_carbon", "copper_alum") else 80

    # 安全建议
    warnings = []
    if force_ratio > 0.9:
        warnings.append("⚠️ 冷镦力已达额定力的90%以上！建议减小变形量或降速运行")
    elif force_ratio > 0.8:
        warnings.append("⚠️ 冷镦力超过额定力的80%，密切注意模具状态")
    if wire_dia > machine["max_cut_dia"]:
        warnings.append(f"❌ 线径{wire_dia}mm超过机器最大剪断直径{machine['max_cut_dia']}mm")
    if material_type == "stainless":
        warnings.append("💡 不锈钢生产：模具预热到80°C以上，速度降到碳钢的60%")

    return {
        "machine": machine_name,
        "product": f"M{round((product.get('S', 0) - 1) / 1.5)}" if product.get('S') else "未知",
        "material": material,
        "material_type": material_type,
        "recommendations": {
            "speed_pcs_per_min": speed,
            "clutch_pressure_mpa": pressure,
            "oil_base_drops_per_min": oil_base,
            "station_oil": station_oil,
            "mold_preheat_celsius": preheat,
        },
        "force_info": {
            "force_tons": force_tons,
            "max_force_tons": max_force_tons,
            "force_ratio": f"{force_ratio*100:.1f}%",
        },
        "warnings": warnings,
    }


# ============================================================
# 输出格式化
# ============================================================
def print_tuning(tuning):
    """打印推荐参数"""
    r = tuning["recommendations"]
    f = tuning["force_info"]

    print("=" * 50)
    print(f"  机器参数推荐 — {tuning['machine']}")
    print(f"  产品: {tuning['product']}  |  材料: {tuning['material']}")
    print("=" * 50)

    print(f"\n【速度】")
    print(f"  推荐生产速度: {r['speed_pcs_per_min']} 件/分钟")

    print(f"\n【离合器】")
    print(f"  推荐气压: {r['clutch_pressure_mpa']} kg/cm² (原厂设定79~82)")
    print(f"  (冷镦力 {f['force_tons']}t / 额定力 {f['max_force_tons']}t = {f['force_ratio']})")

    print(f"\n【润滑】")
    print(f"  基准油量: {r['oil_base_drops_per_min']} 滴/分钟")
    for s in r["station_oil"]:
        print(f"  {s['station']}: {s['oil_dpm']} 滴/分钟")

    print(f"\n【模具预热】（冬天）")
    print(f"  推荐温度: {r['mold_preheat_celsius']}°C 以上")

    if tuning["warnings"]:
        print(f"\n【提醒】")
        for w in tuning["warnings"]:
            print(f"  {w}")

    print("=" * 50)


if __name__ == "__main__":
    # 示例
    from process_calculator import calculate
    result = calculate(
        product_S=30.0,
        product_H=18.0,
        product_hole=17.0,
        material="SWCH45K",
        machine_name="CNP-276S",
    )
    tuning = tune(result, "CNP-276S")
    print_tuning(tuning)
