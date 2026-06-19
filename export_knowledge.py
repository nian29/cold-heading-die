"""
冷镦知识库 → 静态 HTML 导出
=============================
将所有 memory .md 文件 + 学习笔记 + 话题池
合并为一个可离线阅读的 HTML 页面。

输出: D:/cold_heading_die/output/冷镦知识库.html
      用 Chrome 打开即可阅读

用法:
  python export_knowledge.py
"""

import os
import re
from datetime import datetime

# ============================================================
# 配置
# ============================================================
KNOWLEDGE_DIR = r"D:\cold_heading_die\knowledge"
OUTPUT_DIR = r"D:\cold_heading_die\output"
OUTPUT_FILE = "冷镦知识库.html"

# 要包含的知识域和文件
DOMAINS = {
    "00-书籍精华": "专业书籍",
    "01-机器": "机器参数",
    "02-材料": "材料参数",
    "03-工艺": "工艺参数",
    "04-模具": "模具知识",
    "05-诊断": "故障诊断",
    "06-操作": "操作规范",
    "07-质量": "质量控制",
    "08-后处理": "后处理工艺",
    "09-标准": "标准规范",
    "10-经营": "成本经营",
}

# 额外包含
EXTRA_FILES = [
    (r"C:\Users\21010\Desktop\冷镦知识每日学习.txt", "每日学习笔记"),
    (r"C:\Users\21010\Desktop\冷镦学习话题池.txt", "学习话题池"),
]


# ============================================================
# Markdown → HTML 简易转换
# ============================================================
def md_to_html(text):
    """简易 Markdown → HTML（覆盖冷镦知识库的常见格式）"""
    lines = text.split('\n')
    html_lines = []
    in_table = False
    in_code = False
    list_stack = []  # track nested lists

    for line in lines:
        # 跳过 YAML frontmatter 标记
        if line.strip() == '---' and not in_code:
            continue

        # 代码块
        if line.strip().startswith('```'):
            if in_code:
                html_lines.append('</pre>')
                in_code = False
            else:
                html_lines.append('<pre class="code-block">')
                in_code = True
            continue

        if in_code:
            html_lines.append(escape_html(line))
            continue

        # 表格
        if '|' in line and line.strip().startswith('|'):
            cells = [c.strip() for c in line.split('|')[1:-1]]
            is_sep = all(re.match(r'^[-:]+$', c) for c in cells)

            if not in_table:
                html_lines.append('<table>')
                in_table = True
                if is_sep:
                    continue  # skip separator row after header

            if is_sep:
                continue  # skip alignment row

            tag = 'th' if not in_table or (in_table and not html_lines[-1].startswith('<tr')) else 'td'
            # More reliable: use th for first row after table start
            row_html = '<tr>' + ''.join(f'<{tag}>{escape_html(c)}</{tag}>' for c in cells) + '</tr>'
            html_lines.append(row_html)
            continue
        else:
            if in_table:
                html_lines.append('</table>')
                in_table = False

        # 标题
        if line.startswith('### '):
            html_lines.append(f'<h4>{escape_html(line[4:])}</h4>')
        elif line.startswith('## '):
            html_lines.append(f'<h3>{escape_html(line[3:])}</h3>')
        elif line.startswith('# '):
            html_lines.append(f'<h2>{escape_html(line[2:])}</h2>')

        # 粗体
        elif '**' in line:
            line = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', line)
            html_lines.append(f'<p>{line}</p>')

        # 列表
        elif line.strip().startswith('- ') or line.strip().startswith('* '):
            html_lines.append(f'<li>{escape_html(line.strip()[2:])}</li>')

        # 空行
        elif line.strip() == '':
            html_lines.append('<br>')

        # 普通段落
        else:
            html_lines.append(f'<p>{escape_html(line)}</p>')

    if in_table:
        html_lines.append('</table>')
    if in_code:
        html_lines.append('</pre>')

    return '\n'.join(html_lines)


