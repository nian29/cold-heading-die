"""
process_calculator 核心测试
===========================
验证工艺计算结果在合理范围内。

用法: python test_process_calculator.py
"""

import sys
import os
import math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from process_calculator import (
    calculate, calculate_bolt, calc_wire, calc_upset_ratio, calc_force,
    MACHINES, MATERIAL_SIGMA, MAX_DEFORMATION
)

passed = 0
failed = 0

def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  ✅ {name}")
    else:
        failed += 1
        print(f"  ❌ {name} — {detail}")


print("=" * 50)
print("  冷镦工艺计算器 · 单元测试")
print("=" * 50)

# ============================================================
# 1. 线材计算
# ============================================================
print("\n[1] 线材计算")

# M20螺母: S=30, 体积约10000mm³
V_m20 = 0.866 * 30**2 * 18 - math.pi * (17/2)**2 * 18
w = calc_wire(V_m20, 30, "ML08AL")
check("M20线径在合理范围(26~29mm)", 26 < w['wire_dia'] < 29,
      f"线径={w['wire_dia']}")
check("M20切料长度>10mm", w['cutoff_len'] > 10)
check("M20长径比<2.5", w['L_d_ratio'] < 2.5,
      f"L/d={w['L_d_ratio']}")

# M8螺母: S=10, 体积小
V_m8 = 0.866 * 10**2 * 5.2 - math.pi * (5/2)**2 * 5.2
w = calc_wire(V_m8, 10, "ML08AL")
check("M8线径>5mm", w['wire_dia'] > 5)
check("M8线径<10mm", w['wire_dia'] < 10)

# ============================================================
# 2. 镦锻比
# ============================================================
print("\n[2] 镦锻比")

u = calc_upset_ratio(20, 30)  # L/d=1.5
check("L/d=1.5 → 1次镦", u['upset_times'] == 1, f"次数={u['upset_times']}")

u = calc_upset_ratio(20, 70)  # L/d=3.5
check("L/d=3.5 → 2次镦", u['upset_times'] == 2, f"次数={u['upset_times']}")

u = calc_upset_ratio(15, 80)  # L/d=5.3
check("L/d=5.3 → 3次镦", u['upset_times'] == 3, f"次数={u['upset_times']}")

# ============================================================
# 3. 冷镦力
# ============================================================
print("\n[3] 冷镦力")

# M20 ML08AL: force should be ~80-100 tons
f = calc_force("ML08AL", 30, "final")
check("M20 ML08AL 力在70~110吨", 70 < f['force_tons'] < 110,
      f"力={f['force_tons']}t")
check("M20 ML08AL β=5.5", f['beta'] == 5.5)

# M27 SCM435 退火: should be higher
f = calc_force("SCM435_退火", 41, "final")
check("M27 SCM435 力>200吨", f['force_tons'] > 200,
      f"力={f['force_tons']}t")
check("M27 力<500吨", f['force_tons'] < 500,
      f"力={f['force_tons']}t")

# 不同工位β不同
f_up = calc_force("SWCH45K", 30, "upset")
f_pu = calc_force("SWCH45K", 30, "punch")
check("冲孔β>镦球β", f_pu['beta'] > f_up['beta'],
      f"镦球β={f_up['beta']} 冲孔β={f_pu['beta']}")

# ============================================================
# 4. 完整计算 — M20螺母
# ============================================================
print("\n[4] M20螺母完整计算")

r = calculate(30, 18, 17, material="ML08AL")
check("M20通过验证", r['validation']['ok'],
      str(r['validation']['errors']))
check("M20有6个工位", len(r['stations']) == 6)
check("M20线径≥27mm", r['wire']['wire_dia'] >= 27)
check("M20力<100吨", r['force']['force_tons'] < 100,
      f"力={r['force']['force_tons']}t")
check("M20终镦S有胀方补偿", r['stations'][-1]['af'] < r['product']['S'],
      f"终镦S={r['stations'][-1]['af']} 成品S={r['product']['S']}")

# ============================================================
# 5. 危险工况检测
# ============================================================
print("\n[5] 危险工况检测")

# 深孔
r = calculate(24, 45, 8, material="ML08AL")
check("深孔应触发错误", not r['validation']['ok'])

# S=24 hole=21 → 壁厚3.4mm<3.5 触发警告
r = calculate(24, 15, 21, material="SWCH45K")
has_strain_warn = any("变形率" in w for w in r['validation']['warnings'])
has_wall_warn = any("壁厚" in w for w in r['validation']['warnings'] + r['validation']['errors'])
check("大孔壁厚或变形率有提醒", has_strain_warn or has_wall_warn,
      f"警告={r['validation']['warnings']} 错误={r['validation']['errors']}")

# 超力
r = calculate(50, 30, 30, material="SCM435")
check("超大规格应触发错误", not r['validation']['ok'])

# ============================================================
# 6. 螺栓计算
# ============================================================
print("\n[6] 螺栓计算")

r = calculate_bolt("hex", 24, 10, 16, 50, thread_len=30, material="SWCH45K")
check("六角螺栓通过", r['validation']['ok'],
      str(r['validation']['errors']))
check("螺栓线径≈16mm", 15 <= r['wire']['wire_dia'] <= 17,
      f"线径={r['wire']['wire_dia']}")

r = calculate_bolt("hex", 50, 20, 30, 100, thread_len=50, material="SCM435")
check("超大螺栓触发错误", not r['validation']['ok'])

# ============================================================
# 7. 多机型
# ============================================================
print("\n[7] 多机型")

check("支持6种机型", len(MACHINES) >= 6, f"共{len(MACHINES)}种")
for name in ["CNP-276S", "CNP-206S", "CNP-306S"]:
    check(f"{name}存在", name in MACHINES)

# CNP-206S 力限制低
r = calculate(36, 21.5, 20, material="SWCH45K", machine_name="CNP-206S")
has_force_err = any("额定力" in e for e in r['validation']['errors'])
check("M24在206S上应超力", has_force_err or not r['validation']['ok'])

# ============================================================
# 8. 材料参数完整性
# ============================================================
print("\n[8] 材料参数")

check("材料库≥15种", len(MATERIAL_SIGMA) >= 15,
      f"共{len(MATERIAL_SIGMA)}种")
check("变形率库完整", len(MAX_DEFORMATION) >= len(MATERIAL_SIGMA) - 2)
check("304不锈钢在库", "304" in MATERIAL_SIGMA)
check("H62黄铜在库", "H62黄铜" in MATERIAL_SIGMA)

# ============================================================
# 结果
# ============================================================
print()
print("=" * 50)
total = passed + failed
print(f"  测试结果: {passed}/{total} 通过")
if failed == 0:
    print("  🎉 全部通过！")
else:
    print(f"  ⚠️ {failed} 个没通过，要修")
print("=" * 50)

sys.exit(0 if failed == 0 else 1)
