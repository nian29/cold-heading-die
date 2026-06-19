"""
共享配置 v1.0
=============
所有工具从这里读取路径和设置，不要硬编码。
"""

import os

# 项目根目录（自动检测）
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

# 子目录
KNOWLEDGE_DIR = os.path.join(PROJECT_ROOT, "knowledge")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "output")
TEMPLATES_DIR = os.path.join(PROJECT_ROOT, "templates")
ARCHIVE_DIR = os.path.join(PROJECT_ROOT, "archive")

# 当前年份（不硬编码！）
from datetime import datetime
CURRENT_YEAR = datetime.now().year

# 中文错误提示模板
def friendly_error(exception, context=""):
    """把Python异常转成大白话"""
    etype = type(exception).__name__
    emsg = str(exception)

    messages = {
        "FileNotFoundError": f"找不到文件：{emsg}\n请确认文件路径对不对，文件还在不在。",
        "ModuleNotFoundError": f"缺少组件：{emsg}\n请运行 check_env.py 检查环境。",
        "ImportError": f"导入失败：{emsg}\n可能缺了某个Python包，运行 check_env.py 看看。",
        "KeyError": f"数据缺少字段：{emsg}\n可能是输入参数不完整。",
        "ValueError": f"数据格式不对：{emsg}\n请检查输入的数字格式。",
        "TypeError": f"数据类型不对：{emsg}",
        "RuntimeError": f"运行出错：{emsg}",
        "ConnectionResetError": "网络连接断了，请检查网络。",
        "TimeoutError": "操作超时，可能网络不好或服务器忙。",
        "PermissionError": f"没有权限：{emsg}\n请确认文件没有被其他程序打开。",
        "OSError": f"系统错误：{emsg}",
        "json.JSONDecodeError": "数据格式损坏，请检查文件是否完整。",
    }

    prefix = f"「{context}」" if context else ""
    return f"{prefix}{messages.get(etype, f'出错了（{etype}）：{emsg}')}"


def ensure_dirs():
    """确保所有输出目录存在"""
    for d in [OUTPUT_DIR, KNOWLEDGE_DIR, os.path.join(OUTPUT_DIR, "logs"),
              os.path.join(OUTPUT_DIR, "maintenance")]:
        os.makedirs(d, exist_ok=True)


if __name__ == "__main__":
    print(f"项目根目录: {PROJECT_ROOT}")
    print(f"知识库: {KNOWLEDGE_DIR}")
    print(f"输出: {OUTPUT_DIR}")
    print(f"当前年份: {CURRENT_YEAR}")
    ensure_dirs()
    print("✅ 配置正常")
