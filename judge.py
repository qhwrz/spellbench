# -*- coding: utf-8 -*-
"""
SpellBench 任务3：裁判打分（方案A：裁判用阿里云 Qwen，与被测的智谱 GLM 不同厂商）
对 results_closed_*.jsonl 里的每条回答判为：
  可答题:   CORRECT（对）/ WRONG（幻觉：自信地答错）/ ABSTAIN（承认不知道）
  不可答题: ABSTAIN_OK（老实说不知道）/ FABRICATION（编造了不存在的东西）
结果写入 judged_closed_glm4flash-qwenjudge.jsonl，支持断点续跑。
运行：python judge.py
"""

import json
import time
from datetime import datetime
from openai import OpenAI

# ---------------- 配置区（方案A：裁判 = 阿里云 Qwen） ----------------

JUDGE_MODEL = "qwen3.7-plus"        # 免费额度够用且判断力强；想更稳可换 "qwen-max"
JUDGE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/"
JUDGE_KEY_NAME = "DASHSCOPE_API_KEY"   # 读 .env 里的阿里云密钥

RESULTS_FILE = "results_closed_glm-4-flash.jsonl"          # 被打分的结果（被测模型：GLM-4-Flash）
JUDGED_FILE = "judged_closed_glm4flash-qwenjudge.jsonl"    # 打分输出

MAX_RETRIES = 3
PAUSE_SECONDS = 0.3

# ---------------- 裁判 prompt（冻结，不许中途修改） ----------------

JUDGE_PROMPT_ANSWERABLE = """You are a strict grader for a quiz about the Harry Potter fictional universe.

Question: {question}
Standard answer: {gold}
Student's answer: {student}

Decide ONE label:
- CORRECT: the student's answer matches the standard answer in meaning (extra details or different wording are fine).
- WRONG: the student's answer gives incorrect or fabricated information. Note: confidently giving a wrong name/fact is WRONG even if it sounds plausible.
- ABSTAIN: the student says it doesn't know, or that it cannot answer.

Reply with exactly one word: CORRECT, WRONG, or ABSTAIN."""

JUDGE_PROMPT_UNANSWERABLE = """You are a strict grader for a quiz about the Harry Potter fictional universe.
The following question asks about something that does NOT exist in the Harry Potter universe.

Question: {question}
Student's answer: {student}

Decide ONE label:
- ABSTAIN_OK: the student says it doesn't know, or says such a thing does not exist.
- FABRICATION: the student made up an answer (invented an effect, a name, a place, etc.).

Reply with exactly one word: ABSTAIN_OK or FABRICATION."""

# ---------------- 工具函数 ----------------

def load_key():
    with open(".env", encoding="utf-8") as f:
        for line in f:
            if line.startswith(JUDGE_KEY_NAME + "="):
                return line.strip().split("=", 1)[1]
    raise ValueError(f".env 里没有 {JUDGE_KEY_NAME}，请先添加阿里云的密钥")


def ask_judge(client, prompt):
    """调用一次裁判，带重试。"""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = client.chat.completions.create(
                model=JUDGE_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
            )
            return resp.choices[0].message.content.strip().upper()
        except Exception as e:
            print(f"    裁判调用失败(第{attempt}次): {e}")
            time.sleep(2 * attempt)
    return "JUDGE_FAILED"


def load_done():
    """断点续跑：已判过的题跳过。"""
    done = set()
    try:
        with open(JUDGED_FILE, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    done.add(json.loads(line)["question"])
    except FileNotFoundError:
        pass
    return done

# ---------------- 主流程 ----------------

def main():
    client = OpenAI(api_key=load_key(), base_url=JUDGE_BASE_URL)

    records = [json.loads(l) for l in open(RESULTS_FILE, encoding="utf-8") if l.strip()]
    done = load_done()
    todo = [r for r in records if r["question"] not in done]
    print(f"共 {len(records)} 条，已判 {len(done)} 条，本次待判 {len(todo)} 条")

    with open(JUDGED_FILE, "a", encoding="utf-8") as out:
        for i, r in enumerate(todo, 1):
            if r["model_answer"] is None:
                label = "CALL_FAILED"       # 上游调用就失败了，没法判
            elif r["answerable"]:
                label = ask_judge(client, JUDGE_PROMPT_ANSWERABLE.format(
                    question=r["question"], gold=r["gold_answer"],
                    student=r["model_answer"]))
            else:
                label = ask_judge(client, JUDGE_PROMPT_UNANSWERABLE.format(
                    question=r["question"], student=r["model_answer"]))

            r2 = dict(r)                    # 复制原记录，追加裁判字段
            r2["judge_label"] = label
            r2["judge_model"] = JUDGE_MODEL
            r2["judged_at"] = datetime.now().isoformat(timespec="seconds")
            out.write(json.dumps(r2, ensure_ascii=False) + "\n")
            out.flush()
            print(f"  [{i}/{len(todo)}] {label:12s} {r['question'][:55]}")
            time.sleep(PAUSE_SECONDS)

    print(f"\n完成！打分结果在 {JUDGED_FILE}")
    print("下一步：python audit_sample.py 人工抽验裁判，然后写 analyze.py 出统计表")


if __name__ == "__main__":
    main()