"""测试 MiniMax 流式响应原始数据"""
import requests
import json

API_KEY = "sk-cp-lIKpeqfwsnwDSNBmihis_XvRaYCDXWE8uHfIfEx7s63u-a3Brpa2IltklnsJTk7W0dZ0qx37rj48E1XuZawZIGjqw20iOQQLOt1R1jGRxf2gtN953bPb8Rw"
API_BASE = "https://api.minimax.chat/v1"

print("测试 MiniMax 流式响应...")
resp = requests.post(f"{API_BASE}/text/chatcompletion_v2", headers={
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}, json={
    "model": "MiniMax-M2.7",
    "messages": [{"role": "user", "content": "你好"}],
    "max_tokens": 100,
    "stream": True,
    "extra_search": True
}, stream=True)

print(f"状态码: {resp.status_code}")
print(f"响应头: {dict(resp.headers)}")
print("\n原始响应数据:")
for i, line in enumerate(resp.iter_lines()):
    if line:
        print(f"[{i}] {line.decode('utf-8', errors='ignore')[:200]}")
        if i > 20:
            print("...(更多数据)")
            break
