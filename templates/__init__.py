"""
冷镦工序图模板库 v2.0
=====================
参数化、可复用的冷镦成形工序图生成框架。

标准依据:
  GB/T 14665-2012  机械工程CAD制图规则 (图层/颜色/线型)
  GB/T 14689-2008  技术制图 图纸幅面及格式
  GB/T 14691-1993  技术制图 字体
  GB/T 4457.4-2002 机械制图 图线
  GB/T 4458.4-2003 机械制图 尺寸注法
  GB/T 10609.1-2008 技术制图 标题栏
  JB/T 4213-2014   紧固件冷镦模 技术条件
  JB/T 4210-2014   六角螺母冷镦模

模块结构:
  gb_layers.py    — 图层设置
  gb_styles.py    — 文字/标注样式
  gb_frame.py     — 图框 + 标题栏
  shapes.py       — 图形基元 (六角、中心线、孔、箭头...)
  process_chart.py — 工序图主生成器

快速开始:
  >>> import ezdxf
  >>> from templates import (
  ...     setup_layers, setup_text_style, setup_dim_style,
  ...     draw_frame, draw_title_block,
  ...     StationData, ChartConfig, ProductInfo,
  ...     generate_process_chart,
  ... )
  >>>
  >>> doc = ezdxf.new("R2010")
  >>> msp = doc.modelspace()
  >>> layers = setup_layers(doc)
  >>> setup_text_style(doc)
  >>> setup_dim_style(doc)
  >>> draw_frame(msp, layers)
  >>>
  >>> product = ProductInfo(
  ...     company="XX公司", product_name="M20螺母",
  ...     drawing_no="M20-001", material="ML08AL",
  ... )
  >>> draw_title_block(msp, layers, product)
  >>>
  >>> stations = [StationData(name="#1D", ...), ...]
  >>> generate_process_chart(msp, layers, product, stations)
  >>>
  >>> doc.saveas("output.dxf")

版本: 2.0
日期: 2026-06-18
"""

from .gb_layers import setup_layers, LayerNames, LAYER_DEFS, THICK, THIN
from .gb_styles import setup_text_style, setup_dim_style
from .gb_frame import (
    draw_frame, draw_title_block,
    ProductInfo, SheetSize, SHEET_SIZES,
)
from .shapes import (
    hex_vertices_flat,
    draw_hex_flat_top,
    draw_centerline_h, draw_centerline_v, draw_centerline_cross,
    draw_hole,
    draw_dim_s, draw_dim_e, draw_dim_hole, draw_dim_delta,
    draw_process_arrow,
    draw_section_rect, draw_internal_step,
    draw_station_label, draw_extra_dims,
)
from .process_chart import (
    StationData, ChartConfig,
    generate_process_chart,
    DEFAULT_TECH_REQUIREMENTS,
)

__version__ = "2.0"
__all__ = [
    # gb_layers
    "setup_layers", "LayerNames", "LAYER_DEFS", "THICK", "THIN",
    # gb_styles
    "setup_text_style", "setup_dim_style",
    # gb_frame
    "draw_frame", "draw_title_block", "ProductInfo", "SheetSize", "SHEET_SIZES",
    # shapes
    "hex_vertices_flat", "draw_hex_flat_top",
    "draw_centerline_h", "draw_centerline_v", "draw_centerline_cross",
    "draw_hole", "draw_dim_s", "draw_dim_e", "draw_dim_hole", "draw_dim_delta",
    "draw_process_arrow", "draw_section_rect", "draw_internal_step",
    "draw_station_label", "draw_extra_dims",
    # process_chart
    "StationData", "ChartConfig", "generate_process_chart", "DEFAULT_TECH_REQUIREMENTS",
]
