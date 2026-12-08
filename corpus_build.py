# -*- coding: utf-8 -*-
"""
SpellBench 任务4-第1步：构建 RAG 语料库
做什么：
  1. 从 benchmark.jsonl 收集所有出现过的 wiki 页面 URL（去重）
  2. 逐页调用 fandom 的 MediaWiki API 拿到页面内容（HTML）
  3. 用 BeautifulSoup 洗掉标签，只留正文段落文字
  4. 把每页切成 ~250词 的小段落（chunk），存成 corpus.jsonl
产出：corpus/corpus.jsonl（RAG 检索就是在这个文件里找相关段落）
运行：python corpus_build.py
"""

import json
import os
import re
import time
from urllib.parse import unquote, urlparse

import requests
from bs4 import BeautifulSoup

BENCHMARK_FILE = "benchmark.jsonl"
OUTPUT_DIR = "corpus"
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "corpus.jsonl")

API_URL = "https://harrypotter.fandom.com/api.php"
HEADERS = {"User-Agent": "SpellBench-course-project/1.0 (educational use)"}

MAX_WORDS_PER_CHUNK = 250   # 每个段落最多多少词
PAUSE_SECONDS = 0.5         # 每页之间的礼貌间隔，别把人家网站打挂
MAX_RETRIES = 3

# ---------- 第 1 步：收集 URL ----------

def collect_urls():
    """从 benchmark.jsonl 收集所有可答题的 source_url，去重。"""
    urls = set()
    with open(BENCHMARK_FILE, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if r["answerable"] and r["source_url"]:
                urls.add(r["source_url"])
    return sorted(urls)


def url_to_title(url):
    """从 URL 提取页面标题：.../wiki/Diagon_Alley -> Diagon_Alley"""
    return unquote(urlparse(url).path.split("/wiki/")[-1])

# ---------- 第 2、3 步：抓页面、洗内容 ----------

def fetch_page_text(title):
    """调 MediaWiki API 拿一页内容，返回清洗后的正文文本。失败返回 None。"""
    params = {
        "action": "parse",
        "page": title,
        "prop": "text",        # 返回解析好的 HTML（比 wikitext 好洗）
        "formatversion": "2",
        "format": "json",
        "redirects": "1",      # 页面被重命名过时自动跟随重定向
    }
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.get(API_URL, params=params, headers=HEADERS, timeout=20)
            data = resp.json()
            # API 可能返回 "missing"（页面不存在）
            if "error" in data:
                print(f"    ⚠️ API错误: {data['error'].get('code')}")
                return None
            html = data["parse"]["text"]
            return clean_html(html)
        except Exception as e:
            print(f"    第{attempt}次失败: {e}")
            time.sleep(2 * attempt)
    return None


def clean_html(html):
    """
    把 HTML 洗成纯文本。
    策略：丢掉 infobox（右侧信息卡）、目录、编辑链接、参考资料等噪声，
    只保留 <p>（段落）和 <h2/h3>（章节标题，保留它是因为能给段落提供上下文）。
    """
    soup = BeautifulSoup(html, "html.parser")

    # 这些容器是页面边角的噪声，整块移除
    for noise in soup.select(
        "table.infobox, table.navbox, div.toc, span.mw-editsection, "
        "ol.references, div.mw-references-wrap, table.wikitable, div.hatnote"
    ):
        noise.decompose()

    parts = []
    # 按文档顺序遍历标题和段落
    for tag in soup.find_all(["h2", "h3", "p"]):
        if tag.name in ("h2", "h3"):
            head = tag.get_text(" ", strip=True)
            # 跳过无意义的章节
            if head and head.lower() not in ("notes", "references", "external links",
                                             "appearances", "etymology", "behind the scenes",
                                             "see also", "gallery", "trivia"):
                parts.append(f"## {head}")
        else:
            text = tag.get_text(" ", strip=True)
            if len(text) > 40:          # 太短的段落多半是残渣
                parts.append(text)
    return "\n".join(parts)

# ---------- 第 4 步：切块 ----------

def chunk_page(text, title, url):
    """
    把一页文本切成 chunk。
    规则：按章节标题分段；段落积累到 ~250词 就切一个 chunk。
    每个 chunk 带上页面标题和所属章节，检索命中后模型能知道信息出处。
    """
    chunks = []
    current, current_words, section = [], 0, ""

    def flush():
        nonlocal current, current_words
        if current:
            header = f"[{title.replace('_', ' ')}" + (f" - {section}]" if section else "]")
            chunks.append({
                "url": url,
                "title": title,
                "section": section,
                "text": header + "\n" + " ".join(current),
            })
        current, current_words = [], 0

    for line in text.split("\n"):
        if line.startswith("## "):
            flush()                     # 遇到新章节，先把旧的存起来
            section = line[3:].strip()
        else:
            n_words = len(line.split())
            if current_words + n_words > MAX_WORDS_PER_CHUNK:
                flush()
            current.append(line)
            current_words += n_words
    flush()
    return chunks

# ---------- 主流程 ----------

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    urls = collect_urls()
    print(f"共需要抓取 {len(urls)} 个不同的 wiki 页面")

    # 断点续跑：已抓过的页面跳过（corpus.jsonl 里已有的 title）
    done_titles = set()
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    done_titles.add(json.loads(line)["title"])
        print(f"已有 {len(done_titles)} 页的语料，跳过它们")

    n_chunks, n_fail = 0, 0
    with open(OUTPUT_FILE, "a", encoding="utf-8") as out:
        for i, url in enumerate(urls, 1):
            title = url_to_title(url)
            if title in done_titles:
                continue
            print(f"[{i}/{len(urls)}] {title}")
            text = fetch_page_text(title)
            if text is None:
                n_fail += 1
                print(f"    ❌ 抓取失败，记录到 failed_pages.txt")
                with open("failed_pages.txt", "a", encoding="utf-8") as ef:
                    ef.write(f"{title}\t{url}\n")
                continue
            chunks = chunk_page(text, title, url)
            for c in chunks:
                out.write(json.dumps(c, ensure_ascii=False) + "\n")
            out.flush()
            n_chunks += len(chunks)
            print(f"    ✅ {len(chunks)} 个段落")
            time.sleep(PAUSE_SECONDS)

    print(f"\n完成！本次新增 {n_chunks} 个段落，失败 {n_fail} 页")
    print(f"语料库在 {OUTPUT_FILE}。下一步：build_index.py 把段落变成向量")

if __name__ == "__main__":
    main()