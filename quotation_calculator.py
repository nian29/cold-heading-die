"""
冷镦件报价计算器 v1.0
=====================
输入产品规格+数量+材料 → 计算成本 → 生成报价单

用法:
  python quotation_calculator.py
  → 交互式输入 → 输出 HTML 报价单
"""
import os
from datetime import datetime

# ============================================================
# 材料单价参考 (元/kg, 2025年参考价)
# ============================================================
MATERIAL_PRICE = {
    "ML08AL": 5.0,
    "ML10AL": 5.2,
    "SWCH10A": 5.0,
    "SWCH12A": 5.3,
    "SWCH15A": 5.5,
    "SWCH45K": 5.8,
    "SCM435": 7.0,
    "SCM435_退火": 7.5,
    "ML40Cr": 6.5,
    "10B21": 6.0,
    "304": 18.0,
    "304HC": 17.0,
    "316": 25.0,
    "302HQ": 16.0,
    "H62黄铜": 55.0,
    "6061铝": 22.0,
}

# 表面处理费 (元/kg)
SURFACE_PRICE = {
    "无": 0,
    "白锌": 0.8,
    "彩锌": 1.2,
    "达克罗": 2.5,
    "镀镍": 1.5,
    "发黑": 0.5,
    "热浸镀锌": 1.8,
}

# 模具摊销参考 (元/千件)
MOLD_COST_PER_K = {
    "低碳钢": 15,
    "中碳钢": 20,
    "合金钢": 30,
    "不锈钢": 40,
    "铜铝": 10,
}


def _get_material_type(material):
    low = {"ML08AL", "ML10AL", "ML15AL", "SWCH10A", "SWCH12A", "SWCH15A"}
    if material in low:
        return "低碳钢"
    if material in {"SWCH45K", "ML35"}:
        return "中碳钢"
    if material in {"ML40Cr", "SCM435", "SCM435_退火", "SCM440", "10B21", "10B33"}:
        return "合金钢"
    if material in {"304", "304HC", "316", "302HQ"}:
        return "不锈钢"
    if material in {"H62黄铜", "6061铝"}:
        return "铜铝"
    return "中碳钢"


def calculate_quotation(product_S, product_H, product_hole, material,
                         quantity, surface="无", profit_margin=0.20):
    """
    计算报价。

    参数:
      product_S: 六方对边 mm
      product_H: 高度 mm
      product_hole: 孔径 mm
      material: 材料牌号
      quantity: 数量（件）
      surface: 表面处理类型
      profit_margin: 利润率 (默认20%)

    返回: 报价字典
    """
    # 1. 单件重量估算
    import math
    V_hex = 0.866 * product_S**2 * product_H
    V_hole = math.pi * (product_hole / 2)**2 * product_H
    V_product = V_hex - V_hole

    density = 7.85  # g/cm³ (钢)
    if material in ("H62黄铜",):
        density = 8.5
    elif material in ("6061铝",):
        density = 2.7

    weight_g = V_product * density / 1000  # 克
    weight_kg = weight_g / 1000  # 公斤

    # 2. 材料费
    mat_price_per_kg = MATERIAL_PRICE.get(material, 6.0)
    loss_rate = 0.03  # 3% 损耗
    material_cost = mat_price_per_kg * weight_kg * (1 + loss_rate)

    # 3. 模具摊销
    mat_type = _get_material_type(material)
    mold_cost = MOLD_COST_PER_K.get(mat_type, 20) * quantity / 1000

    # 4. 表面处理费
    surface_cost = SURFACE_PRICE.get(surface, 0) * weight_kg

    # 5. 人工+电费（简化：按材料费的百分比）
    labor_energy = material_cost * 0.5

    # 6. 管理费（总成本的15%）
    direct_cost = material_cost + mold_cost + surface_cost + labor_energy
    overhead = direct_cost * 0.15

    # 7. 总成本和报价
    total_cost = direct_cost + overhead
    unit_cost = total_cost / quantity if quantity > 0 else 0
    unit_price = unit_cost * (1 + profit_margin)
    total_price = unit_price * quantity
    profit = total_price - total_cost

    return {
        "product": f"M{round((product_S - 1) / 1.5)}" if product_S >= 10 else f"S{product_S}",
        "spec": f"S={product_S} H={product_H} φ={product_hole}",
        "material": material,
        "quantity": quantity,
        "surface": surface,
        "weight_g": round(weight_g, 1),
        "weight_kg_per_k": round(weight_kg * 1000, 2),  # 千件重量kg

        "costs": {
            "material": round(material_cost, 2),
            "mold": round(mold_cost, 2),
            "surface": round(surface_cost, 2),
            "labor_energy": round(labor_energy, 2),
            "overhead": round(overhead, 2),
            "total_cost": round(total_cost, 2),
        },

        "quote": {
            "unit_cost": round(unit_cost, 4),
            "unit_price": round(unit_price, 4),
            "total_price": round(total_price, 2),
            "profit": round(profit, 2),
            "profit_margin": f"{profit_margin*100:.0f}%",
        },
    }


