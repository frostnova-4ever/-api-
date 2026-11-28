import requests
import json

url = "http://127.0.0.1:7081/v1/chat/completions"
body = {
    "model": "MiniMax-M3",
    "messages": [{"role": "user", "content": "你好，请用一句话介绍你自己"}],
    "stream": True
}

print("验证代理功能...")
print("=" * 50)

try:
    resp = requests.post(url, json=body, stream=True, timeout=120)
    print("状态码:", resp.status_code)
    
    if resp.status_code != 200:
        print("错误:", resp.text)
        exit(1)
    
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
    
    print("\n验证结果:")
    print("-" * 50)
    print(f"思考 chunks 数: {len(reasoning_parts)}")
    print(f"正文 chunks 数: {len(content_parts)}")
    
    if reasoning_parts:
        print("\n✅ 思考内容存在")
        print("内容:", "".join(reasoning_parts)[:100] + "...")
    else:
        print("\n⚠️ 无思考内容")
    
    if content_parts:
        print("\n✅ 正文内容存在")
        print("内容:", "".join(content_parts))
    else:
        print("\n❌ 无正文内容")
    
    print("\n" + "=" * 50)
    if content_parts:
        print("✅ 代理工作正常")
    else:
        print("❌ 代理异常")

except requests.exceptions.Timeout:
    print("❌ 请求超时")
except requests.exceptions.ConnectionError:
    print("❌ 无法连接代理")
except Exception as e:
    print(f"❌ 错误: {e}")