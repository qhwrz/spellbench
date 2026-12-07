# -*- coding: utf-8 -*-
"""专看被判 WRONG 的 head 题 + 若干弃答题，检查裁判是否误判"""
import json, random

records = [json.loads(l) for l in open("judged_closed_glm4flash-qwenjudge.jsonl", encoding="utf-8") if l.strip()]

head_wrong = [r for r in records if r["difficulty"] == "head" and r["judge_label"] == "WRONG"]
random.seed(7)
print(f"head 共 {len(head_wrong)} 条被判WRONG，抽看10条：\n")
for r in random.sample(head_wrong, min(10, len(head_wrong))):
    print(f"  Q: {r['question']}")
    print(f"  标准答案: {r['gold_answer']}")
    print(f"  模型回答: {r['model_answer']}\n")