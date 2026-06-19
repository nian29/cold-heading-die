"""
圆柱形零件（套筒/手柄/衬套）冷镦工艺计算器 v1.0
=============================================
支持: 工具手柄、套筒、衬套、轴套等圆柱形冷镦件

用法:
  from cylindrical_calculator import calculate_cylindrical
  result = calculate_cylindrical(od=34.3, id_small=16, id_large=24.08,
                                  total_len=130, cbore_depth=30, material="20CrMo")

特点:
  - 支持阶梯孔（一端大孔+贯穿小孔）
  - 自动计算线径、切料长度
  - 6工位变形分配
  - 冷镦力+深径比校核
"""

import math, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from process_calculator import MACHINES, MATERIAL_SIGMA, MAX_DEFORMATION, calc_force


def calculate_cylindrical(od, total_len, id_small=0, id_large=0, cbore_depth=0,
                          material="20CrMo", machine_name="CBP-206I"):
    """
    圆柱形零件冷镦工艺计算。

    参数:
      od: 成品外径 (mm)
      total_len: 成品总长 (mm)
      id_small: 小孔直径 (mm, 贯穿孔, 无则为0)
      id_large: 大孔/沉孔直径 (mm, 无则为0)
      cbore_depth: 沉孔深度 (mm)
      material: 材料牌号
      machine_name: 机器型号

    返回: 完整计算结果
    """
    machine = MACHINES.get(machine_name, MACHINES["CNP-276S"])

    # 1. 成品体积
    V_outer = math.pi * (od/2)**2 * total_len
    V_small = math.pi * (id_small/2)**2 * total_len if id_small > 0 else 0
    V_large = 0
    if id_large > 0 and cbore_depth > 0:
        V_large = math.pi * (id_large/2)**2 * cbore_depth
        # 沉孔段重叠了小孔段，减去重叠部分
        V_large -= math.pi * (id_small/2)**2 * cbore_depth if id_small > 0 else 0
    V_product = V_outer - V_small - V_large

    # 2. 线材——外径不变形太多，线径接近成品外径
    loss_rate = 0.03
    V_target = V_product * (1 + loss_rate)
    wire_d = od * 0.88  # 线径约为成品外径的88%
    # 圆整到标准线径
    std_dias = [5.0,5.5,6.0,6.5,7.0,7.5,8.0,8.5,9.0,9.5,10.0,10.5,11.0,11.5,12.0,
                12.5,13.0,13.5,14.0,14.5,15.0,15.5,16.0,16.5,17.0,17.5,18.0,18.5,19.0,
                19.5,20.0,21.0,22.0,23.0,24.0,25.0,26.0,27.0,28.0,29.0,30.0,30.2,30.5,
                32.0,34.0,36.0,38.0,40.0]
    candidates = [d for d in std_dias if abs(d - wire_d) < 1.5]
    wire_d = min(candidates, key=lambda d: abs(d - wire_d)) if candidates else round(wire_d, 1)

    A_wire = math.pi * wire_d**2 / 4
    cutoff_L = V_target / A_wire

    # 3. 镦锻比
    upset_ratio = cutoff_L / wire_d if wire_d > 0 else 0
    if upset_ratio <= 2.5:
        upset_times, upset_note = 1, "1次镦够"
    elif upset_ratio <= 4.5:
        upset_times, upset_note = 2, "分2次镦粗"
    else:
        upset_times, upset_note = 3, "分3次或先缩径"

    # 4. 面积变化率（外径增大比例）
    area_ratio = (od / wire_d)**2
    if area_ratio > 1.5:
        reduction_note = f"外径增大{((area_ratio-1)*100):.0f}%，需要多工位分配"
    else:
        reduction_note = "外径变化小，主要变形在冲孔"

    # 5. 冷镦力
    force = calc_force(material, od, stage="final")

    # 6. 6工位分配
    delta_od = od - wire_d
    stations = []
    names = ["#1D切料", "#2D初镦", "#3D预成形", "#4D成形", "#5D冲孔", "#6D成品"]
    for i in range(6):
        progress = (i + 1) / 6
        s_od = round(wire_d + delta_od * min(progress * 1.5, 1.0), 2)
        s_len = round(cutoff_L * (1 - progress * 0.15), 2)

        # 内孔分配
        s_id = None
        if i >= 2 and id_small > 0:
            s_id = round(id_small * 0.7 + id_small * 0.3 * (i-1)/4, 2)  # 引导孔
        if i == 4 and id_large > 0:
            s_id = round(id_large, 2)  # 冲沉孔
        if i == 5:
            s_id = round(id_small, 2) if id_small > 0 else None  # 成品通孔

        stations.append({
            "name": names[i],
            "od": s_od if i > 0 else wire_d,
            "id": s_id,
            "len": round(s_len if i <= 0 else (total_len * (0.5 + progress * 0.5)), 2),
        })

    # 7. 校核
    errors, warnings = [], []
    if wire_d > machine["max_cut_dia"]:
        errors.append(f"线径{wire_d}mm > 最大剪断{machine['max_cut_dia']}mm")
    if cutoff_L > machine["max_cut_len"]:
        errors.append(f"切料{cutoff_L:.0f}mm > 最大{machine['max_cut_len']}mm")
    if force["force_tons"] > machine["max_force_tons"]:
        errors.append(f"冷镦力{force['force_tons']}t > 额定{machine['max_force_tons']}t")
    elif force["force_tons"] > machine["max_force_tons"] * 0.85:
        warnings.append(f"冷镦力接近额定（{force['force_tons']/machine['max_force_tons']*100:.0f}%）")

    # 深径比（通孔）
    if id_small > 0:
        depth_ratio = total_len / id_small
        if depth_ratio > 8:
            errors.append(f"深径比{depth_ratio:.1f}>8，冲头极易弯折！建议分两次冲孔或减小孔深")
        elif depth_ratio > 5:
            warnings.append(f"深径比{depth_ratio:.1f}>5，注意冲头刚性和润滑")

    # 壁厚
    min_wall = (od - max(id_small, id_large)) / 2
    if min_wall < 3:
        warnings.append(f"最小壁厚{min_wall:.1f}mm偏薄")
    elif min_wall < 5 and od > 30:
        warnings.append(f"壁厚{min_wall:.1f}mm，关注开裂风险")

    result = {
        "product_type": "cylindrical",
        "spec": f"φ{od}×{total_len}L",
        "material": material,
        "machine": machine_name,
        "product": {"od": od, "total_len": total_len,
                    "id_small": id_small, "id_large": id_large,
                    "cbore_depth": cbore_depth},
        "wire": {"wire_dia": round(wire_d, 2), "cutoff_len": round(cutoff_L, 2),
                 "L_d_ratio": round(cutoff_L / wire_d, 2)},
        "volume": {"product": round(V_product, 0), "wire": round(V_target, 0)},
        "upset": {"ratio": round(upset_ratio, 2), "times": upset_times, "note": upset_note},
        "area_change": area_ratio,
        "reduction_note": reduction_note,
        "force": force,
        "stations": stations,
        "validation": {"ok": len(errors) == 0, "errors": errors, "warnings": warnings},
    }
    return result


