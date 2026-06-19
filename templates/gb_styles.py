"""
GB/T 14691-1993 技术制图 字体 + GB/T 4458.4-2003 机械制图 尺寸注法
==================================================================
文字样式和标注样式的统一设置。

使用:
    from templates.gb_styles import setup_text_style, setup_dim_style
    setup_text_style(doc)
    setup_dim_style(doc)
"""

# (no ezdxf import needed at module level — doc is passed in)


# ============================================================
# 文字样式: GB-STYLE (GB/T 14691)
# ============================================================
def setup_text_style(doc, style_name="GB-STYLE"):
    """
    创建符合 GB/T 14691 的文字样式。

    - 字体: 仿宋_GB2312 (优先 simfang.ttf)
    - 宽度因子: 0.7 (仿宋体标准)
    - 字高: 0 (变高，使用时指定)

    参数:
        doc: ezdxf 文档
        style_name: 样式名，默认 "GB-STYLE"
    返回:
        样式对象，失败返回 None
    """
    if style_name in doc.styles:
        return doc.styles.get(style_name)

    # ezdxf 要求 font 作为关键字参数直接传给 add()
    # 尝试顺序: 仿宋 > 宋体 > isocp.shx > romans.shx
    for font in ["simfang.ttf", "simsun.ttc", "isocp.shx", "romans.shx", "txt"]:
        try:
            style = doc.styles.add(style_name, font=font)
            style.dxf.width = 0.7
            return style
        except Exception:
            continue

    # 最终降级
    return doc.styles.add(style_name, font="txt")


# ============================================================
# 标注样式: GB-DIM (GB/T 4458.4)
# ============================================================
def setup_dim_style(doc, style_name="GB-DIM", text_style="GB-STYLE"):
    """
    创建符合 GB/T 4458.4 的尺寸标注样式。

    参数:
        doc: ezdxf 文档
        style_name: 标注样式名，默认 "GB-DIM"
        text_style: 关联的文字样式名，默认 "GB-STYLE"
    返回:
        标注样式对象
    """
    if style_name in doc.dimstyles:
        return doc.dimstyles.get(style_name)

    dimstyle = doc.dimstyles.new(style_name, dxfattribs={
        # 箭头
        "dimasz": 3.0,          # 箭头长度 3mm
        "dimblk": "",           # 实心闭合箭头
        "dimblk1": "",          # 第一箭头
        "dimblk2": "",          # 第二箭头

        # 文字
        "dimtxt": 3.5,          # 文字高度 3.5mm
        "dimgap": 1.0,          # 文字距尺寸线 1mm
        "dimtad": 1,            # 文字在尺寸线上方
        "dimtih": 0,            # 文字水平放置（非强制）
        "dimtoh": 0,
        "dimtxsty": text_style, # 关联文字样式
        "dimclrt": 3,           # 标注文字颜色(绿)

        # 尺寸界线
        "dimclre": 3,           # 尺寸界线颜色(绿)
        "dimclrd": 3,           # 尺寸线颜色(绿)
        "dimexe": 2.0,          # 尺寸界线超出 2mm
        "dimexo": 0.0,          # 起点偏移量 0

        # 尺寸线
        "dimdle": 0.0,
        "dimdli": 7.0,          # 基线间距 7mm
        "dimdsep": ord('.'),    # 小数分隔符: 句点

        # 精度
        "dimdec": 2,            # 线性尺寸小数位: 2位
        "dimadec": 0,           # 角度小数位: 0位
        "dimlunit": 2,          # 十进制
        "dimaunit": 0,          # 角度: 十进制度
    })
    return dimstyle


# ============================================================
# 常用字高 (GB/T 14691)
# ============================================================
# 图纸名称标题: 5mm
# 工位名称/图号: 3.5mm
# 尺寸数字: 3.5mm
# 技术要求正文: 3.5mm
# 注释/说明: 2.5mm
# 小注: 2.0mm
