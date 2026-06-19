"""
环境检测脚本 v1.0
=================
运行: python check_env.py
检查所有依赖是否就绪，用大白话告诉你缺什么。
"""

import sys
import os

def check():
    print("=" * 50)
    print("  冷镦助手 · 环境检查")
    print("=" * 50)
    print()

    ok_count = 0
    warn_count = 0
    err_count = 0

    # Python版本
    v = sys.version_info
    print(f"Python {v.major}.{v.minor}.{v.micro}")
    if v >= (3, 8):
        print("  ✅ Python 版本够用")
        ok_count += 1
    else:
        print("  ❌ Python 太旧了，至少要 3.8 以上")
        err_count += 1

    # 项目目录
    proj_dir = r"D:\cold_heading_die"
    if os.path.isdir(proj_dir):
        print(f"  ✅ 项目目录存在: {proj_dir}")
        ok_count += 1
    else:
        print(f"  ❌ 项目目录不存在: {proj_dir}")
        err_count += 1

    # 核心模块
    core_modules = [
        ("process_calculator", "工艺计算"),
        ("diagnostic_tree", "故障诊断"),
        ("server", "桌面面板"),
    ]
    for mod, desc in core_modules:
        try:
            __import__(mod)
            print(f"  ✅ {desc} ({mod}.py) 正常")
            ok_count += 1
        except Exception as e:
            print(f"  ❌ {desc} ({mod}.py) 有问题: {e}")
            err_count += 1

    # 可选依赖
    optional = [
        ("ezdxf", "DXF出图", "pip install ezdxf"),
        ("jieba", "知识库中文搜索", "pip install jieba"),
    ]
    for mod, desc, fix in optional:
        try:
            __import__(mod)
            print(f"  ✅ {desc} 已安装")
            ok_count += 1
        except ImportError:
            print(f"  ⚠️ {desc} 没装 ——> {fix}")
            warn_count += 1

    # GLM-4V API
    glm_key = os.environ.get("GLM_API_KEY")
    if glm_key:
        # 实际测试API连通性
        try:
            import urllib.request, json
            payload = json.dumps({"model":"glm-4v","messages":[{"role":"user","content":"OK"}],"max_tokens":5}).encode()
            req = urllib.request.Request("https://open.bigmodel.cn/api/paas/v4/chat/completions",
                data=payload, headers={"Authorization":f"Bearer {glm_key}","Content-Type":"application/json"})
            with urllib.request.urlopen(req, timeout=10) as r:
                pass
            print(f"  ✅ 图片识别 (GLM-4V) API连通正常")
            ok_count += 1
        except Exception as e:
            print(f"  ⚠️ 图片识别 API不通: {e}")
            warn_count += 1
    else:
        print(f"  ⚠️ 图片识别没配密钥，拍照读图功能不可用")
        warn_count += 1

    # 输出目录
    out_dir = os.path.join(proj_dir, "output")
    if os.path.isdir(out_dir):
        print(f"  ✅ 输出目录存在")
        ok_count += 1
    else:
        print(f"  ⚠️ 输出目录不存在，会自动创建")
        warn_count += 1

    print()
    print("=" * 50)
    print(f"  结果: {ok_count}项正常, {warn_count}项提醒, {err_count}项有问题")
    if err_count == 0 and warn_count == 0:
        print("  🎉 一切就绪！双击 START.bat 开始用吧")
    elif err_count == 0:
        print("  👍 核心功能正常，有些可选功能没装但没关系")
    else:
        print("  ⚠️ 有东西不正常，看看上面的红叉提示")
    print("=" * 50)


if __name__ == "__main__":
    check()
