"""
图片分析模块 v2.0
==================
使用 GLM-4.5V 视觉模型分析冷镦相关图片：

  analyze_drawing() — 读图纸照片 → 提取尺寸参数
  analyze_defect()  — 拍缺陷产品 → 识别缺陷类型+严重程度
  analyze_mold()    — 拍模具 → 评估磨损状态
  analyze_screen()  — 拍机器屏幕 → 读错误码/参数

v2.0 新增:
  - JSON 解析失败时的正则回退
  - 低置信度时的人工确认提示
  - 重试机制

所有函数返回结构化 dict，可直接填入计算器或诊断树。

依赖: GLM_API_KEY 环境变量（已在 settings.json 配置）
"""

import os
import json
import re
import base64
import urllib.request
import urllib.error
import socket
from datetime import datetime


# ============================================================
# 配置
# ============================================================
GLM_API_URL = "https://open.bigmodel.cn/api/paas/v4/chat/completions"
GLM_MODEL = "glm-4v"         # 视觉模型（支持图片输入）
GLM_MODEL_FAST = "glm-4v"     # 同上
# 注意: 智谱视觉模型OCR精度有限,DeepSeek网页版读图更准但无API
# 关键图纸数据建议人工验证,不要完全依赖模型读取
MAX_TOKENS = 4096
TIMEOUT = 90          # 90秒够用(实测9-12s)
MAX_RETRIES = 2
MAX_IMAGE_PX = 1024   # 1024px实测105KB, 9.5s — 2048过大且慢
MIN_CONTENT_LEN = 5   # 回复少于5字符视为失败

try:
    from PIL import Image, ImageEnhance, ImageOps
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


def preprocess_image(image_path):
    """
    图片预处理：缩放 + 旋转矫正 + 对比度增强。
    返回处理后的临时文件路径（或原图如果PIL不可用）。
    """
    if not HAS_PIL:
        return image_path

    import tempfile
    try:
        img = Image.open(image_path)

        # 1. EXIF 旋转矫正
        img = ImageOps.exif_transpose(img)

        # 2. 转 RGB（处理 RGBA/P/CMYK）
        if img.mode in ('RGBA', 'P'):
            img = img.convert('RGB')
        elif img.mode == 'CMYK':
            img = img.convert('RGB')

        # 3. 缩放到长边 MAX_IMAGE_PX
        w, h = img.size
        if max(w, h) > MAX_IMAGE_PX:
            ratio = MAX_IMAGE_PX / max(w, h)
            img = img.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)

        # 4. 对比度增强（图纸类照片尤其有效）
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(1.3)

        # 5. 锐化
        enhancer = ImageEnhance.Sharpness(img)
        img = enhancer.enhance(1.2)

        # 保存到临时文件
        tmp = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False)
        img.save(tmp.name, 'JPEG', quality=85)
        return tmp.name

    except Exception as e:
        print(f"  ⚠️ 图片预处理失败，用原图: {e}")
        return image_path


