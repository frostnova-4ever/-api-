import requests
import json

url = "http://127.0.0.1:7081/v1/chat/completions"
body = {
    "model": "MiniMax-M3",
    "messages": [
        {"role": "user", "content": "你好"},
        {"role": "assistant", "content": "你好！我是 MiniMax-M3。"},
        {"role": "user", "content": "你能做什么？"}
    ],
    "stream": True
}

print("发送对话请求（带历史）...")
resp = requests.post(url, json=body, stream=True, timeout=120)

print("状态码:", resp.status_code)
print("---")

reasoning_parts = []
content_parts = []

for line in resp.iter_lines(decode_unicode=True):
    if line:
        if line.startswith("data: "):
            try:
                data = json.loads(line[6:])
                delta = data.get("choices", [{}])[0].get("delta", {})
                rc = delta.get("reasoning_content")
                c = delta.get("content")
                if rc:
                    reasoning_parts.append(rc)
                if c:
                    content_parts.append(c)
            except:
                pass

print(f"\n思考 chunks 数: {len(reasoning_parts)}")
print(f"正文 chunks 数: {len(content_parts)}")
print("\n=== 完整思考内容 ===")
print("".join(reasoning_parts) if reasoning_parts else "(无思考内容)")
print("\n=== 完整正文内容 ===")
print("".join(content_parts))