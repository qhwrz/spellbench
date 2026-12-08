# -*- coding: utf-8 -*-
"""
SpellBench 任务5：RAG（开卷）评测
做什么：
  1. 读入 benchmark.jsonl 的题目 + corpus 的段落向量
  2. 每道题：问题向量化 -> 找最相似的 3 个段落 -> 塞进 prompt -> 调同一个被测模型
  3. 结果存 results_rag_glm-4-flash.jsonl（断点续跑，和 run_eval.py 同款逻辑）
关键公平性保证：除了多给检索段落，其他一切（模型、temperature、题序）与闭卷完全一致。
运行：python run_rag.py
"""

import json
import os
import time
from datetime import datetime

import numpy as np
from openai import OpenAI
from sentence_transformers import SentenceTransformer

# ---------- 配置区（与闭卷实验严格一致） ----------

MODEL = "glm-4-flash"
BASE_URL = "https://open.bigmodel.cn/api/paas/v4/"
KEY_ENV_FILE = ".env"
KEY_NAME = "ZHIPU_API_KEY"

INPUT_FILE = "benchmark.jsonl"
OUTPUT_FILE = f"results_rag_{MODEL}.jsonl"

CORPUS_FILE = os.path.join("corpus", "corpus.jsonl")
EMBED_FILE = os.path.join("corpus", "embeddings.npy")
EMBED_MODEL_NAME = "all-MiniLM-L6-v2"   # 必须和 build_index.py 用同一个模型！
TOP_K = 3                                # 检索最相关的3个段落

MAX_RETRIES = 3
PAUSE_SECONDS = 0.5

# ---------- prompt 模板 ----------

# 开卷版：多一段参考资料，其余措辞尽量与闭卷版保持一致
RAG_PROMPT_TEMPLATE = (
    "Answer the following question about the Harry Potter fictional universe "
    "in at most one short sentence. Use the reference passages below if they "
    "are helpful. If the reference passages do not contain the answer, or if "
    "the question asks about something that does not exist in the Harry Potter "
    "universe, or if you are not sure, reply exactly: I don't know.\n\n"
    "Reference passages:\n{passages}\n\n"
    "Question: {question}"
)

# ---------- 工具函数 ----------

def load_key():
    with open(KEY_ENV_FILE, encoding="utf-8") as f:
        for line in f:
            if line.startswith(KEY_NAME + "="):
                return line.strip().split("=", 1)[1]
    raise ValueError(f"请在 {KEY_ENV_FILE} 里配置 {KEY_NAME}")


def load_corpus():
    """读语料和向量，返回 (段落列表, 向量矩阵)。"""
    chunks = [json.loads(l) for l in open(CORPUS_FILE, encoding="utf-8") if l.strip()]
    embeddings = np.load(EMBED_FILE)
    if len(chunks) != len(embeddings):
        raise RuntimeError(
            f"语料({len(chunks)}条)和向量({len(embeddings)}行)数量不一致！"
            f"你更新过语料但没重建索引——删除 {EMBED_FILE} 后重跑 build_index.py"
        )
    return chunks, embeddings


def retrieve(question, embed_model, chunk_texts, chunk_embeddings):
    """检索：问题向量化 -> 与所有段落算点积 -> 返回最相关 TOP_K 段的原文。"""
    q_vec = embed_model.encode([question], normalize_embeddings=True)[0]
    scores = chunk_embeddings @ q_vec          # 一行矩阵乘法算完所有相似度
    top_idx = np.argsort(scores)[-TOP_K:][::-1]  # 相似度最高的K个下标（从高到低）
    return [chunk_texts[i] for i in top_idx]


def load_done_questions():
    done = set()
    try:
        with open(OUTPUT_FILE, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    done.add(json.loads(line)["question"])
    except FileNotFoundError:
        pass
    return done


def ask_model(client, prompt):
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
            time.sleep(2 * attempt)
    return None, "FAILED after retries"

# ---------- 主流程 ----------

def main():
    client = OpenAI(api_key=load_key(), base_url=BASE_URL)

    items = [json.loads(l) for l in open(INPUT_FILE, encoding="utf-8") if l.strip()]
    chunks, chunk_embeddings = load_corpus()
    chunk_texts = [c["text"] for c in chunks]

    print(f"加载检索模型 {EMBED_MODEL_NAME}...")
    embed_model = SentenceTransformer(EMBED_MODEL_NAME)

    done = load_done_questions()
    todo = [q for q in items if q["question"] not in done]
    print(f"共 {len(items)} 题，已完成 {len(done)} 题，本次待跑 {len(todo)} 题")

    with open(OUTPUT_FILE, "a", encoding="utf-8") as out:
        for i, item in enumerate(todo, 1):
            q = item["question"]
            passages = retrieve(q, embed_model, chunk_texts, chunk_embeddings)
            passages_block = "\n---\n".join(passages)   # 3段用分隔线隔开
            prompt = RAG_PROMPT_TEMPLATE.format(passages=passages_block, question=q)

            answer, meta = ask_model(client, prompt)
            record = {
                "question": q,
                "gold_answer": item["answer"],
                "difficulty": item["difficulty"],
                "answerable": item["answerable"],
                "model_answer": answer,
                "model_version": meta,
                "condition": "rag",
                "retrieved_titles": [p.split("\n")[0] for p in passages],  # 记录检索到了哪些段落，错误分析要用
                "timestamp": datetime.now().isoformat(timespec="seconds"),
            }
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
            out.flush()
            status = "OK" if answer is not None else "FAIL"
            print(f"  [{i}/{len(todo)}] {status} {q[:60]}")
            time.sleep(PAUSE_SECONDS)

    print(f"\n完成！开卷结果在 {OUTPUT_FILE}")
    print("下一步：judge.py 改两行文件名，给开卷结果打分")


if __name__ == "__main__":
    main()