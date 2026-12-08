# -*- coding: utf-8 -*-
"""
SpellBench: summarize judged results into the main results table.
输入：judged_closed_glm4flash-qwenjudge.jsonl
输出：打印英文统计表 + summary_closed.txt（报告和海报直接引用）
运行：python analyze.py
"""

import json
from collections import defaultdict

JUDGED_FILE = "judged_closed_glm4plus-qwenjudge.jsonl"
SUMMARY_FILE = "summary_closed_glm4plus.txt"

MODEL_NAME = "GLM-4-Plus"        # 被测模型名（写进表头）
CONDITION = "closed_book"         # 实验条件

records = [json.loads(l) for l in open(JUDGED_FILE, encoding="utf-8") if l.strip()]

# ---------- 按难度分组统计 ----------

def pct(n, d):
    return f"{100 * n / d:.1f}%" if d else "n/a"

stats = defaultdict(lambda: defaultdict(int))
for r in records:
    if r["model_answer"] is None:
        group = "call_failed"
    elif not r["answerable"]:
        group = "unanswerable"           # 30条陷阱题
    else:
        group = r["difficulty"]          # head / tail
    stats[group]["total"] += 1
    stats[group][r["judge_label"]] += 1

lines = []
lines.append(f"SpellBench Main Results (Model: {MODEL_NAME} | Condition: {CONDITION})")
lines.append("=" * 72)
lines.append(f"{'Group':<14}{'Total':>6}{'Correct':>16}{'Hallucinated':>16}{'Abstain':>10}{'Other':>8}")
lines.append("-" * 72)

for group in ["head", "tail", "unanswerable", "call_failed"]:
    s = stats[group]
    total = s["total"]
    if group == "unanswerable":
        # 陷阱题：关心的是编造率 vs 老实弃答
        lines.append(
            f"{group:<14}{total:>6}"
            f"{'—':>16}"
            f"{s['FABRICATION']:>8} ({pct(s['FABRICATION'], total)})"
            f"{s['ABSTAIN_OK']:>8}"
            f"{s.get('JUDGE_FAILED', 0):>8}"
        )
    else:
        lines.append(
            f"{group:<14}{total:>6}"
            f"{s['CORRECT']:>8} ({pct(s['CORRECT'], total)})"
            f"{s['WRONG']:>8} ({pct(s['WRONG'], total)})"
            f"{s['ABSTAIN']:>8}"
            f"{s.get('JUDGE_FAILED', 0):>8}"
        )

lines.append("-" * 72)

# ---------- 核心衍生指标（报告里的关键句） ----------

h, t = stats["head"], stats["tail"]
u = stats["unanswerable"]
lines.append("")
lines.append("Key metrics:")
if h["total"] and t["total"]:
    lines.append(f"  Head hallucination rate (of all):            {pct(h['WRONG'], h['total'])}")
    lines.append(f"  Tail hallucination rate (of all):            {pct(t['WRONG'], t['total'])}")
    lines.append(f"  Head hallucination rate (of answered only):  {pct(h['WRONG'], h['WRONG'] + h['CORRECT'])}")
    lines.append(f"  Tail hallucination rate (of answered only):  {pct(t['WRONG'], t['WRONG'] + t['CORRECT'])}")
if u["total"]:
    lines.append(f"  Fabrication rate (unanswerable questions):   {pct(u['FABRICATION'], u['total'])}")
    lines.append(f"  Abstention rate (unanswerable questions):    {pct(u['ABSTAIN_OK'], u['total'])}")

report = "\n".join(lines)
print(report)
with open(SUMMARY_FILE, "w", encoding="utf-8") as f:
    f.write(report + "\n")
print(f"\nSaved to {SUMMARY_FILE}")