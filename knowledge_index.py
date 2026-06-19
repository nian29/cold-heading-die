"""
冷镦知识检索引擎 v1.0
=====================
纯 Python 全文搜索，支持中文分词（jieba）。
无需额外服务，即开即用。

用法:
  python knowledge_index.py "裂纹 模具"    → 搜索
  python knowledge_index.py --list          → 列出所有文件
  python knowledge_index.py --rebuild       → 重建索引
"""

import os
import re
import json
import glob
from datetime import datetime

KNOWLEDGE_DIR = r"D:\cold_heading_die\knowledge"
INDEX_FILE = r"D:\cold_heading_die\knowledge\.search_index.json"

# 尝试导入 jieba 分词
try:
    import jieba
    HAS_JIEBA = True
except ImportError:
    HAS_JIEBA = False


def tokenize(text):
    """分词：中文用jieba，英文按空格"""
    if HAS_JIEBA:
        # jieba 分词 + 去停用词
        words = jieba.cut(text)
        stopwords = {'的', '了', '在', '是', '我', '有', '和', '就', '不', '人', '都', '一',
                     '一个', '上', '也', '很', '到', '说', '要', '去', '你', '会', '着',
                     '没有', '看', '好', '自己', '这', '他', '她', '它', '们', '那', '些',
                     '所', '为', '所以', '因为', '但是', '然而', '而且', '或者', '可以',
                     '这个', '那个', '如果', '虽然', '不过', '还是', '只是', '已经'}
        return [w for w in words if w.strip() and len(w.strip()) > 1 and w not in stopwords]
    else:
        # 退化：简单按字符切分
        words = re.findall(r'[一-鿿]{1,3}', text)
        eng_words = re.findall(r'[a-zA-Z0-9]+', text)
        return words + eng_words


def build_index():
    """扫描知识目录，建立倒排索引"""
    index = {
        "built": datetime.now().strftime('%Y-%m-%d %H:%M'),
        "files": {},
        "inverted": {},  # word → [(file, count), ...]
    }

    md_files = glob.glob(os.path.join(KNOWLEDGE_DIR, "**/*.md"), recursive=True)

    for fpath in md_files:
        rel_path = os.path.relpath(fpath, KNOWLEDGE_DIR)
        with open(fpath, 'r', encoding='utf-8') as f:
            text = f.read()

        # 提取标题（第一个 # 行）
        title = ""
        for line in text.split('\n'):
            if line.startswith('# '):
                title = line[2:].strip()
                break

        words = tokenize(text)
        word_count = {}

        for w in words:
            word_count[w] = word_count.get(w, 0) + 1

        index["files"][rel_path] = {
            "title": title,
            "total_words": len(words),
        }

        for w, count in word_count.items():
            if w not in index["inverted"]:
                index["inverted"][w] = []
            index["inverted"][w].append({"file": rel_path, "count": count})

    # 按频率排序
    for w in index["inverted"]:
        index["inverted"][w].sort(key=lambda x: x["count"], reverse=True)

    with open(INDEX_FILE, 'w', encoding='utf-8') as f:
        json.dump(index, f, ensure_ascii=False, indent=2)

    print(f"索引完成: {len(index['files'])} 个文件, {len(index['inverted'])} 个关键词")
    return index


def load_index():
    """加载索引（如果不存在则自动构建）"""
    if not os.path.exists(INDEX_FILE):
        return build_index()
    with open(INDEX_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)


def search(query, n_results=10):
    """
    搜索知识库。

    参数:
      query: 搜索关键词（空格分隔）
      n_results: 返回结果数

    返回: [(文件路径, 标题, 匹配度分数), ...]
    """
    index = load_index()
    keywords = tokenize(query)
    if not keywords:
        return []

    scores = {}
    for kw in keywords:
        matches = index["inverted"].get(kw, [])
        for m in matches:
            f = m["file"]
            scores[f] = scores.get(f, 0) + m["count"]

    # 按分数排序
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    results = []
    for f, score in ranked[:n_results]:
        info = index["files"].get(f, {})
        results.append((f, info.get("title", ""), score))

    return results


def print_results(results, query):
    """格式化输出搜索结果"""
    if not results:
        print(f"未找到与 \"{query}\" 相关的内容。")
        print("试试换个关键词，比如: 裂纹 材料 模具 工艺 润滑")
        return

    print(f"\n搜索: \"{query}\"")
    print(f"找到 {len(results)} 个相关文件:\n")

    for i, (f, title, score) in enumerate(results, 1):
        domain = f.split('/')[0] if '/' in f else ''
        print(f"  {i}. [{domain}] {title}")
        print(f"     文件: {f}  (匹配度: {score})")


def list_all():
    """列出所有知识文件"""
    index = load_index()
    print(f"知识库共 {len(index['files'])} 个文件:\n")

    by_domain = {}
    for f, info in index["files"].items():
        domain = f.split('/')[0] if '/' in f else '其他'
        by_domain.setdefault(domain, []).append((f, info["title"]))

    for domain in sorted(by_domain.keys()):
        print(f"  [{domain}]")
        for f, title in by_domain[domain]:
            fname = f.split('/')[-1].replace('.md', '')
            print(f"    - {title}")
        print()


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2 or sys.argv[1] == "--list":
        list_all()
    elif sys.argv[1] == "--rebuild":
        print("重建索引...")
        build_index()
    else:
        query = ' '.join(sys.argv[1:])
        if not HAS_JIEBA:
            print("💡 提示: 安装 jieba 分词可获得更好的中文搜索效果")
            print("   运行: pip install jieba\n")
        results = search(query)
        print_results(results, query)
