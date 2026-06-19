"""开机自启安装"""
import os, shutil

startup = os.path.join(os.environ["APPDATA"],
    r"Microsoft\Windows\Start Menu\Programs\Startup")
bat_src = r"D:\cold_heading_die\START.bat"
bat_dst = os.path.join(startup, "冷镦助手.lnk")

# 创建快捷方式
try:
    from win32com.client import Dispatch
    shell = Dispatch('WScript.Shell')
    shortcut = shell.CreateShortCut(bat_dst)
    shortcut.Targetpath = bat_src
    shortcut.WorkingDirectory = r"D:\cold_heading_die"
    shortcut.Description = "冷镦成型机助手 — 开机自动启动"
    shortcut.WindowStyle = 7  # 最小化
    shortcut.save()
    print(f"✅ 已设开机自启: {bat_dst}")
except ImportError:
    # 无 pywin32 时直接复制 bat
    shutil.copy(bat_src, os.path.join(startup, "冷镦助手.bat"))
    print(f"✅ 已设开机自启(备用方式): {startup}")

print("下次开机自动启动面板+照片处理器")
