"""
GB/T 14689-2008 图纸幅面与格式 + GB/T 10609.1-2008 标题栏
==========================================================
A3/A4 图框、标题栏的绘制函数。

使用:
    from templates.gb_frame import draw_frame, draw_title_block
    draw_frame(msp, layers, sheet="A3")
    draw_title_block(msp, layers, product_info)
"""

from dataclasses import dataclass
from typing import Optional


# ============================================================
# 标准幅面 (GB/T 14689-2008)
# ============================================================
@dataclass
class SheetSize:
    width: float
    height: float

SHEET_SIZES = {
    "A4": SheetSize(210, 297),
    "A3": SheetSize(420, 297),   # A3 横放为冷镦工序图首选
    "A2": SheetSize(594, 420),
}

# 装订边 (留装订边格式)
BIND_MARGIN = 25    # 左
OTHER_MARGIN = 5    # 上/下/右

# 标题栏尺寸
TB_WIDTH = 180      # 标题栏总宽
TB_HEIGHT = 40      # 标题栏总高


# ============================================================
# 产品信息数据结构
# ============================================================
@dataclass
class ProductInfo:
    """产品图纸元信息"""
    company: str = ""           # 公司名称
    product_name: str = ""      # 品名规格
    drawing_no: str = ""        # 图号
    material: str = ""          # 材料牌号
    weight: str = ""            # 重量 (含单位)
    scale: str = "3:1"          # 比例
    date: str = ""              # 日期
    revision: str = "01"        # 版次
    designer: str = ""          # 设计
    checker: str = ""           # 校对
    approver: str = ""          # 批准
    unit: str = "mm"            # 单位


# ============================================================
# 图框绘制
# ============================================================
def draw_frame(msp, layers, sheet: str = "A3"):
    """
    绘制标准图框 (GB/T 14689-2008)

    参数:
        msp: ezdxf modelspace
        layers: LayerNames 对象 (含 细实线、图框标题)
        sheet: 幅面代号 "A3" | "A4" | "A2"
    返回:
        (sheet_w, sheet_h, plot_min_x, plot_min_y, plot_max_x, plot_max_y)
    """
    if sheet not in SHEET_SIZES:
        raise ValueError(f"不支持的幅面: {sheet}，可选: {list(SHEET_SIZES.keys())}")

    size = SHEET_SIZES[sheet]
    W, H = size.width, size.height

    # 纸边界 (细实线)
    msp.add_lwpolyline(
        [(0, 0), (W, 0), (W, H), (0, H), (0, 0)],
        dxfattribs={"layer": layers.细实线}
    )

    # 图框线 (粗实线) - 留装订边
    left = BIND_MARGIN
    bottom = OTHER_MARGIN
    right = W - OTHER_MARGIN
    top = H - OTHER_MARGIN

    msp.add_lwpolyline(
        [(left, bottom), (right, bottom),
         (right, top), (left, top), (left, bottom)],
        dxfattribs={"layer": layers.图框标题}
    )

    # 图幅标记 (右下角外侧)
    msp.add_text(sheet, dxfattribs={
        "layer": layers.文字,
        "height": 3.0,
        "insert": (right - 12, bottom - 6),
    })

    return W, H, left, bottom, right, top


# ============================================================
# 标题栏绘制 (GB/T 10609.1)
# ============================================================
def draw_title_block(msp, layers, info: ProductInfo, sheet_w: float = 420, sheet_h: float = 297):
    """
    在图纸右下角绘制标准标题栏。

    标题栏布局 (简化GB/T 10609.1):
    ┌──────────────────────────────────────┐
    │             (公司名称)                 │
    │ 品名规格：[产品名]   图号：[图号]      │
    │ 材料：[材料]   重量：[重量]   比例     │
    │ 设计/校对/批准         日期  版次      │
    └──────────────────────────────────────┘

    参数:
        msp: modelspace
        layers: LayerNames
        info: ProductInfo 产品信息
        sheet_w: 图纸宽度 (用于定位)
        sheet_h: 图纸高度 (用于定位)
    """
    right = sheet_w - OTHER_MARGIN
    bottom = OTHER_MARGIN

    tb_x = right - TB_WIDTH
    tb_y = bottom

    # --- 外框 (粗实线) ---
    msp.add_lwpolyline(
        [(tb_x, tb_y), (tb_x + TB_WIDTH, tb_y),
         (tb_x + TB_WIDTH, tb_y + TB_HEIGHT),
         (tb_x, tb_y + TB_HEIGHT), (tb_x, tb_y)],
        dxfattribs={"layer": layers.图框标题}
    )

    # --- 内部分隔线 (细实线) ---
    # 横线
    for y_offset in [8, 16, 26]:
        msp.add_line(
            (tb_x, tb_y + y_offset),
            (tb_x + TB_WIDTH, tb_y + y_offset),
            dxfattribs={"layer": layers.细实线}
        )
    # 竖线
    for x_offset in [30, 80, 130]:
        msp.add_line(
            (tb_x + x_offset, tb_y + 8),
            (tb_x + x_offset, tb_y + TB_HEIGHT),
            dxfattribs={"layer": layers.细实线}
        )

    # --- 文字内容 ---
    L = layers.文字
    # 公司名 (顶部居中)
    if info.company:
        msp.add_text(info.company, dxfattribs={
            "layer": L, "height": 4.5,
            "insert": (tb_x + TB_WIDTH/2 - 15, tb_y + 33),
        })

    # 品名 + 图号
    msp.add_text(f"品名规格：{info.product_name}", dxfattribs={
        "layer": L, "height": 3.0,
        "insert": (tb_x + 33, tb_y + 22),
    })
    msp.add_text(f"图号：{info.drawing_no}", dxfattribs={
        "layer": L, "height": 3.0,
        "insert": (tb_x + 133, tb_y + 22),
    })

    # 材料 + 重量 + 比例
    msp.add_text(f"材料：{info.material}", dxfattribs={
        "layer": L, "height": 3.0,
        "insert": (tb_x + 33, tb_y + 13),
    })
    if info.weight:
        msp.add_text(f"重量：{info.weight}", dxfattribs={
            "layer": L, "height": 3.0,
            "insert": (tb_x + 83, tb_y + 13),
        })
    msp.add_text(f"比例：{info.scale}", dxfattribs={
        "layer": L, "height": 3.0,
        "insert": (tb_x + 133, tb_y + 13),
    })

    # 设计/校对/批准
    msp.add_text("设计", dxfattribs={"layer": L, "height": 2.8, "insert": (tb_x + 2, tb_y + 3)})
    msp.add_text("校对", dxfattribs={"layer": L, "height": 2.8, "insert": (tb_x + 32, tb_y + 3)})
    msp.add_text("审核", dxfattribs={"layer": L, "height": 2.8, "insert": (tb_x + 62, tb_y + 3)})
    msp.add_text("批准", dxfattribs={"layer": L, "height": 2.8, "insert": (tb_x + 92, tb_y + 3)})

    # 日期 + 版次
    if info.date:
        msp.add_text(f"日期：{info.date}", dxfattribs={
            "layer": L, "height": 2.5,
            "insert": (tb_x + 133, tb_y + 3),
        })
    msp.add_text(f"版次：{info.revision}", dxfattribs={
        "layer": L, "height": 2.5,
        "insert": (tb_x + 133, tb_y - 4),
    })

    # 单位
    msp.add_text(f"单位：{info.unit}", dxfattribs={
        "layer": L, "height": 2.0,
        "insert": (tb_x + 133, tb_y - 8),
    })
