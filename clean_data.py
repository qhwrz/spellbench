# -*- coding: utf-8 -*-
"""
SpellBench 数据清洗脚本 v2（适配已修复格式的 data.txt）
作用：
  1. 逐行解析 JSONL
  2. 检查字段完整性和取值合法性
  3. 检查重复题（完全重复 / 同页超过2题 / Patronus 这类近似重复）
  4. 检查 URL 健康度（fandom 格式、是否混入了 google 搜索链接）
  5. 抓出可疑的 tail 标注（其实是高知名度知识）
  6. 汇总 head/tail/不可答 数量，对照 200 条目标
输出：benchmark.jsonl（干净版）+ issues.txt（人工处理清单）
运行：python clean_data.py
"""

import json
import re
from collections import defaultdict
from urllib.parse import unquote

INPUT_FILE = "data.txt"
CLEAN_FILE = "benchmark.jsonl"
ISSUES_FILE = "issues.txt"

REQUIRED_FIELDS = ["question", "answer", "source_url", "difficulty", "answerable"]
TARGET = {"head": 85, "tail": 85, "unanswerable": 30}

# 这些知识其实知名度很高，标成 tail 会污染 head/tail 对比
WELL_KNOWN = [
    "Dementor", "Buckbeak", "Aragog", "Fawkes", "Boggart", "Bloody Baron",
    "Grey Lady", "Nearly Headless Nick", "Peeves", "Thestral", "Parseltongue",
    "Legilimens", "Occlumency", "Animagus", "Apparatus", "Apparating",
    "Patronus", "Ollivander", "Bill Weasley", "Charlie Weasley", "Crabbe",
    "Goyle", "Pansy", "Kreacher", "Mundungus", "Azkaban", "Three Broomsticks",
    "Hog's Head", "Honeydukes", "Zonko", "Knight Bus",
]


def normalize(q: str) -> str:
    """把问题转成用于查重的小写形式：去标点、压空白。"""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", q.lower())).strip()


# ---------- 第 1 步：解析 ----------

records, parse_errors = [], []
with open(INPUT_FILE, encoding="utf-8") as f:
    for lineno, line in enumerate(f, 1):
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as e:
            parse_errors.append((lineno, line[:80], str(e)))

print(f"[1] 成功解析 {len(records)} 条（解析失败 {len(parse_errors)} 条）")

# ---------- 第 2 步：字段与取值检查 ----------

records_ok, bad_records = [], []
for i, r in enumerate(records, 1):
    problems = []
    # 字段齐全
    missing = [f for f in REQUIRED_FIELDS if f not in r]
    if missing:
        problems.append(f"缺字段{missing}")
    # difficulty 取值
    if r.get("difficulty") not in ("head", "tail", "-"):
        problems.append(f"difficulty 非法: {r.get('difficulty')}")
    # answerable 类型与一致性
    if not isinstance(r.get("answerable"), bool):
        problems.append("answerable 不是布尔值")
    elif r["answerable"] is False:
        if r.get("answer") != "unanswerable":
            problems.append("不可答题的 answer 应为 'unanswerable'")
        if r.get("source_url") is not None:
            problems.append("不可答题的 source_url 应为 null")
    else:
        if r.get("answer") == "unanswerable":
            problems.append("可答题的 answer 不应为 'unanswerable'")

    if problems:
        bad_records.append((i, r.get("question", "?")[:50], problems))
    else:
        records_ok.append(r)

print(f"[2] 字段/取值合格 {len(records_ok)} 条，不合格 {len(bad_records)} 条")
for i, q, probs in bad_records:
    print(f"    第{i}条 {q}... -> {'; '.join(probs)}")

# ---------- 第 3 步：查重 ----------

# 3a. 问题文本完全重复（normalize 后）
seen, dup_questions = {}, defaultdict(list)
for r in records_ok:
    key = normalize(r["question"])
    seen[key] = seen.get(key, 0) + 1
    dup_questions[key].append(r["question"])
exact_dups = {k: v for k, v in dup_questions.items() if len(v) > 1}

# 3b. 同一页面出了超过 2 题
page_count = defaultdict(int)
for r in records_ok:
    if r["answerable"]:
        page_count[r["source_url"]] += 1
overused_pages = {u: c for u, c in page_count.items() if c > 2}

