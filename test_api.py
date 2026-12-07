# -*- coding: utf-8 -*-
"""任务1验收：成功调用一次 GLM-4-Flash 并打印回答"""
import os
from openai import OpenAI

# 从 .env 文件读取密钥（不写死在代码里）
def load_key():
    with open(".env", encoding="utf-8") as f:
        for line in f:
            if line.startswith("ZHIPU_API_KEY="):
                return line.strip().split("=", 1)[1]
    raise ValueError("没找到 ZHIPU_API_KEY，请检查 .env 文件")

client = OpenAI(
    api_key=load_key(),
    base_url="https://open.bigmodel.cn/api/paas/v4/",  # 智谱的地址
)

response = client.chat.completions.create(
    model="glm-4-flash",          # 免费模型
    messages=[
        {"role": "user", "content": "In one sentence: What is the name of Harry Potter's owl?"}
    ],
    temperature=0,                # 固定为0，让回答尽量稳定可复现
)

print("模型回答：", response.choices[0].message.content)
print("模型版本：", response.model)