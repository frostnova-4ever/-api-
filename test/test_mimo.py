"""
MiMo API 测试脚本
"""
import requests
import json
import time

# 配置
API_BASE = "https://token-plan-cn.xiaomimimo.com/v1"
API_KEY = "你的API密钥"  # 修改为你的密钥
MODEL = "mimo-v2.5-pro"

def test_api():
    print(f"\n{'='*60}")
    print(f" MiMo API 测试")
    print(f"{'='*60}")
    
    # 测试1: 模型列表
    print(f"\n测试1: 获取模型列表...")
    try:
        resp = requests.get(f"{API_BASE}/models", headers={
            "Authorization": f"Bearer {API_KEY}"
        }, timeout=10)
        print(f"状态码: {resp.status_code}")
        if resp.status_code == 200:
            models = resp.json().get('data', [])
            print(f"可用模型: {[m['id'] for m in models]}")
        else:
            print(f"错误: {resp.text[:200]}")
    except Exception as e:
        print(f"异常: {e}")
    
    # 测试2: 聊天完成
    print(f"\n测试2: 聊天完成测试...")
    try:
        resp = requests.post(f"{API_BASE}/chat/completions", headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        }, json={
            "model": MODEL,
            "messages": [{"role": "user", "content": "你好"}],
            "max_tokens": 100
        }, timeout=30)
        
        print(f"状态码: {resp.status_code}")
        if resp.status_code == 200:
            data = resp.json()
            content = data['choices'][0]['message'].get('content', '')
            reasoning = data['choices'][0]['message'].get('reasoning_content', '')
            print(f"回复: {content[:200]}...")
            print(f"思考: {reasoning[:200] if reasoning else '无'}...")
        else:
            print(f"错误: {resp.text[:200]}")
    except Exception as e:
        print(f"异常: {e}")
    
    # 测试3: 流式响应
    print(f"\n测试3: 流式响应测试...")
    try:
        resp = requests.post(f"{API_BASE}/chat/completions", headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        }, json={
            "model": MODEL,
            "messages": [{"role": "user", "content": "用一句话介绍自己"}],
            "max_tokens": 100,
            "stream": True
        }, timeout=30, stream=True)
        
        print(f"状态码: {resp.status_code}")
        if resp.status_code == 200:
            content = ""
            reasoning = ""
            for line in resp.iter_lines():
                if line:
                    line = line.decode('utf-8')
                    if line.startswith('data: '):
                        data = line[6:]
                        if data != '[DONE]':
                            try:
                                chunk = json.loads(data)
                                delta = chunk['choices'][0]['delta']
                                if 'content' in delta:
                                    content += delta['content']
                                if 'reasoning_content' in delta:
                                    reasoning += delta['reasoning_content']
                            except:
                                pass
            print(f"回复: {content[:200]}...")
            print(f"思考: {reasoning[:200] if reasoning else '无'}...")
    except Exception as e:
        print(f"异常: {e}")

if __name__ == "__main__":
    test_api()