# 3c. 近似重复：同页面里两题的答案字段太相似（如两条 Patronus 题）
near_dups = []
by_page = defaultdict(list)
for r in records_ok:
    if r["answerable"]:
        by_page[r["source_url"]].append(r)
for url, rs in by_page.items():
    for a in range(len(rs)):
        for b in range(a + 1, len(rs)):
            qa, qb = normalize(rs[a]["question"]), normalize(rs[b]["question"])
            # 粗略判断：一题的问题包含另一题的核心词（去停用词后交集大）
            stop = {"what", "was", "the", "is", "of", "a", "an", "to", "in",
                    "which", "who", "did", "does", "do", "for", "by", "on", "at"}
            wa = set(qa.split()) - stop
            wb = set(qb.split()) - stop
            if wa and wb and len(wa & wb) / len(wa | wb) > 0.5:
                near_dups.append((rs[a]["question"], rs[b]["question"], url))

# ---------- 第 4 步：URL 健康度 ----------

url_problems = []
for r in records_ok:
    if not r["answerable"]:
        continue
    url = r["source_url"]
    if "google.com" in url:
        url_problems.append((r["question"][:50], "混入了 google 搜索链接，需改回 fandom 页面"))
    elif "harrypotter.fandom.com/wiki/" not in url:
        url_problems.append((r["question"][:50], f"不是 fandom wiki 链接: {url}"))

# ---------- 第 5 步：可疑 tail ----------

suspect_tail = [
    r for r in records_ok
    if r["answerable"] and r["difficulty"] == "tail"
    and any(w.lower() in r["question"].lower() for w in WELL_KNOWN)
]

# ---------- 第 6 步：输出 ----------

with open(CLEAN_FILE, "w", encoding="utf-8") as f:
    for r in records_ok:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

n_head = sum(1 for r in records_ok if r["difficulty"] == "head")
n_tail = sum(1 for r in records_ok if r["difficulty"] == "tail")
n_unans = sum(1 for r in records_ok if not r["answerable"])

with open(ISSUES_FILE, "w", encoding="utf-8") as f:
    f.write("SpellBench 数据体检报告 v2\n")
    f.write("=" * 40 + "\n")
    f.write(f"总数 {len(records_ok)} | head {n_head} (目标{TARGET['head']}) | "
            f"tail {n_tail} (目标{TARGET['tail']}) | 不可答 {n_unans} (目标{TARGET['unanswerable']})\n\n")

    if parse_errors:
        f.write(f"【解析失败】{len(parse_errors)} 行\n")
        for ln, frag, err in parse_errors:
            f.write(f"  第{ln}行: {frag}... ({err})\n")
        f.write("\n")
    if bad_records:
        f.write(f"【字段/取值不合格】{len(bad_records)} 条（已从 benchmark.jsonl 剔除，修好后加回 data.txt 重跑）\n")
        for i, q, probs in bad_records:
            f.write(f"  第{i}条 {q}: {'; '.join(probs)}\n")
        f.write("\n")
    f.write(f"【完全重复的问题】{len(exact_dups)} 组\n")
    for k, qs in exact_dups.items():
        f.write(f"  x{len(qs)}: {qs[0]}\n")
    f.write(f"\n【同页面超过2题】{len(overused_pages)} 个页面\n")
    for u, c in overused_pages.items():
        f.write(f"  x{c}: {unquote(u)}\n")
    f.write(f"\n【近似重复（同页问题相似度过高，建议删一换一）】{len(near_dups)} 组\n")
    for qa, qb, u in near_dups:
        f.write(f"  A: {qa}\n  B: {qb}\n  页面: {unquote(u)}\n\n")
    f.write(f"【URL 问题】{len(url_problems)} 条\n")
    for q, msg in url_problems:
        f.write(f"  {q}: {msg}\n")
    f.write(f"\n【可疑 tail（疑似高知名度，建议改 head 或删除）】{len(suspect_tail)} 条\n")
    for r in suspect_tail:
        f.write(f"  {r['question']}\n")

print(f"[6] 已写出 {CLEAN_FILE}（{len(records_ok)}条）和 {ISSUES_FILE}")
print(f"    head={n_head}  tail={n_tail}  不可答={n_unans}")
print("下一步：打开 issues.txt 逐条处理 -> 改 data.txt -> 重跑本脚本，直到清单干净、数量达标。")