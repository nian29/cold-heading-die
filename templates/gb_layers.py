"""
GB/T 14665-2012 机械工程CAD制图规则 — 图层设置
================================================
标准图层标识、颜色、线型、线宽定义。

使用:
    from templates.gb_layers import setup_layers
    layers = setup_layers(doc)
    msp.add_line(..., dxfattribs={"layer": layers.粗实线})
"""

from dataclasses import dataclass


# ============================================================
# 标准线宽组 (GB/T 4457.4-2002)
# 第5组推荐用于A3图纸: 粗0.5 / 细0.25
# ============================================================
THICK = 0.50   # 粗线
THIN  = 0.25   # 细线


# ============================================================
# 图层定义表 (GB/T 14665-2012 表1)
# ============================================================
@dataclass
class LayerDef:
    """单层定义"""
    id: str           # 标识号
    name: str         # 图层名（中文）
    color: int        # DXF颜色号
    linetype: str     # 线型
    lineweight: float # 线宽
    description: str  # 用途说明


# 全部标准图层
LAYER_DEFS = [
    LayerDef("01", "粗实线",   7, "CONTINUOUS", THICK, "可见轮廓线、六角外形"),
    LayerDef("02", "细实线",   3, "CONTINUOUS", THIN,  "波浪线、折线、过渡线"),
    LayerDef("04", "细虚线",   2, "HIDDEN",     THIN,  "不可见轮廓线"),
    LayerDef("05", "点画线",   1, "CENTER",     THIN,  "中心线、轴线、对称线"),
    LayerDef("07", "双点画线", 6, "PHANTOM",    THIN,  "假想线、毛坯轮廓、极限位置"),
    LayerDef("08", "尺寸标注", 3, "CONTINUOUS", THIN,  "尺寸线、尺寸界线、箭头、标注文字"),
    LayerDef("10", "剖面线",   4, "CONTINUOUS", THIN,  "剖面符号、剖面线"),
    LayerDef("11", "文字",     4, "CONTINUOUS", THIN,  "技术要求、说明文字、标题"),
    LayerDef("13", "图框标题", 7, "CONTINUOUS", THICK, "图框线、标题栏外框"),
    LayerDef("14", "工序箭头", 5, "CONTINUOUS", THIN,  "工序流向箭头、辅助线"),
]


@dataclass
class LayerNames:
    """图层名集合，方便代码引用"""
    粗实线: str = ""
    细实线: str = ""
    细虚线: str = ""
    点画线: str = ""
    双点画线: str = ""
    尺寸标注: str = ""
    剖面线: str = ""
    文字: str = ""
    图框标题: str = ""
    工序箭头: str = ""


def setup_layers(doc) -> LayerNames:
    """
    按 GB/T 14665-2012 创建全部标准图层。

    参数:
        doc: ezdxf 文档对象
    返回:
        LayerNames 对象，包含各图层的完整名称
        例如: layers.粗实线 → "01_粗实线"
    """
    # 先加载非连续线型
    _ensure_linetypes(doc)

    names = LayerNames()

    for ldef in LAYER_DEFS:
        full_name = f"{ldef.id}_{ldef.name}"

        # 创建图层
        if full_name not in doc.layers:
            layer = doc.layers.add(name=full_name, color=ldef.color, linetype=ldef.linetype)
        else:
            layer = doc.layers.get(full_name)

        # 设置属性到 LayerNames
        attr_map = {
            "01": "粗实线", "02": "细实线", "04": "细虚线",
            "05": "点画线", "07": "双点画线", "08": "尺寸标注",
            "10": "剖面线", "11": "文字", "13": "图框标题", "14": "工序箭头",
        }
        if ldef.id in attr_map:
            setattr(names, attr_map[ldef.id], full_name)

    return names


# ============================================================
# 非标准线型的加载
# ============================================================
def _ensure_linetypes(doc):
    """确保 HIDDEN、CENTER、PHANTOM 线型已加载"""
    needed = ["HIDDEN", "CENTER", "PHANTOM"]
    for lt in needed:
        if lt not in doc.linetypes:
            try:
                doc.linetypes.add(lt)
            except Exception:
                pass  # 可能已经存在
