"""测试端口7079响应"""
import httpx
import json

url = "http://localhost:7079/v1/chat/completions"
payload = {
    "model": "mimo-v2.5-pro",
    "messages": [{"role": "user", "content": "你好"}],
    "stream": False,
    "max_tokens": 100
}

print("测试端口7079...")
print(f"URL: {url}")
print(f"Payload: {json.dumps(payload, ensure_ascii=False)}")
print()

try:
    with httpx.Client(timeout=10.0) as client:
        response = client.post(url, json=payload)
        print(f"HTTP状态码: {response.status_code}")
        print(f"响应头: {dict(response.headers)}")
        print()
        if response.status_code == 200:
            result = response.json()
            print("响应内容:")
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"错误响应: {response.text}")
except Exception as e:
    print(f"异常: {type(e).__name__}: {e}")
