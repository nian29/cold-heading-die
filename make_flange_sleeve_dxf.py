#!/usr/bin/env python3
"""
法兰套筒 冷镦工序图 DXF 生成器 v1.0
====================================
基于 templates/ 模板库，生成圆柱形法兰套筒的6工位冷镦工序图。

产品: 法兰套筒 (主体D26 + 法兰D36x6 + 通孔D14 + 总长48)
材质: SWCH10A  路线: A  机器: CNP-276S

输出: DXF格式（用AutoCAD或免费看图软件打开）
"""

import sys, os, math
sys.path.insert(0, r"D:\cold_heading_die")

import ezdxf
from ezdxf.enums import TextEntityAlignment
from templates import (
    setup_layers, setup_text_style, setup_dim_style,
    draw_frame, draw_title_block, ProductInfo,
)

# ============================================================
# 工艺参数（步骤1计算结果）
# ============================================================
PROCESS = {
    "body_od": 26.0, "flange_od": 36.0, "flange_H": 6.0,
    "total_H": 48.0, "hole_dia": 14.0, "material": "SWCH10A",
    "wire_dia": 23.0, "cutoff_len": 52.1, "L_d_ratio": 2.27,
    "upset_area_ratio": 2.45, "force_tons": 125.5,
    "machine": "CNP-276S", "max_force": 730,
    "route": "A",
}

BODY_H = PROCESS["total_H"] - PROCESS["flange_H"]  # 42mm

# ============================================================
# 6工位数据（工艺计算推导）
# ============================================================
STATIONS = [
    {"name": "#1D", "desc": "初成形",
     "od": 23.9, "steps": None, "hole_d": None, "hole_depth": None,
     "length": 47.5, "is_blind": False, "info": "镦粗坯料\n实心圆柱"},
    {"name": "#2D", "desc": "法兰预成形",
     "od": 25.0, "steps": [(25.0, BODY_H), (30.0, 47.0)], "hole_d": None, "hole_depth": None,
     "length": 47.0, "is_blind": False, "info": "底部开始胀大\n法兰预成形"},
    {"name": "#3D", "desc": "法兰成形+反挤",
     "od": 26.0, "steps": [(26.0, BODY_H), (33.0, 47.5)], "hole_d": 12.0, "hole_depth": 18.0,
     "length": 47.5, "is_blind": True, "info": "法兰D33成形\n盲孔D12深18"},
    {"name": "#4D", "desc": "精整+孔加深",
     "od": 26.0, "steps": [(26.0, BODY_H), (35.0, 48.0)], "hole_d": 13.0, "hole_depth": 32.0,
     "length": 48.0, "is_blind": True, "info": "法兰D35精整\n盲孔D13深32"},
    {"name": "#5D", "desc": "冲孔穿透",
     "od": 26.0, "steps": [(26.0, BODY_H), (36.0, 48.0)], "hole_d": 13.8, "hole_depth": 48.0,
     "length": 48.0, "is_blind": False, "info": "通孔D13.8\n法兰D36接近"},
    {"name": "#6D", "desc": "成品精整",
     "od": 26.0, "steps": [(26.0, BODY_H), (36.0, 48.0)], "hole_d": 14.0, "hole_depth": 48.0,
     "length": 48.0, "is_blind": False, "info": "成品\n通孔D14"},
]