def _call_glm(image_path: str, prompt: str, max_tokens: int = MAX_TOKENS) -> str:
    """调用 GLM-4.5V，支持图片预处理 + 指数退避重试"""
    import time as _time
    api_key = os.environ.get("GLM_API_KEY")
    if not api_key:
        raise RuntimeError("GLM_API_KEY not found in environment")

    # 图片预处理（缩放/旋转/增强）
    proc_path = preprocess_image(image_path)
    try:
        with open(proc_path, "rb") as f:
            img_data = base64.b64encode(f.read()).decode()
    finally:
        # 清理临时文件
        if proc_path != image_path and os.path.exists(proc_path):
            try:
                os.unlink(proc_path)
            except Exception:
                pass

    ext = os.path.splitext(image_path)[1].lower()
    mime_map = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".png": "image/png", ".bmp": "image/bmp", ".webp": "image/webp"}
    mime_type = mime_map.get(ext, "image/jpeg")

    payload = {
        "model": GLM_MODEL,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {
                    "url": f"data:{mime_type};base64,{img_data}"
                }},
                {"type": "text", "text": prompt},
            ]
        }],
        "max_tokens": max_tokens,
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    last_error = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            data = json.dumps(payload).encode('utf-8')
            req = urllib.request.Request(GLM_API_URL, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                code = resp.getcode()
                body = resp.read().decode()
                if code == 429:
                    raise urllib.error.HTTPError(GLM_API_URL, 429, "Rate limited", resp.headers, None)
                result = json.loads(body)
            content = result["choices"][0]["message"]["content"]
            # 空响应检测
            if not content or len(content.strip()) < MIN_CONTENT_LEN:
                raise RuntimeError(f"模型返回空内容(finish={result['choices'][0].get('finish_reason','?')})")
            return content

        except urllib.error.HTTPError as e:
            last_error = e
            if attempt < MAX_RETRIES and e.code in (429, 500, 502, 503, 504):
                delay = 2 ** attempt  # 1s → 2s → 4s
                print(f"  ⚠️ HTTP {e.code}，{delay}秒后重试 ({attempt+1}/{MAX_RETRIES})")
                _time.sleep(delay)
                continue
            break

        except (urllib.error.URLError, socket.timeout) as e:
            last_error = e
            if attempt < MAX_RETRIES:
                delay = 2 ** attempt
                print(f"  ⚠️ 网络错误，{delay}秒后重试 ({attempt+1}/{MAX_RETRIES}): {e}")
                _time.sleep(delay)
                continue
            break

        except json.JSONDecodeError as e:
            # JSON解析失败通常不是重试能解决的
            last_error = e
            break

    raise RuntimeError(f"GLM调用失败（{attempt+1}次尝试）: {last_error}")


# ============================================================
# JSON 解析增强 — typo容错 + 字段清洗
# ============================================================
def _strip_units(val):
    """从数值字符串中剥离单位后缀（mm/cm/°等）"""
    import re as _re
    if isinstance(val, str):
        cleaned = _re.sub(r'\s*(mm|cm|m|°|deg|度|毫米|厘米|米)\s*$', '', val.strip(), flags=_re.IGNORECASE)
        try:
            return float(cleaned) if '.' in cleaned else int(cleaned)
        except ValueError:
            return val
    return val


def _safe_parse_json(raw: str, defaults: dict = None) -> dict:
    """
    从 GLM 输出中提取 JSON，支持失败时的正则回退。

    参数:
        raw: GLM 原始回复
        defaults: 默认值字典（用于回退提取）

    返回:
        {"success": bool, "data": dict, "raw_text": str, "parse_method": "json"|"regex"|"failed"}
    """
    result = {"raw_text": raw, "parse_method": "json"}
    data = {}

    # 方法1: 直接 JSON 解析
    json_start = raw.find('{')
    json_end = raw.rfind('}') + 1
    if json_start >= 0 and json_end > json_start:
        json_str = raw[json_start:json_end]
        try:
            data = json.loads(json_str)
            # 清洗单位后缀
            data = {k: _strip_units(v) for k, v in data.items()}
            result["data"] = data
            result["success"] = True
            return result
        except json.JSONDecodeError:
            try:
                fixed = _fix_json(json_str)
                data = json.loads(fixed)
                data = {k: _strip_units(v) for k, v in data.items()}
                result["data"] = data
                result["success"] = True
                result["parse_method"] = "json_fixed"
                return result
            except json.JSONDecodeError:
                pass

    # 方法2: 正则回退 — 从文本中提取 key: value 对
    if defaults:
        result["parse_method"] = "regex"
        data = {}
        for key, default_val in defaults.items():
            # 尝试匹配 "key": value 或 "key"： value 或 key: value
            patterns = [
                rf'["\']?{key}["\']?\s*[:：]\s*["\']?([^"\'，,\n}}]+)["\']?',
                rf'{key}\s*[:：]\s*([^，,\n]+)',
            ]
            found = None
            for pat in patterns:
                m = re.search(pat, raw, re.IGNORECASE)
                if m:
                    found = m.group(1).strip().strip('"\'')
                    break

            if found:
                # 去单位后缀再转类型
                if isinstance(default_val, (int, float)):
                    # strip 单位: mm, cm, °, MM 等
                    cleaned = re.sub(r'\s*(mm|cm|m|°|deg|度|毫米|厘米|米)\s*$', '', found.strip(), flags=re.IGNORECASE)
                    try:
                        data[key] = float(cleaned) if '.' in cleaned else int(cleaned)
                    except ValueError:
                        data[key] = found
                elif isinstance(default_val, list):
                    data[key] = [x.strip() for x in found.split('、') if x.strip()]
                elif isinstance(default_val, bool):
                    data[key] = found.lower() in ('true', 'yes', '是', '1')
                else:
                    data[key] = found
            else:
                data[key] = default_val

        # 最终清洗
        data = {k: _strip_units(v) for k, v in data.items()}
        result["data"] = data
        result["success"] = True
        return result

    # 方法3: 完全失败
    result["success"] = False
    result["data"] = {}
    result["parse_method"] = "failed"
    return result


def _fix_json(json_str: str) -> str:
    """修复 GLM 输出中常见的 JSON 格式问题"""
    # 1. 移除尾随逗号
    json_str = re.sub(r',\s*}', '}', json_str)
    json_str = re.sub(r',\s*]', ']', json_str)
    # 2. 修复单引号
    # 3. 修复缺少引号的键
    json_str = re.sub(r'(\s+)([a-zA-Z_]\w*)\s*:', r'\1"\2":', json_str)
    # 4. 修复中文冒号
    json_str = json_str.replace('：', ':')
    # 5. 修复省略号 ... → null
    json_str = re.sub(r'\.{3,}', 'null', json_str)
    return json_str


def _needs_human_confirm(data: dict) -> bool:
    """检查是否需要人工确认"""
    confidence = data.get("confidence", "high")
    if isinstance(confidence, str) and confidence.lower() in ("low", "低"):
        return True
    if not data.get("success", True):
        return True
    # 所有关键字段都是 null → 需要确认
    key_fields = [v for k, v in data.items()
                  if k in ("S", "H", "hole", "defect_type", "wear_level")]
    if key_fields and all(v is None or v == "" for v in key_fields):
        return True
    return False


def _format_confirm_message(data: dict, analysis_type: str) -> str:
    """生成人工确认的提示消息"""
    msgs = {
        "drawing": f"照片读出来的尺寸是：S={data.get('S','?')}mm、H={data.get('H','?')}mm、孔φ={data.get('hole','?')}mm。",
        "defect": f"照片看到的缺陷是：{data.get('defect_type','?')}，{data.get('severity','?')}，在{data.get('location','?')}。",
        "mold": f"照片看到的模具状态：{data.get('wear_level','?')}，{data.get('recommendation','?')}。",
        "screen": f"屏幕读到：{json.dumps(data.get('readings',{}), ensure_ascii=False)}",
    }
    base = msgs.get(analysis_type, str(data))
    return f"{base}\n\n爸爸，你看这个对不对？"



# ============================================================
# 场景 1: 读图纸 → 提取尺寸参数
# ============================================================
def analyze_drawing(image_path: str) -> dict:
    """
    分析产品图纸照片，提取冷镦工艺所需的关键尺寸。

    返回:
    {
        "success": True/False,
        "product_type": "六角螺母" | "法兰螺母" | "螺栓" | ...,
        "S": 对边(mm) 或 None,
        "H": 高度(mm) 或 None,
        "hole": 通孔直径(mm) 或 None,
        "cbore": 沉孔直径(mm) 或 None (如果没有则为None),
        "cbore_depth": 沉孔深度(mm) 或 None,
        "material": "材料牌号" 或 None,
        "other_dims": "其他标注的文字描述",
        "raw_text": "GLM原始回复",
        "confidence": "high" | "medium" | "low",
    }
    """
    prompt = """你是冷镦工艺工程师。看这张冷镦件图纸（可能是GB工序图），提取参数。

图纸结构：冷镦工序图通常上部是俯视图区（六角形），下部是侧视图/剖视图区。

找尺寸的方法：
1. 先在标题栏或图框角落找"尺寸表"或汇总表
2. 俯视图中六角形旁边最近的那个数字通常就是 S（对边）
3. 侧视图中标注的高度就是 H
4. 侧视图中贯穿的圆孔直径就是 hole（通孔）
5. 如果有台阶孔，大孔是 cbore（沉孔），深度是 cbore_depth
6. S 的标注可能写成 "S=18.90"、"对边18.90"、"18.90"、"S18.9"

需要提取：
- 产品类型（六角螺母/法兰螺母/螺栓/圆形件/其他）
- 对边 S (mm) — 六角形旁的数字
- 高度 H (mm) — 侧视图高度标注
- 通孔直径 hole (mm)
- 沉孔直径 cbore (mm) — 没有就 null
- 沉孔深度 cbore_depth (mm) — 没有就 null
- 材料牌号
- 其他标注文字

只回复 JSON，不要加解释：
{"product_type":"","S":数字或null,"H":数字或null,"hole":数字或null,"cbore":数字或null,"cbore_depth":数字或null,"material":"","other_dims":"","confidence":"high/medium/low"}

如果某个尺寸不确定，confidence写low，该尺寸填null，不要猜。"""

    raw = _call_glm(image_path, prompt, max_tokens=2048)
    defaults = {"product_type": "", "S": None, "H": None, "hole": None,
                "cbore": None, "cbore_depth": None, "material": "",
                "other_dims": "", "confidence": "medium"}
    parsed = _safe_parse_json(raw, defaults)
    data = parsed["data"]
    data["success"] = parsed["success"]
    data["raw_text"] = raw
    data["parse_method"] = parsed.get("parse_method", "json")
    data["needs_confirm"] = _needs_human_confirm(data)
    if data["needs_confirm"]:
        data["confirm_message"] = _format_confirm_message(data, "drawing")
    return data


# ============================================================
# 场景 2: 拍缺陷产品 → 识别问题
# ============================================================
def analyze_defect(image_path: str) -> dict:
    """
    分析缺陷产品照片，识别缺陷类型、严重程度、可能原因。

    返回:
    {
        "success": True/False,
        "defect_type": "折叠" | "裂纹" | "壁厚不均" | "头偏" | "充不满" | "拉伤" | "六方不清" | "其他",
        "severity": "轻度" | "中度" | "严重",
        "location": "缺陷位置描述",
        "description": "缺陷外观描述",
        "likely_causes": ["原因1", "原因2"],
        "suggested_actions": ["对策1", "对策2"],
        "raw_text": "GLM原始回复",
    }
    """
    prompt = """你是一个冷镦质量检测专家。请分析这张冷镦产品照片中的缺陷。

请判断缺陷类型（选一项）：
- 折叠（fold）：表面有皮、夹层，像千层饼
- 裂纹（crack）：开裂，纵向/横向/环形/微裂纹
- 壁厚不均（eccentric）：内孔和外圆不同心
- 头偏（head deviation）：头部歪斜、不对称
- 充不满（underfill）：六角不饱满、缺肉
- 拉伤（scratch）：表面有划痕、沟槽
- 六方不清（blurred hex）：棱线模糊

请同时判断：
- 严重程度
- 缺陷位置
- 最可能的2个原因
- 最紧急的2个处理建议

请严格按 JSON 格式回复：
{
  "defect_type": "",
  "severity": "轻度/中度/严重",
  "location": "",
  "description": "",
  "likely_causes": ["", ""],
  "suggested_actions": ["", ""]
}"""

    raw = _call_glm(image_path, prompt, max_tokens=2048)
    parsed = _safe_parse_json(raw, {"mold_type": "", "wear_level": "中度磨损",
                                     "wear_location": "", "issues": [],
                                     "recommendation": "建议更换", "estimated_remaining_life": ""})
    data = parsed["data"]
    data["success"] = parsed["success"]
    data["raw_text"] = raw
    data["parse_method"] = parsed.get("parse_method", "json")
    data["needs_confirm"] = _needs_human_confirm(data)
    if data["needs_confirm"]:
        data["confirm_message"] = _format_confirm_message(data, "mold")
    return data


# ============================================================
# 场景 3: 拍模具 → 评估磨损
# ============================================================
def analyze_mold(image_path: str) -> dict:
    """
    分析模具照片，评估磨损状态。

    返回:
    {
        "success": True/False,
        "mold_type": "凹模" | "冲头" | "冲棒" | ...,
        "wear_level": "正常" | "轻微磨损" | "中度磨损" | "严重磨损" | "已报废",
        "wear_location": "磨损位置描述",
        "issues": ["问题1", "问题2"],
        "recommendation": "继续使用" | "可继续但需关注" | "建议更换" | "必须立即更换",
        "estimated_remaining_life": "约X件",
        "raw_text": "GLM原始回复",
    }
    """
    prompt = """你是冷镦模具专家。评估这张模具照片的磨损状态。

正常的冷镦模具特征：工作表面光滑如镜（Ra<0.2μm），刃口锋利无崩口，型腔无裂纹，颜色均匀银灰。

异常特征对照：
- 划痕/沟槽 → 表面磨损
- 棱角变圆/崩缺 → 刃口磨损
- 发蓝/发紫 → 过热（冷却不足）
- 发黄/发黑 → 润滑不足或碳化
- 表面剥落 → 涂层失效或疲劳
- 裂纹 → 即将报废，立即换

请判断并严格按JSON回复：
{"mold_type":"凹模/冲头/冲棒/剪模","wear_level":"正常/轻微磨损/中度磨损/严重磨损/已报废","wear_location":"","issues":[],"recommendation":"继续使用/可继续但需关注/建议更换/必须立即更换","estimated_remaining_life":"约X万件"}"""

    raw = _call_glm(image_path, prompt, max_tokens=2048)
    parsed = _safe_parse_json(raw, {"defect_type": "", "severity": "中度",
                                     "location": "", "description": "",
                                     "likely_causes": [], "suggested_actions": []})
    data = parsed["data"]
    data["success"] = parsed["success"]
    data["raw_text"] = raw
    data["parse_method"] = parsed.get("parse_method", "json")
    data["needs_confirm"] = _needs_human_confirm(data)
    if data["needs_confirm"]:
        data["confirm_message"] = _format_confirm_message(data, "defect")
    return data


# ============================================================
# 场景 3: 拍模具 → 读取参数/错误码
# ============================================================
def analyze_screen(image_path: str) -> dict:
    """
    分析机器屏幕照片，读取显示参数或错误代码。

    返回:
    {
        "success": True/False,
        "screen_type": "参数屏" | "报警屏" | "变频器" | ...,
        "readings": {"参数名": "数值", ...},
        "error_codes": ["E001", ...] 或 [],
        "raw_text": "GLM原始回复",
    }
    """
    prompt = """读这张机器屏幕照片。屏幕可能是LCD点阵屏、7段数码管、或触摸屏。

逐行从左到右读取所有文字和数字：
- 有参数名+数值的 → 记录到 readings
- 有错误代码（如E001/ALARM/ERR）→ 记录到 error_codes
- 有状态指示（运行/停止/报警）→ 记录到 status

严格按JSON回复（不要加解释）：
{"screen_type":"参数屏/报警屏/状态屏","readings":{"参数名":"数值"},"error_codes":[],"status":""}"""

    raw = _call_glm(image_path, prompt, max_tokens=2048)
    parsed = _safe_parse_json(raw, {"screen_type": "", "readings": {},
                                     "error_codes": [], "status": ""})
    data = parsed["data"]
    data["success"] = parsed["success"]
    data["raw_text"] = raw
    data["parse_method"] = parsed.get("parse_method", "json")
    data["needs_confirm"] = _needs_human_confirm(data)
    if data["needs_confirm"]:
        data["confirm_message"] = _format_confirm_message(data, "screen")
    return data


# ============================================================
# 保存分析结果
# ============================================================
def save_analysis(result: dict, image_path: str, analysis_type: str) -> str:
    """保存分析结果到 output 目录"""
    out_dir = r"D:\cold_heading_die\output\image_analysis"
    os.makedirs(out_dir, exist_ok=True)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    basename = os.path.splitext(os.path.basename(image_path))[0]
    out_path = os.path.join(out_dir, f"{analysis_type}_{basename}_{timestamp}.json")

    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    return out_path


# ============================================================
# 命令行测试
# ============================================================
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("用法:")
        print("  python image_analyzer.py drawing <图片路径>    — 读图纸参数")
        print("  python image_analyzer.py defect <图片路径>     — 识别产品缺陷")
        print("  python image_analyzer.py mold <图片路径>       — 评估模具磨损")
        print("  python image_analyzer.py screen <图片路径>     — 读机器屏幕")
        sys.exit(0)

    mode = sys.argv[1]
    path = sys.argv[2]

    if not os.path.exists(path):
        print(f"[ERROR] File not found: {path}")
        sys.exit(1)

    analyzers = {
        "drawing": analyze_drawing,
        "defect": analyze_defect,
        "mold": analyze_mold,
        "screen": analyze_screen,
    }

    if mode not in analyzers:
        print(f"[ERROR] Unknown mode: {mode}")
        sys.exit(1)

    print(f"Analyzing {mode}: {path}")
    print(f"Image size: {os.path.getsize(path):,} bytes")
    print("Sending to GLM-4.5V...")

    result = analyzers[mode](path)

    if result.get("success"):
        print(f"\n[OK] Analysis complete!")
        # 打印关键结果（排除raw_text）
        for k, v in result.items():
            if k not in ("raw_text", "success"):
                print(f"  {k}: {v}")
    else:
        print(f"\n[WARNING] Analysis may be incomplete")
        print(f"  Raw: {result.get('raw_text', '')[:200]}...")

    saved = save_analysis(result, path, mode)
    print(f"\nResult saved: {saved}")
