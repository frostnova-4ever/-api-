"""测试 7080 代理 - 检查原始字节"""
import requests

print("测试 7080 代理...")
resp = requests.post("http://localhost:7080/chat/completions", headers={
    "Content-Type": "application/json",
}, json={
    "model": "MiniMax-M2.7",
    "messages": [{"role": "user", "content": "你好"}],
    "max_tokens": 100,
    "stream": True
}, stream=True, timeout=30)

print(f"状态码: {resp.status_code}")
print(f"Content-Type: {resp.headers.get('content-type')}")
print(f"Content-Length: {resp.headers.get('content-length')}")

print("\n原始响应(bytes):")
raw = resp.content
print(f"总字节: {len(raw)}")
print(f"前100字节hex: {raw[:100].hex()}")
print(f"是否纯ASCII: {raw.isascii()}")

# 尝试解码
try:
    text = raw.decode('utf-8')
    print(f"解码成功! 前200字符:\n{text[:200]}")
except UnicodeDecodeError as e:
    print(f"解码失败: {e}")
    print(f"错误位置: {e.start}")
