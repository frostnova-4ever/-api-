"""直接测试MiMo API"""
import requests
import json

API_BASE = "https://token-plan-cn.xiaomimimo.com/v1"
API_KEY = "tp-ct79a60tfi1hbogflmwfpccp7mw50a5bw5ms2lzmln0y06z8"
MODEL = "mimo-v2.5-pro"

print("测试MiMo API...")
print(f"API: {API_BASE}")
print(f"Model: {MODEL}")
print()

# 测试1: 获取模型列表
print("1. 获取模型列表...")
try:
    resp = requests.get(f"{API_BASE}/models", headers={
        "Authorization": f"Bearer {API_KEY}"
    }, timeout=10)
    print(f"状态码: {resp.status_code}")
    if resp.status_code == 200:
        data = resp.json()
        models = data.get('data', [])
        print(f"可用模型数量: {len(models)}")
        for m in models[:5]:  # 只显示前5个
            print(f"  - {m['id']}")
    else:
        print(f"错误: {resp.text[:300]}")
except Exception as e:
    print(f"异常: {e}")

print()

# 测试2: 简单聊天请求
print("2. 简单聊天请求...")
try:
    resp = requests.post(f"{API_BASE}/chat/completions", headers={
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }, json={
        "model": MODEL,
        "messages": [{"role": "user", "content": "你好"}],
        "max_tokens": 100
    }, timeout=30)

    print(f"状态码: {resp.status_code}")
    if resp.status_code == 200:
        data = resp.json()
        content = data['choices'][0]['message'].get('content', '')
        reasoning = data['choices'][0]['message'].get('reasoning_content', '')
        print(f"回复: {content[:200]}")
        if reasoning:
            print(f"思考: {reasoning[:200]}")
    else:
        print(f"错误: {resp.text[:500]}")
except Exception as e:
    print(f"异常: {e}")
