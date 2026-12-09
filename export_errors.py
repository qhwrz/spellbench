# -*- coding: utf-8 -*-
"""把四个实验里所有被判 WRONG / FABRICATION 的案例导出成一个文件，方便逐条分析"""
import json

FILES = [
    ("flash-closed",  "judged_closed_glm4flash-qwenjudge.jsonl"),
    ("flash-rag",     "judged_rag_glm4flash-qwenjudge.jsonl"),
    ("plus-closed",   "judged_closed_glm4plus-qwenjudge.jsonl"),
    ("plus-rag",      "judged_rag_glm4plus-qwenjudge.jsonl"),
]

with open("all_errors.txt", "w", encoding="utf-8") as out:
    for name, path in FILES:
        records = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
        errors = [r for r in records if r.get("judge_label") in ("WRONG", "FABRICATION")]
        out.write(f"\n{'='*70}\n[{name}] 共 {len(errors)} 条错误\n{'='*70}\n")
        for r in errors:
            out.write(f"\n--- {r['judge_label']} | {r['difficulty']} | Q: {r['question']}\n")
            out.write(f"  标准答案: {r['gold_answer']}\n")
            out.write(f"  模型回答: {r['model_answer']}\n")
            if "retrieved_titles" in r:
                out.write(f"  检索到: {r['retrieved_titles']}\n")
print("已导出到 all_errors.txt")