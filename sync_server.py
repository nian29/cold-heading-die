"""
冷镦助手手机同步服务器 v1.0
=============================
在同一局域网内用手机浏览器访问面板和报告。

启动: python sync_server.py
      → 显示本机IP:端口 → 手机浏览器打开即可

依赖: 纯 Python 标准库（无第三方依赖）
"""

import os
import json
import http.server
import socket
import sys
from datetime import datetime

PORT = 8888
OUTPUT_DIR = r"D:\cold_heading_die\output"


def get_local_ip():
    """获取本机局域网IP"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>冷镦助手 · 手机面板</title>
<style>
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ font-family:"Microsoft YaHei",sans-serif; background:linear-gradient(135deg,#1a1a2e,#16213e); min-height:100vh; padding:15px; color:white; }}
.header {{ text-align:center; padding:20px 0; }}
.header h1 {{ font-size:1.3em; }}
.header .ip {{ opacity:0.5; font-size:0.75em; }}
.grid {{ display:grid; grid-template-columns:1fr 1fr; gap:10px; max-width:400px; margin:0 auto; }}
.btn {{ background:rgba(255,255,255,0.1); border:1px solid rgba(255,255,255,0.15); border-radius:12px; padding:18px 10px; text-align:center; color:white; text-decoration:none; display:block; font-size:0.85em; }}
.btn .icon {{ font-size:1.6em; display:block; margin-bottom:4px; }}
.files {{ max-width:400px; margin:15px auto; }}
.file {{ background:rgba(255,255,255,0.05); padding:10px 14px; margin:6px 0; border-radius:8px; display:flex; justify-content:space-between; align-items:center; font-size:0.85em; }}
.file a {{ color:#e74c3c; text-decoration:none; }}
.refresh {{ text-align:center; margin-top:15px; opacity:0.5; font-size:0.75em; }}
</style>
</head>
<body>
<div class="header">
  <h1>🔧 冷镦助手</h1>
  <div class="ip">{ip}:{port}</div>
</div>

<div class="grid">
  <a class="btn" href="/panel.html"><span class="icon">🖥️</span>启动面板</a>
  <a class="btn" href="/kb.html"><span class="icon">📚</span>知识库</a>
  <a class="btn" href="/3d.html"><span class="icon">🎯</span>3D查看器</a>
  <a class="btn" href="/mold3d.html"><span class="icon">🔩</span>模具3D</a>
  <a class="btn" href="/report.html"><span class="icon">📊</span>生产报告</a>
  <a class="btn" href="/mold_dashboard.html"><span class="icon">📋</span>模具看板</a>
</div>

<div class="files">
  <h3 style="margin:10px 0;font-size:0.95em;">📁 最新文件</h3>
  {file_list}
</div>

<div class="refresh">
  刷新: <a href="/" style="color:#e74c3c;">点击</a>
  · {time}
  · 本页面只能在家里WiFi用
</div>
</body>
</html>"""


def make_file_list():
    """生成最新文件列表"""
    files = []
    if os.path.exists(OUTPUT_DIR):
        for f in sorted(os.listdir(OUTPUT_DIR), reverse=True):
            fpath = os.path.join(OUTPUT_DIR, f)
            if os.path.isfile(fpath) and f.endswith('.html'):
                mtime = datetime.fromtimestamp(os.path.getmtime(fpath))
                files.append((f, mtime.strftime('%m-%d %H:%M')))

    if not files:
        return "<p style='opacity:0.5;text-align:center;'>暂无文件</p>"

    lines = []
    for f, mtime in files[:10]:
        safe_name = f
        lines.append(f'<div class="file"><span>{safe_name[:35]}</span>'
                    f'<span>{mtime} <a href="/{safe_name}">打开</a></span></div>')
    return '\n'.join(lines)


class SyncHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=OUTPUT_DIR, **kwargs)

    def do_GET(self):
        # 首页 = 导航面板
        if self.path == '/' or self.path == '/index.html':
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            ip = get_local_ip()
            now = datetime.now().strftime('%H:%M')
            html = HTML_TEMPLATE.format(
                ip=ip, port=PORT,
                file_list=make_file_list(),
                time=now
            )
            self.wfile.write(html.encode('utf-8'))
            return

        # 特殊路径映射
        path_map = {
            '/panel.html': '冷镦助手面板.html',
            '/kb.html': '冷镦知识库.html',
            '/3d.html': '冷镦3D查看器.html',
            '/mold3d.html': '模具3D查看器.html',
            '/report.html': 'logs/本周生产报告.html',
            '/mold_dashboard.html': '模具寿命看板.html',
        }

        if self.path in path_map:
            self.path = '/' + path_map[self.path]

        return super().do_GET()

    def log_message(self, format, *args):
        # 简化日志
        print(f"  {self.client_address[0]} → {self.path}")


def main():
    ip = get_local_ip()

    print("=" * 50)
    print("  冷镦助手 · 手机同步服务器")
    print("=" * 50)
    print()
    print(f"  📱 手机浏览器打开:")
    print(f"     http://{ip}:{PORT}")
    print()
    print(f"  💡 手机和电脑要连同一个WiFi")
    print(f"  🛑 按 Ctrl+C 停止")
    print()

    server = http.server.HTTPServer(("0.0.0.0", PORT), SyncHandler)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务器已停止")
        server.shutdown()


if __name__ == "__main__":
    main()
