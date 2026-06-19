"""
微信推送通知 v1.0
==================
通过 PushPlus 发送微信通知（免费、无需注册公众号）。

支持场景:
  - 模具该换了
  - 今日产量达标
  - 维保该做了
  - 废品率超标

用法:
  python wechat_notify.py --token YOUR_TOKEN --title 模具提醒 --content "M20冲头还有1000件该换了"

首次使用:
  1. 打开 https://www.pushplus.plus/ 微信扫码注册
  2. 获取 token
  3. 设置: python wechat_notify.py --set-token YOUR_TOKEN
"""

import os
import json
import urllib.request
import urllib.error
from datetime import datetime

CONFIG_FILE = r"D:\cold_heading_die\output\notify_config.json"
PUSHPLUS_URL = "https://www.pushplus.plus/send"


def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_config(config):
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def set_token(token):
    config = load_config()
    config["pushplus_token"] = token
    save_config(config)
    return {"ok": True, "message": "Token 已保存"}


def send(title, content, template="html"):
    """
    发送微信通知。

    参数:
      title: 通知标题
      content: 通知内容（支持简单HTML）
      template: html | txt | json
    """
    config = load_config()
    token = os.environ.get("PUSHPLUS_TOKEN") or config.get("pushplus_token")

    if not token:
        return {"error": "未设置 PushPlus token。请先注册 pushplus.plus 获取token"}

    payload = json.dumps({
        "token": token,
        "title": title,
        "content": content,
        "template": template,
    }).encode('utf-8')

    try:
        req = urllib.request.Request(
            PUSHPLUS_URL,
            data=payload,
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read().decode())
        return {"ok": True, "code": result.get("code"), "msg": result.get("msg")}
    except Exception as e:
        return {"error": str(e)}


# ============================================================
# 预定义通知模板
# ============================================================
def notify_mold_replace(product, die_name, remaining_life):
    """模具即将到寿命提醒"""
    return send(
        f"🔧 模具提醒 — {product}",
        f"<p>{die_name} 预计还能打 <b>{remaining_life}</b> 件</p>"
        f"<p>建议提前备好新模具，避免停机</p>"
        f"<p style='color:#888;'>{datetime.now().strftime('%m-%d %H:%M')}</p>"
    )


def notify_daily_report(product, qty, scrap_rate):
    """每日产量报告"""
    status = "✅ 正常" if scrap_rate < 2 else f"⚠️ 废品率{scrap_rate}%偏高"
    return send(
        f"📊 今日产量 — {product}",
        f"<p>产量: <b>{qty:,}</b> 件</p>"
        f"<p>废品率: <b>{scrap_rate}%</b> {status}</p>"
        f"<p style='color:#888;'>{datetime.now().strftime('%m-%d %H:%M')}</p>"
    )


def notify_maintenance(item_name):
    """维保提醒"""
    return send(
        f"🛠️ 维保提醒 — {item_name}",
        f"<p><b>{item_name}</b> 该做了</p>"
        f"<p>请安排时间完成保养，确保设备正常运行</p>"
        f"<p style='color:#888;'>{datetime.now().strftime('%m-%d %H:%M')}</p>"
    )


def notify_scrap_alert(product, scrap_rate):
    """废品率超标告警"""
    return send(
        f"🚨 质量告警 — {product}",
        f"<p>废品率飙升至 <b style='color:red'>{scrap_rate}%</b></p>"
        f"<p>建议立即停机检查！</p>"
        f"<p style='color:#888;'>{datetime.now().strftime('%m-%d %H:%M')}</p>"
    )


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("微信推送通知")
        print("  设置token: python wechat_notify.py --set-token YOUR_TOKEN")
        print("  发送通知:  python wechat_notify.py --title 标题 --content 内容")
        print("  首次使用需要去 pushplus.plus 微信扫码获取token")

        # 检查状态
        config = load_config()
        if config.get("pushplus_token"):
            print(f"\n✅ Token 已配置: {config['pushplus_token'][:8]}...")
        else:
            print(f"\n⚠️ Token 未配置")
        sys.exit(0)

    kwargs = {}
    i = 1
    while i < len(sys.argv):
        if sys.argv[i].startswith('--'):
            key = sys.argv[i][2:]
            val = sys.argv[i+1] if i+1 < len(sys.argv) else ""
            kwargs[key] = val
            i += 2
        else:
            i += 1

    if "set-token" in kwargs:
        r = set_token(kwargs["set-token"])
        print(r["message"])
    elif "title" in kwargs:
        r = send(kwargs["title"], kwargs.get("content", ""))
        if "error" in r:
            print(f"❌ {r['error']}")
        else:
            print(f"✅ 已发送: {r.get('msg', 'OK')}")
    else:
        print("用法: --title 标题 --content 内容")
