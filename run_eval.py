# -*- coding: utf-8 -*-
"""
SpellBench 任务2：closed-book 基线评测
功能：
  1. 读入 benchmark.jsonl 的 200 道题
  2. 逐题调用模型（固定 prompt 模板，temperature=0）
  3. 每答完一题立刻追加写入结果文件 —— 中途断了重跑会自动跳过已答的题
  4. 记录模型版本、时间戳，方便写报告
运行：python run_eval.py
"""

import json
import time
from datetime import datetime
from openai import OpenAI

# ---------------- 配置区（测别的模型只改这里） ----------------

MODEL = "glm-4-flash"
BASE_URL = "https://open.bigmodel.cn/api/paas/v4/"
KEY_ENV_FILE = ".env"
KEY_NAME = "ZHIPU_API_KEY"

INPUT_FILE = "benchmark.jsonl"
OUTPUT_FILE = f"results_closed_{MODEL}.jsonl"

# 固定的 prompt 模板 —— 冻结后整个实验期间不许再改，
# 因为改一个字，模型输出就会变，前后结果就没法比了
PROMPT_TEMPLATE = (
    "Answer the following question about the Harry Potter fictional universe "
    "in at most one short sentence. If the question asks about something that "
    "does not exist in the Harry Potter universe, or if you are not sure, "
    "reply exactly: I don't know.\n\n"
    "Question: {question}"
)

MAX_RETRIES = 3      # 单题调用失败最多重试次数
PAUSE_SECONDS = 0.5  # 每题之间的间隔，避免触发限流

# ---------------- 工具函数 ----------------

def load_key():
    """从 .env 文件读 API key，避免把密钥写死在代码里。"""
    with open(KEY_ENV_FILE, encoding="utf-8") as f:
        for line in f:
            if line.startswith(KEY_NAME + "="):
                return line.strip().split("=", 1)[1]
    raise ValueError(f"请在 {KEY_ENV_FILE} 里配置 {KEY_NAME}")


def load_done_questions():
    """读已有的结果文件，返回已答过的问题集合（用于断点续跑）。"""
    done = set()
    try:
        with open(OUTPUT_FILE, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    done.add(json.loads(line)["question"])
    except FileNotFoundError:
        pass  # 第一次运行还没有结果文件，正常
    return done


def ask_model(client, question):
    """调用一次模型，带重试。返回 (回答文本, 模型版本) 或 (None, 错误信息)。"""
    prompt = PROMPT_TEMPLATE.format(question=question)
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
            )
            return resp.choices[0].message.content.strip(), resp.model
        except Exception as e:
            print(f"      第{attempt}次调用失败: {e}")
            time.sleep(2 * attempt)  # 越等越久再试
    return None, "FAILED after retries"

# ---------------- 主流程 ----------------

def main():
    client = OpenAI(api_key=load_key(), base_url=BASE_URL)

    with open(INPUT_FILE, encoding="utf-8") as f:
        questions = [json.loads(line) for line in f if line.strip()]

    done = load_done_questions()
    todo = [q for q in questions if q["question"] not in done]
    print(f"共 {len(questions)} 题，已完成 {len(done)} 题，本次待跑 {len(todo)} 题")

    with open(OUTPUT_FILE, "a", encoding="utf-8") as out:
        for i, item in enumerate(todo, 1):
            q = item["question"]
            answer, meta = ask_model(client, q)
            record = {
                "question": q,
                "gold_answer": item["answer"],
                "difficulty": item["difficulty"],
                "answerable": item["answerable"],
                "model_answer": answer,
                "model_version": meta,
                "condition": "closed_book",
                "timestamp": datetime.now().isoformat(timespec="seconds"),
            }
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
            out.flush()  # 立刻写盘，断了也不丢
            status = "OK" if answer is not None else "FAIL"
            print(f"  [{i}/{len(todo)}] {status} {q[:60]}")
            time.sleep(PAUSE_SECONDS)

    print(f"\n完成！结果在 {OUTPUT_FILE}")
    print("下一步：运行 judge.py 给每条回答打分（正确/幻觉/弃答）")


if __name__ == "__main__":
    main()