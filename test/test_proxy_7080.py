"""测试 7080 端口代理 - 非流式"""
import requests

print("测试 7080 端口代理 (非流式)...")
resp = requests.post("http://localhost:7080/chat/completions", headers={
    "Content-Type": "application/json",
}, json={
    "model": "MiniMax-M2.7",
    "messages": [{"role": "user", "content": "你好"}],
    "max_tokens": 100,
    "stream": False
}, timeout=30)

print(f"状态码: {resp.status_code}")
print(f"响应: {resp.text[:500] if resp.text else '空'}")