def draw_cylindrical_station(msp, layers, cx, cy, st, cell_w, cell_h):
    """在格子里画一个圆柱件工位（主视图+俯视图）"""
    # 缩放：工位格约80x100mm，零件实际约36x48mm，用1.5:1比例
    scale = 1.5
    od = st["od"]
    steps = st["steps"]
    length = st["length"]

    # 零件图纸尺寸
    if steps:
        max_d = max(s[0] for s in steps)
    else:
        max_d = od
    draw_w = max_d * scale  # 图纸宽度
    draw_h = length * scale  # 图纸高度

    # --- 主视图（上半部分：纵向剖面） ---
    # 零件中心
    part_cx = cx
    part_cy = cy + cell_h * 0.15
    part_left = part_cx - draw_w / 2
    part_right = part_cx + draw_w / 2
    part_top = part_cy - draw_h / 2
    part_bot = part_cy + draw_h / 2

    # 中心线（垂直点划线）
    msp.add_line((part_cx, part_top - 5), (part_cx, part_bot + 5),
                 dxfattribs={"layer": layers.点画线})

    if steps:
        # 画外台阶轮廓（粗实线）
        y = part_top
        prev_hw = steps[0][0] * scale / 2
        # 顶线
        msp.add_line((part_cx - prev_hw, y), (part_cx + prev_hw, y),
                     dxfattribs={"layer": layers.粗实线})
        for i, (step_d, step_len) in enumerate(steps):
            step_y = part_top + step_len * scale
            step_hw = step_d * scale / 2
            # 左右竖线
            msp.add_line((part_cx - prev_hw, y), (part_cx - step_hw, step_y),
                         dxfattribs={"layer": layers.粗实线})
            msp.add_line((part_cx + prev_hw, y), (part_cx + step_hw, step_y),
                         dxfattribs={"layer": layers.粗实线})
            # 台阶横线（直径变化处）
            if step_hw != prev_hw:
                msp.add_line((part_cx - prev_hw, step_y), (part_cx - step_hw, step_y),
                             dxfattribs={"layer": layers.粗实线})
                msp.add_line((part_cx + prev_hw, step_y), (part_cx + step_hw, step_y),
                             dxfattribs={"layer": layers.粗实线})
            y = step_y
            prev_hw = step_hw
        # 底线
        msp.add_line((part_cx - prev_hw, part_bot), (part_cx + prev_hw, part_bot),
                     dxfattribs={"layer": layers.粗实线})
    else:
        # 简单圆柱
        hw = od * scale / 2
        msp.add_lwpolyline(
            [(part_cx - hw, part_top), (part_cx + hw, part_top),
             (part_cx + hw, part_bot), (part_cx - hw, part_bot)],
            close=True, dxfattribs={"layer": layers.粗实线})

    # 内孔（如果有）
    hole_d = st.get("hole_d")
    if hole_d:
        hole_hw = hole_d * scale / 2
        hole_bot = part_top + st["hole_depth"] * scale
        msp.add_line((part_cx - hole_hw, part_top), (part_cx - hole_hw, hole_bot),
                     dxfattribs={"layer": layers.细实线})
        msp.add_line((part_cx + hole_hw, part_top), (part_cx + hole_hw, hole_bot),
                     dxfattribs={"layer": layers.细实线})
        if st.get("is_blind"):
            msp.add_line((part_cx - hole_hw, hole_bot), (part_cx + hole_hw, hole_bot),
                         dxfattribs={"layer": layers.细实线})

    # 剖面线（简化：画几条45度斜线表示）
    if steps:
        max_draw_w = max(s[0] * scale for s in steps)
    else:
        max_draw_w = od * scale
    hw_max = max_draw_w / 2
    hatch_spacing = 4
    for hx in range(int(part_left), int(part_right), hatch_spacing):
        if part_cx - hw_max <= hx <= part_cx + hw_max:
            # 跳过孔区域
            in_hole = False
            if hole_d:
                hole_hw_px = hole_d * scale / 2
                hole_bot_px = part_top + st["hole_depth"] * scale
                if part_cx - hole_hw_px <= hx <= part_cx + hole_hw_px:
                    in_hole = True
            if not in_hole:
                msp.add_line((hx, part_top), (hx + hatch_spacing, part_bot),
                             dxfattribs={"layer": layers.细实线})

    # --- 俯视图（下半部分：圆形俯视） ---
    top_cy = part_bot + 18
    r_outer = max_d * scale / 2
    if r_outer > cell_w / 2 - 5:
        r_outer = cell_w / 2 - 5  # 不超出格子

    # 十字中心线
    msp.add_line((part_cx - r_outer - 4, top_cy), (part_cx + r_outer + 4, top_cy),
                 dxfattribs={"layer": layers.点画线})
    msp.add_line((part_cx, top_cy - r_outer - 4), (part_cx, top_cy + r_outer + 4),
                 dxfattribs={"layer": layers.点画线})

    # 外圆（粗实线）
    msp.add_circle((part_cx, top_cy), r_outer, dxfattribs={"layer": layers.粗实线})

    # 内孔圆（如果有）
    if hole_d:
        r_hole = hole_d * scale / 2
        msp.add_circle((part_cx, top_cy), r_hole, dxfattribs={"layer": layers.细实线})

    # --- 尺寸标注 ---
    dim_fs = 2.2
    # 外径标注（主视图右侧）
    dim_x = part_right + 8
    if steps:
        max_dia = max(s[0] for s in steps)
        label = f"D{max_dia:.0f}"
    else:
        max_dia = od
        label = f"D{od:.1f}"
    msp.add_text(label, dxfattribs={
        "layer": layers.文字, "height": dim_fs,
        "insert": (dim_x + 2, part_cy + dim_fs/2),
    })

    # 总长标注
    msp.add_text(f"L{length:.1f}", dxfattribs={
        "layer": layers.文字, "height": dim_fs,
        "insert": (dim_x + 2, part_cy - dim_fs),
    })

    # 孔径标注（如果有）
    if hole_d:
        if st.get("is_blind"):
            hole_label = f"D{hole_d:.1f}(盲)"
        else:
            hole_label = f"D{hole_d:.1f}(通)"
        msp.add_text(hole_label, dxfattribs={
            "layer": layers.文字, "height": dim_fs,
            "insert": (dim_x + 2, part_cy + dim_fs * 3),
        })

    # 台阶标注
    if steps and len(steps) > 1:
        for i, (step_d, step_len) in enumerate(steps):
            txt = msp.add_text(f"D{step_d:.0f}x{step_len:.0f}", dxfattribs={
                "layer": layers.文字, "height": 2.0,
                "insert": (part_left - 2, part_top + step_len * scale),
            })
            txt.dxf.halign = 2  # 右对齐
            txt.dxf.align_point = (part_left - 2, part_top + step_len * scale)

    # --- 工位标签 ---
    label_entity = msp.add_text(f"{st['name']} {st['desc']}", dxfattribs={
        "layer": layers.文字, "height": 3.0,
        "insert": (part_cx, part_top - 10),
    })
    label_entity.dxf.halign = 1
    label_entity.dxf.align_point = (part_cx, part_top - 10)

    # 信息文字
    msp.add_text(st["info"], dxfattribs={
        "layer": layers.文字, "height": 2.2,
        "insert": (part_left, part_bot + 5),
    })


