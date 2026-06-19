"""
创建桌面快捷方式 v1.0
=====================
在桌面创建 "📸丢照片到这里" 快捷方式，指向 incoming 文件夹。
"""
import os
import pythoncom
from win32com.client import Dispatch

def create_shortcut():
    desktop = os.path.join(os.environ["USERPROFILE"], "Desktop")
    target = r"D:\cold_heading_die\incoming"
    shortcut_path = os.path.join(desktop, "📸丢照片到这里.lnk")

    shell = Dispatch('WScript.Shell')
    shortcut = shell.CreateShortCut(shortcut_path)
    shortcut.Targetpath = target
    shortcut.WorkingDirectory = target
    shortcut.Description = "冷镦照片放这里，自动识别处理"
    shortcut.IconLocation = r"%SystemRoot%\System32\imageres.dll,67"  # 照片图标
    shortcut.save()

    print(f"✅ 桌面快捷方式已创建: {shortcut_path}")
    print(f"   爸爸双击这个图标 → 打开文件夹 → 照片拖进去就行")
    return shortcut_path

if __name__ == "__main__":
    try:
        create_shortcut()
    except ImportError:
        print("⚠️ 需要安装 pywin32: pip install pywin32")
        print("   或者手动创建快捷方式：")
        print(f"   右键桌面 → 新建快捷方式 → 输入 D:\\cold_heading_die\\incoming")
    except Exception as e:
        print(f"创建快捷方式失败: {e}")
        print("可以手动创建：桌面右键 → 新建 → 快捷方式 → 输入 D:\\cold_heading_die\\incoming")
