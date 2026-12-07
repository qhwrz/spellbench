# -*- coding: utf-8 -*-
"""验证裁判 API 是否修好：只调用一次"""
from openai import OpenAI

def load_key():
    with open(".env", encoding="utf-8") as f:
        for line in f:
            if line.startswith("DASHSCOPE_API_KEY="):
                return line.strip().split("=", 1)[1]
    raise ValueError(".env 里没有 DASHSCOPE_API_KEY")

client = OpenAI(
    api_key=load_key(),
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1/",
)
resp = client.chat.completions.create(
    model="qwen3.7-plus",
    messages=[{"role": "user", "content": "Reply with exactly one word: OK"}],
    temperature=0,
)
print("裁判模型回复:", resp.choices[0].message.content)
print("精确版本号:", resp.model)   # 把这个版本号记进实验日志！