def print_report(result):
    r = result
    v = r["validation"]
    w = r["wire"]
    f = r["force"]

    print("=" * 60)
    print(f"  圆柱形零件冷镦工艺报告")
    print(f"  规格: {r['spec']} | 材料: {r['material']} | 机器: {r['machine']}")
    print("=" * 60)

    p = r["product"]
    print(f"\n【产品】外径φ{p['od']} 总长{p['total_len']}mm")
    if p["id_small"] > 0:
        desc = f"通孔φ{p['id_small']}"
        if p["id_large"] > 0:
            desc += f" + 沉孔φ{p['id_large']}×深{p['cbore_depth']}mm"
        print(f"  内孔: {desc}")

    print(f"\n【线材】φ{w['wire_dia']}mm × {w['cutoff_len']:.1f}mm | L/d={w['L_d_ratio']}")
    print(f"\n【镦锻】S={r['upset']['ratio']} → {r['upset']['note']}")
    print(f"【变形】{r['reduction_note']}")
    print(f"\n【冷镦力】{f['force_tons']}t ({f['force_kN']}kN) | β={f['beta']}")

    print(f"\n【工位分配】")
    for s in r["stations"]:
        id_str = f"孔φ{s['id']}" if s["id"] else "实心"
        print(f"  {s['name']:<10} φ{s['od']} × {s['len']}mm  {id_str}")

    print(f"\n【校核】{'✅通过' if v['ok'] else '❌有问题'}")
    for e in v["errors"]:
        print(f"  ❌ {e}")
    for w_ in v["warnings"]:
        print(f"  ⚠️ {w_}")
    print("=" * 60)


if __name__ == "__main__":
    # 工具手柄示例
    result = calculate_cylindrical(
        od=34.3, total_len=130,
        id_small=16, id_large=24.08, cbore_depth=30,
        material="20CrMo", machine_name="CBP-206I"
    )
    print_report(result)
