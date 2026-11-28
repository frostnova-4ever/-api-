"""测试MiniMax M3模型"""
import httpx
import json

url = "http://localhost:7081/v1/chat/completions"
payload = {
    "model": "MiniMax-M3",
    "messages": [{"role": "user", "content": "你好，用一句话介绍你自己"}],
    "stream": False,
    "max_tokens": 200
}

print("测试MiniMax M3模型...")
print(f"URL: {url}")
print()

try:
    with httpx.Client(timeout=30.0) as client:
        response = client.post(url, json=payload)
        print(f"HTTP状态码: {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print("响应内容:")
            if "choices" in result and len(result["choices"]) > 0:
                msg = result["choices"][0].get("message", {})
                print(f"  reasoning_content: {msg.get('reasoning_content', 'N/A')[:100]}...")
                print(f"  content: {msg.get('content', 'N/A')}")
            print()
            print(f"完整响应: {json.dumps(result, ensure_ascii=False, indent=2)[:500]}...")
        else:
            print(f"错误响应: {response.text}")
except Exception as e:
    print(f"异常: {type(e).__name__}: {e}")
