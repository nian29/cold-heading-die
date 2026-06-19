"""
浏览器打开工具
==============
用 Chrome/Edge 打开 HTML 文件，避免系统默认 IE。

用法:
  from browser_open import open_in_browser
  open_in_browser('path/to/file.html')
"""

import os
import subprocess


def find_chrome():
    """查找 Chrome 安装路径"""
    paths = [
        os.path.expanduser(r'~\AppData\Local\Google\Chrome\Application\chrome.exe'),
        r'C:\Program Files\Google\Chrome\Application\chrome.exe',
        r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
    ]
    for p in paths:
        if os.path.exists(p):
            return p
    return None


def find_edge():
    """查找 Edge 安装路径"""
    paths = [
        r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
    ]
    for p in paths:
        if os.path.exists(p):
            return p
    return None


def open_in_browser(filepath, browser=None):
    """
    用 Chrome/Edge 打开 HTML 文件。

    参数:
      filepath: HTML 文件路径
      browser: 指定浏览器路径 (None=自动检测)
    返回: True/False
    """
    if not os.path.exists(filepath):
        print(f"[ERROR] File not found: {filepath}")
        return False

    if browser is None:
        browser = find_chrome() or find_edge()

    if browser and os.path.exists(browser):
        subprocess.Popen([browser, filepath])
        return True

    # 最后降级为系统默认
    os.startfile(filepath)
    return True


# 测试
if __name__ == "__main__":
    chrome = find_chrome()
    edge = find_edge()
    print(f"Chrome: {chrome or 'NOT FOUND'}")
    print(f"Edge:   {edge or 'NOT FOUND'}")