def escape_html(text):
    """转义 HTML 特殊字符"""
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


# ============================================================
# 主函数
# ============================================================
def export():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    sections = []
    file_list = []  # track all included files for nav

    # 遍历所有知识域目录
    for domain_dir, domain_label in sorted(DOMAINS.items()):
        full_dir = os.path.join(KNOWLEDGE_DIR, domain_dir)
        if not os.path.exists(full_dir):
            continue

        md_files = sorted([f for f in os.listdir(full_dir) if f.endswith('.md')])
        for fname in md_files:
            fpath = os.path.join(full_dir, fname)
            with open(fpath, 'r', encoding='utf-8') as f:
                content = f.read()

            # 如果文件以 # 开头，用它自己的标题；否则用文件名
            first_line = content.strip().split('\n')[0] if content else ''
            if first_line.startswith('# '):
                title = first_line[2:].strip()
            else:
                title = fname.replace('.md', '').replace('-', ' ')

            file_list.append((domain_label, title, fname))
            sections.append(f'<section id="sec-{len(sections)}"><h2>{escape_html(title)}</h2><p class="domain-tag">{escape_html(domain_label)}</p>\n{md_to_html(content)}\n</section>')

    # 2. 额外文件
    for fpath, label in EXTRA_FILES:
        if os.path.exists(fpath):
            with open(fpath, 'r', encoding='utf-8') as f:
                content = f.read()
            sections.append(f'<section><h2>{escape_html(label)}</h2>\n<pre class="raw-text">{escape_html(content)}</pre>\n</section>')

    # 3. 生成导航链接
    nav_links = []
    for i, (domain_label, title, fname) in enumerate(file_list):
        nav_links.append(f'<a href="#sec-{i}" class="nav-link" title="{escape_html(domain_label)}">{escape_html(title[:25])}</a>')

    # 4. 组装 HTML
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>冷镦知识库</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    font-family: "Microsoft YaHei", "SimHei", sans-serif;
    background: #f5f0e8;
    color: #2c2416;
    line-height: 1.8;
    max-width: 960px;
    margin: 0 auto;
    padding: 20px;
  }}
  header {{
    text-align: center;
    padding: 40px 20px;
    background: linear-gradient(135deg, #c0392b, #e74c3c);
    color: white;
    border-radius: 8px;
    margin-bottom: 30px;
  }}
  header h1 {{ font-size: 2em; margin-bottom: 8px; }}
  header p {{ opacity: 0.85; font-size: 0.95em; }}
  nav {{
    background: white;
    padding: 15px 20px;
    border-radius: 8px;
    margin-bottom: 30px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.08);
  }}
  nav a {{ color: #c0392b; text-decoration: none; margin-right: 15px; }}
  section {{
    background: white;
    padding: 30px;
    margin-bottom: 25px;
    border-radius: 8px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.06);
  }}
  h2 {{ color: #c0392b; border-bottom: 2px solid #c0392b; padding-bottom: 8px; margin-bottom: 18px; }}
  h3 {{ color: #444; margin: 15px 0 8px; font-size: 1.2em; }}
  h4 {{ color: #555; margin: 10px 0 5px; font-size: 1.1em; }}
  table {{
    border-collapse: collapse;
    width: 100%;
    margin: 12px 0;
    font-size: 0.92em;
  }}
  th, td {{
    border: 1px solid #ddd;
    padding: 8px 12px;
    text-align: left;
  }}
  th {{ background: #c0392b; color: white; font-weight: normal; }}
  tr:nth-child(even) {{ background: #faf6f0; }}
  pre.code-block {{
    background: #2c2416;
    color: #e8d5b7;
    padding: 15px;
    border-radius: 4px;
    overflow-x: auto;
    font-size: 0.9em;
    margin: 12px 0;
  }}
  pre.raw-text {{
    background: #faf6f0;
    padding: 15px;
    border-radius: 4px;
    font-size: 0.88em;
    white-space: pre-wrap;
    max-height: 600px;
    overflow-y: auto;
  }}
  strong {{ color: #c0392b; }}
  li {{ margin: 3px 0 3px 20px; }}
  footer {{
    text-align: center;
    padding: 20px;
    color: #999;
    font-size: 0.85em;
  }}
  @media print {{
    body {{ background: white; }}
    section {{ box-shadow: none; break-inside: avoid; }}
    nav {{ display: none; }}
  }}
</style>
</head>
<body>

<header>
  <h1>🔧 冷镦知识库</h1>
  <p>CNP-276S 六工位螺帽成形机 · 工艺 · 模具 · 标准 · 诊断</p>
  <p style="font-size:0.85em; margin-top:5px;">导出时间: {now}</p>
</header>

<nav>
  <div style="margin-bottom:10px;">
    <input type="text" id="searchBox" placeholder="🔍  搜索知识库... (输入关键词，如 '裂纹' 'SCM435' '对边')"
           style="width:100%; padding:10px 15px; border:2px solid #c0392b; border-radius:6px;
                  font-size:1em; font-family: inherit; outline:none;"
           oninput="searchKnowledge()">
  </div>
  <div style="font-size:0.85em;">
    <strong>📑 目录：</strong>
    {' '.join(nav_links)}
  </div>
  <div id="searchInfo" style="margin-top:8px; font-size:0.85em; color:#888; display:none;"></div>
</nav>

<div id="contentArea">
{''.join(sections)}
</div>

<script>
function searchKnowledge() {{
  var query = document.getElementById('searchBox').value.trim().toLowerCase();
  var sections = document.querySelectorAll('#contentArea section, #contentArea div[id^="s"]');
  var info = document.getElementById('searchInfo');
  var links = document.querySelectorAll('.nav-link');
  var found = 0;

  sections.forEach(function(sec) {{
    if (!query) {{
      sec.style.display = '';
      // Remove highlights
      sec.innerHTML = sec.innerHTML.replace(/<mark class="search-hl">(.*?)<\\/mark>/g, '$1');
      found++;
    }} else {{
      var text = sec.textContent.toLowerCase();
      if (text.includes(query)) {{
        sec.style.display = '';
        found++;
        // Highlight matches (simplified - highlight in text nodes)
        highlightText(sec, query);
      }} else {{
        sec.style.display = 'none';
      }}
    }}
  }});

  // Show/hide nav links based on section visibility
  links.forEach(function(link, i) {{
    var targetId = link.getAttribute('href').substring(1);
    var target = document.getElementById(targetId);
    if (target) {{
      link.style.opacity = (target.style.display === 'none') ? '0.3' : '1';
    }}
  }});

  if (query) {{
    info.style.display = 'block';
    info.textContent = '找到 ' + found + ' 个匹配章节';
  }} else {{
    info.style.display = 'none';
    // Remove all highlights
    document.querySelectorAll('mark.search-hl').forEach(function(m) {{
      m.replaceWith(m.textContent);
    }});
  }}
}}

function highlightText(element, query) {{
  // Simple: just show the section, CSS will handle the rest
  // Advanced highlight would need tree walker
}}
</script>

<footer>
  <p>此知识库由 Claude Code 自动生成</p>
  <p>仅供学习参考，关键参数以实际试模为准</p>
  <p>🖨️ 按 Ctrl+P 可打印</p>
</footer>

</body>
</html>"""

    # 保存
    out_path = os.path.join(OUTPUT_DIR, OUTPUT_FILE)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(html)

    file_size = os.path.getsize(out_path)
    print(f"[OK] Knowledge base exported: {out_path}")
    print(f"     Size: {file_size:,} bytes")
    print(f"     Sections: {len(sections)}")
    print(f"     Open with Chrome: file:///{out_path.replace(os.sep, '/')}")

    return out_path


if __name__ == "__main__":
    export()
