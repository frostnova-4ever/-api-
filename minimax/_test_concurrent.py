import requests
import json
import threading
import time

url = "http://127.0.0.1:7081/v1/chat/completions"

def send_request(request_id):
    body = {
        "model": "MiniMax-M3",
        "messages": [{"role": "user", "content": f"请求 {request_id}: 请用一句话介绍自己"}],
        "stream": True
    }
    
    print(f"[线程 {request_id}] 发送请求...")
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
    print(f"[线程 {request_id}] 完成，耗时 {elapsed:.2f}s，内容长度 {len(''.join(content_parts))}")

# 创建 5 个并发请求
threads = []
for i in range(5):
    t = threading.Thread(target=send_request, args=(i+1,))
    threads.append(t)

print("启动 5 个并发请求...")
start_all = time.time()

# 同时启动所有线程
for t in threads:
    t.start()

# 等待所有线程完成
for t in threads:
    t.join()

total_elapsed = time.time() - start_all
print(f"\n所有请求完成，总耗时 {total_elapsed:.2f}s")