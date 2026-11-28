import requests
import json
import threading
import time

url = "http://127.0.0.1:7081/v1/chat/completions"

# 存储每个请求的结果
results = {}
lock = threading.Lock()

def send_request(request_id, unique_keyword):
    """每个请求使用不同的关键词，验证返回内容是否匹配"""
    body = {
        "model": "MiniMax-M3",
        "messages": [{"role": "user", "content": f"请说 '{unique_keyword}' 这个词"}],
        "stream": True
    }
    
    start_time = time.time()
    resp = requests.post(url, json=body, stream=True, timeout=120)
    
    content_parts = []
    for line in resp.iter_lines(decode_unicode=True):
        if line and line.startswith("data: "):
            try:
                data = json.loads(line[6:])
                delta = data.get("choices", [{}])[0].get("delta", {})
                c = delta.get("content")
                if c:
                    content_parts.append(c)
            except:
                pass
    
    elapsed = time.time() - start_time
    full_content = "".join(content_parts)
    
    # 存储结果
    with lock:
        results[request_id] = {
            "keyword": unique_keyword,
            "content": full_content,
            "elapsed": elapsed,
            "matched": unique_keyword in full_content
        }
    
    print(f"[请求 {request_id}] 关键词='{unique_keyword}' 耗时={elapsed:.2f}s 包含关键词={unique_keyword in full_content}")

# 创建 10 个并发请求，每个使用不同的关键词
threads = []
keywords = ["苹果", "香蕉", "橙子", "葡萄", "西瓜", "草莓", "芒果", "樱桃", "梨子", "桃子"]

print("启动 10 个并发请求（每个使用不同关键词）...")
print("=" * 60)

start_all = time.time()

for i, keyword in enumerate(keywords):
    t = threading.Thread(target=send_request, args=(i+1, keyword))
    threads.append(t)
    t.start()

# 等待所有线程完成
for t in threads:
    t.join()

total_elapsed = time.time() - start_all

print("\n" + "=" * 60)
print("验证结果:")
print("-" * 60)

# 检查是否互不干扰
all_matched = True
for req_id in sorted(results.keys()):
    r = results[req_id]
    status = "✅" if r["matched"] else "❌"
    print(f"{status} 请求 {req_id}: 关键词='{r['keyword']}' | 内容包含关键词={r['matched']}")
    if not r["matched"]:
        all_matched = False
        print(f"   实际内容: {r['content'][:100]}...")

print("-" * 60)
print(f"总耗时: {total_elapsed:.2f}s")
print(f"顺序处理预估: {sum(r['elapsed'] for r in results.values()):.2f}s")
print(f"并发加速比: {sum(r['elapsed'] for r in results.values())/total_elapsed:.2f}x")

if all_matched:
    print("\n✅ 所有请求内容正确匹配，并发互不干扰")
else:
    print("\n❌ 有请求内容不匹配，存在数据混淆")