def generate_html(quotation, output_path=None):
    """生成报价单 HTML"""
    if output_path is None:
        output_path = r"D:\cold_heading_die\output\报价单.html"

    q = quotation
    c = q["costs"]
    p = q["quote"]
    now = datetime.now().strftime('%Y-%m-%d %H:%M')

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>报价单 - {q['product']} {q['material']}</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    font-family: "Microsoft YaHei", sans-serif;
    max-width: 700px;
    margin: 20px auto;
    padding: 20px;
    background: #f5f0e8;
  }}
  .header {{
    background: linear-gradient(135deg, #c0392b, #e74c3c);
    color: white;
    padding: 25px;
    border-radius: 8px 8px 0 0;
  }}
  .header h1 {{ font-size: 1.5em; }}
  .header .date {{ opacity: 0.8; font-size: 0.9em; margin-top: 5px; }}
  .card {{
    background: white;
    padding: 20px;
    border-bottom: 1px solid #eee;
  }}
  .card:last-child {{ border-radius: 0 0 8px 8px; border-bottom: none; }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin-top: 10px;
  }}
  th, td {{
    border: 1px solid #ddd;
    padding: 10px 12px;
    text-align: left;
    font-size: 0.95em;
  }}
  th {{ background: #c0392b; color: white; }}
  tr:nth-child(even) {{ background: #faf6f0; }}
  .total {{ font-size: 1.3em; font-weight: bold; color: #c0392b; text-align: right; padding: 15px; }}
  .note {{
    background: #fff3cd;
    padding: 15px;
    border-radius: 4px;
    margin-top: 15px;
    font-size: 0.9em;
  }}
  @media print {{
    body {{ background: white; }}
    .no-print {{ display: none; }}
  }}
</style>
</head>
<body>

<div class="header">
  <h1>📋 冷镦件报价单</h1>
  <div class="date">报价日期: {now}</div>
</div>

<div class="card">
  <h2>产品信息</h2>
  <table>
    <tr><th>产品规格</th><td>{q['spec']}</td></tr>
    <tr><th>产品类型</th><td>{q['product']} 六角螺母</td></tr>
    <tr><th>材料</th><td>{q['material']}</td></tr>
    <tr><th>数量</th><td>{q['quantity']:,} 件（{q['weight_kg_per_k']:.1f} kg/千件）</td></tr>
    <tr><th>单件重量</th><td>{q['weight_g']} 克</td></tr>
    <tr><th>表面处理</th><td>{q['surface']}</td></tr>
  </table>
</div>

<div class="card">
  <h2>成本明细</h2>
  <table>
    <tr><th>项目</th><th>金额（元）</th><th>占比</th></tr>
    <tr><td>材料费</td><td>¥{c['material']:,.2f}</td><td>{c['material']/c['total_cost']*100:.0f}%</td></tr>
    <tr><td>模具摊销</td><td>¥{c['mold']:,.2f}</td><td>{c['mold']/c['total_cost']*100:.0f}%</td></tr>
    <tr><td>表面处理</td><td>¥{c['surface']:,.2f}</td><td>{c['surface']/c['total_cost']*100:.0f}%</td></tr>
    <tr><td>人工+电费</td><td>¥{c['labor_energy']:,.2f}</td><td>{c['labor_energy']/c['total_cost']*100:.0f}%</td></tr>
    <tr><td>管理费</td><td>¥{c['overhead']:,.2f}</td><td>{c['overhead']/c['total_cost']*100:.0f}%</td></tr>
    <tr style="font-weight:bold; background:#fff3cd"><td>总成本</td><td>¥{c['total_cost']:,.2f}</td><td>100%</td></tr>
  </table>
</div>

<div class="card">
  <h2>报价</h2>
  <table>
    <tr><th>项目</th><th>金额</th></tr>
    <tr><td>单件成本</td><td>¥{p['unit_cost']:.4f}</td></tr>
    <tr><td>单件报价（利润率 {p['profit_margin']}）</td><td>¥{p['unit_price']:.4f}</td></tr>
  </table>
  <div class="total">
    总报价: ¥{p['total_price']:,.2f}
    <div style="font-size:0.7em; font-weight:normal; color:#888;">
      含利润 ¥{p['profit']:,.2f}  |  千件价 ¥{p['unit_price']*1000:,.2f}
    </div>
  </div>
</div>

<div class="note">
  <strong>📌 说明：</strong><br>
  • 以上报价基于当前材料价格估算，实际价格以采购时为准<br>
  • 模具费按新开模具摊销，如有现成模具可扣减<br>
  • 不含运费、包装费<br>
  • 含税需加 13% 增值税<br>
  • 大批量可议价（1万件以上享受阶梯价）<br>
  • <strong>最终报价以实际试模成本为准</strong>
</div>

<div class="no-print" style="text-align:center; margin-top:15px;">
  <button onclick="window.print()" style="
    background:#c0392b; color:white; border:none; padding:10px 30px;
    border-radius:4px; font-size:1em; cursor:pointer;">🖨️ 打印报价单</button>
</div>

</body>
</html>"""

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html)

    return output_path


if __name__ == "__main__":
    # 示例: M20螺母, SWCH45K, 10000件, 彩锌
    q = calculate_quotation(
        product_S=30.0,
        product_H=18.0,
        product_hole=17.0,
        material="SWCH45K",
        quantity=10000,
        surface="彩锌",
        profit_margin=0.20,
    )

    output = generate_html(q)
    print(f"报价单已生成: {output}")

    # 打印摘要
    c = q["costs"]
    p = q["quote"]
    print(f"\n{q['product']}螺母 | {q['material']} | {q['quantity']:,}件")
    print(f"总成本: ¥{c['total_cost']:,.2f}")
    print(f"总报价: ¥{p['total_price']:,.2f}")
    print(f"单件价: ¥{p['unit_price']:.4f}")
    print(f"利润: ¥{p['profit']:,.2f} ({p['profit_margin']})")