def generate_dxf():
    """生成完整DXF工序图"""
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()

    # 设置图层、文字、标注
    layers = setup_layers(doc)
    setup_text_style(doc)
    setup_dim_style(doc)

    # 产品信息
    weight_est = round((math.pi*26**2/4*42 + math.pi*36**2/4*6 - math.pi*14**2/4*48) * 7.85 / 1000, 1)
    product_info = ProductInfo(
        company="",
        product_name="法兰套筒",
        drawing_no=f"FLS-26x36x48-D14",
        material="SWCH10A",
        weight=f"{weight_est}g",
        scale="1.5:1",
        date="2026-06-19",
        revision="01",
    )

    # 图框（A3横版）
    sheet_w, sheet_h, left, bottom, right, top = draw_frame(msp, layers, sheet="A3")
    draw_title_block(msp, layers, product_info, sheet_w=sheet_w, sheet_h=sheet_h)

    # 标题
    title = "法兰套筒  六工位冷镦成形工序图  (路线A)"
    title_entity = msp.add_text(title, dxfattribs={
        "layer": layers.文字, "height": 7.0,
        "insert": (sheet_w / 2, top - 12),
    })
    title_entity.dxf.halign = 1
    title_entity.dxf.align_point = (sheet_w / 2, top - 12)

    # 网格布局 3x2
    margin_x = 25
    margin_top_title = 40
    margin_bottom_tech = 65
    gap_x = 12
    gap_y = 15

    avail_w = right - left - 2 * margin_x
    avail_h = top - bottom - margin_top_title - margin_bottom_tech
    cell_w = (avail_w - 2 * gap_x) / 3
    cell_h = (avail_h - gap_y) / 2

    for idx, st in enumerate(STATIONS):
        row = idx // 3
        col = idx % 3
        cx = left + margin_x + col * (cell_w + gap_x) + cell_w / 2
        cy = bottom + margin_bottom_tech + (1 - row) * (cell_h + gap_y) + cell_h / 2
        draw_cylindrical_station(msp, layers, cx, cy, st, cell_w, cell_h)

    # 工序流向箭头（同行工位之间）
    for row in range(2):
        for col in range(2):
            idx = row * 3 + col
            if idx < 5:
                x_from = left + margin_x + col * (cell_w + gap_x) + cell_w + 3
                x_to = left + margin_x + (col + 1) * (cell_w + gap_x) - 3
                cy = bottom + margin_bottom_tech + (1 - row) * (cell_h + gap_y) + cell_h / 2
                msp.add_line((x_from, cy), (x_to, cy), dxfattribs={"layer": layers.粗实线})
                # 箭头
                msp.add_line((x_to - 4, cy - 2), (x_to, cy), dxfattribs={"layer": layers.粗实线})
                msp.add_line((x_to - 4, cy + 2), (x_to, cy), dxfattribs={"layer": layers.粗实线})

    # 技术要求
    tech_x = left + 8
    tech_y = bottom + margin_bottom_tech - 10
    tech_lines = [
        "技术要求：",
        f"1. 线材: D{PROCESS['wire_dia']}mm x L{PROCESS['cutoff_len']}mm (长径比 L/d={PROCESS['L_d_ratio']})",
        f"2. 法兰镦粗面积比: {PROCESS['upset_area_ratio']}倍 (D{PROCESS['flange_od']}/D{PROCESS['wire_dia']})，1次镦粗完成",
        f"3. 估算冷镦力: {PROCESS['force_tons']}吨 (机器{PROCESS['machine']}: {PROCESS['max_force']}吨, 使用率{PROCESS['force_tons']/PROCESS['max_force']*100:.1f}%)",
        f"4. 深径比 H/D={PROCESS['total_H']/PROCESS['hole_dia']:.1f}, 分步冲孔(#3D盲孔->#4D加深->#5D穿透)，降低冲头负荷",
        f"5. 壁厚: {(PROCESS['body_od']-PROCESS['hole_dia'])/2:.0f}mm, 安全",
        f"6. 未注尺寸公差按 GB/T 1804-m 级，形位公差按 GB/T 1184-K 级",
        f"7. 模具材料: 模芯 Cr12MoV(58~62HRC)，模套 60Si2Mn(42~48HRC)",
        f"8. 成品检验按 JB/T 4213-2014 执行",
    ]
    for i, line in enumerate(tech_lines):
        h = 3.5 if i == 0 else 2.5
        msp.add_text(line, dxfattribs={
            "layer": layers.文字, "height": h,
            "insert": (tech_x, tech_y - i * 5.5),
        })

    # 保存
    out_dir = r"D:\cold_heading_die\output"
    os.makedirs(out_dir, exist_ok=True)
    dxf_path = os.path.join(out_dir, "法兰套筒_FLS-26x36x48-D14_Process.dxf")
    doc.saveas(dxf_path)
    return dxf_path


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    path = generate_dxf()
    size_kb = os.path.getsize(path) / 1024
    print(f"[OK] DXF工序图已生成: {path} ({size_kb:.1f} KB)")
    print(f"     用AutoCAD或免费DWG看图软件打开即可")
