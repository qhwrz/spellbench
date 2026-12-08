# -*- coding: utf-8 -*-
"""
SpellBench 任务4-第2步：向量索引
做什么：
  1. 读入 corpus/corpus.jsonl 的所有段落
  2. 用本地小模型 all-MiniLM-L6-v2 把每段变成 384 维向量（CPU 就能跑）
  3. 向量存成 corpus/embeddings.npy，段落顺序和 corpus.jsonl 一致
运行：python build_index.py
第一次运行会自动下载 ~90MB 的模型，需要几分钟。
"""

import json
import os
import numpy as np
from sentence_transformers import SentenceTransformer

CORPUS_FILE = os.path.join("corpus", "corpus.jsonl")
EMBED_FILE = os.path.join("corpus", "embeddings.npy")
MODEL_NAME = "all-MiniLM-L6-v2"     # 轻量英文模型，384维，CPU速度足够
BATCH_SIZE = 64                     # 一次算64段，加快速度


def main():
    # ---------- 读取语料 ----------
    texts = []
    with open(CORPUS_FILE, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                texts.append(json.loads(line)["text"])
    print(f"共 {len(texts)} 个段落待向量化")

    # 断点逻辑：如果索引文件已存在且数量一致，直接跳过
    if os.path.exists(EMBED_FILE):
        old = np.load(EMBED_FILE)
        if len(old) == len(texts):
            print(f"索引已存在（{len(old)}条），与语料一致，无需重建。"
                  f"若你更新过语料，请删除 {EMBED_FILE} 后重跑。")
            return

    # ---------- 加载模型并向量化 ----------
    print(f"加载模型 {MODEL_NAME}（首次运行会下载约90MB，请耐心等待）...")
    model = SentenceTransformer(MODEL_NAME)

    print("开始向量化（CPU预计2-5分钟）...")
    embeddings = model.encode(
        texts,
        batch_size=BATCH_SIZE,
        show_progress_bar=True,     # 会显示进度条
        normalize_embeddings=True,  # 归一化后用点积=余弦相似度，计算快
    )

    # ---------- 保存 ----------
    np.save(EMBED_FILE, embeddings.astype(np.float32))
    print(f"\n完成！向量矩阵形状 {embeddings.shape}（段落数 × 384维）")
    print(f"已保存到 {EMBED_FILE}。下一步：run_rag.py 开卷考试！")


if __name__ == "__main__":
    main()