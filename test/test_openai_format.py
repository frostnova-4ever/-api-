"""测试 7080 代理 - 检查 OpenAI 格式"""
import requests

resp = requests.post("http://localhost:7080/chat/completions", headers={
    "Content-Type": "application/json",
}, json={
    "model": "MiniMax-M2.7",
    "messages": [{"role": "user", "content": "你好"}],
    "max_tokens": 50,
    "stream": True
}, stream=True, timeout=30)

print(f"状态: {resp.status_code}")
raw = resp.content
print(f"总字节: {len(raw)}")

# 解码并显示每行
text = raw.decode('utf-8')
for line in text.split('\n'):
    if line.startswith('data: '):
        try:
            obj = json.loads(line[6:])
            obj_type = obj.get('object', 'N/A')
            finish = obj.get('choices', [{}])[0].get('finish_reason', 'N/A')
            delta = obj.get('choices', [{}])[0].get('delta', {})
            content = delta.get('content', '')[:20]
            reasoning = delta.get('reasoning_content', '')[:20]
            print(f"  [{obj_type}] finish={finish} content='{content}' reasoning='{reasoning}'")
        except:
            print(f"  [RAW] {line[:80]}")
