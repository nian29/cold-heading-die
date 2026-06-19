# 冷镦成形机 AI 助手 v2.0

CNP-276S 六工位螺帽成形机的全套辅助工具。

## 文件结构

```
D:/cold_heading_die/
├── START.bat                      # 启动面板（双击打开菜单）
├── README.md                      # 本文件
│
│   【DXF 图纸生成】
├── make_chart.py                  # 从产品数据生成工序图 DXF
├── make_chart_from_params.py      # 输入产品尺寸→计算+出图一步完成
├── templates/                     # DXF 模板库（GB 标准）
│   ├── gb_layers.py               #   GB/T 14665 图层设置
│   ├── gb_styles.py               #   GB/T 14691/4458 文字+标注样式
│   ├── gb_frame.py                #   GB/T 14689/10609 图框+标题栏
│   ├── shapes.py                  #   图形基元（六角/中心线/孔/箭头）
│   └── process_chart.py           #   工序图主生成器
│
│   【工艺计算】
├── process_calculator.py          # 工艺参数计算器
├── diagnostic_tree.py             # 故障诊断决策树
├── mold_tracker.py                # 模具寿命追踪
│
│   【AutoCAD】
├── acad_open.py                   # 一键在 AutoCAD 中打开 DXF
│
│   【知识库】
├── export_knowledge.py            # 导出知识库为 HTML（浏览器可读）
├── check_gaps.py                  # 系统缺口分析
│
├── output/                        # 输出文件
│   ├── 冷镦知识库.html             #   最新导出的知识库
│   ├── *_Process.dxf              #   生成的工序图
│   └── mold_life_log.csv          #   模具寿命记录
│
└── archive/                       # v1.0 旧文件（保留备查）
```

## 常见场景使用方法

### 1. 来了新产品，要算工艺出图纸
```
直接用对话：
  "帮我算 M20 螺母的工艺参数"
  → AI 计算线径、切料长度、6工位参数
  → 确认后生成 DXF
  → AutoCAD 自动打开

或者命令行：
  python make_chart_from_params.py S=18.90 H=15.70 hole=10.20 name=M16螺母
```

### 2. 产品打出问题，要排查
```
对话：
  "打出来的东西六角不清晰"
  → AI 按诊断树一步步排查
  → 给出修复方案

或者：
  python diagnostic_tree.py
```

### 3. 记录换模具
```
对话：
  "记一下，#5冲头打了1万5千件，磨损换了"
  → AI 自动记录到模具寿命日志

或者：
  python mold_tracker.py add "#5冲头" 15000 "磨损" "冲头" "SKH51" "TiCN"
```

### 4. 查看模具寿命统计
```
python mold_tracker.py stats
python mold_tracker.py remind     # 提醒快该换的模具
```

### 5. 导出知识库（离线阅读）
```
python export_knowledge.py
→ output/冷镦知识库.html
→ 用 Chrome 打开，Ctrl+P 打印
```

### 6. 快速启动面板
```
双击 START.bat
→ 菜单选择：知识库 / 图纸 / 输出文件夹 / 学习笔记
```

## 知识库覆盖范围

所有知识存储在 `.claude/projects/.../memory/` 目录下，共 9 个文件：

| 文件 | 内容 |
|------|------|
| cnp276s-cold-heading-machine.md | CNP-276S 技术参数、操作要点 |
| cold-heading-wire-materials.md | 线材牌号、退火、磷皂化 |
| cold-heading-process-parameters.md | 缩径、反挤压、模具设计参数 |
| cold-heading-defects-diagnosis.md | 7 大缺陷诊断 |
| cold-heading-machine-operation.md | 操作 SOP、换规格、维保 |
| cold-heading-quality-control.md | 质量控制、量具使用 |
| cold-heading-post-processing.md | 搓丝攻牙、热处理、电镀 |
| cold-heading-drawing-standards.md | 工序图行业标准 (JB/T) |
| autocad-process-drawing-standards.md | AutoCAD 制图标准 (GB/T) |

## 每日学习

每天早上 9:57 自动生成一课，追加到桌面 `冷镦知识每日学习.txt`
话题池 100 个话题，覆盖冷镦全流程。

## 依赖

- Python 3.12+
- ezdxf (DXF 生成)
- cadquery (3D 模型)
- matplotlib (预览图)
- pyautocad (AutoCAD 操控，可选)
- comtypes (AutoCAD COM，可选)
