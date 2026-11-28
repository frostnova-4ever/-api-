"""
MiniMax API 测试脚本
"""
import requests
import json
import time

# 配置
API_BASE = "https://api.minimax.chat/v1"
API_KEY = "sk-cp-lIKpeqfwsnwDSNBmihis_XvRaYCDXWE8uHfIfEx7s63u-a3Brpa2IltklnsJTk7W0dZ0qx37rj48E1XuZawZIGjqw20iOQQLOt1R1jGRxf2gtN953bPb8Rw"
MODEL = "MiniMax-M2.7"

def test_api():
    print(f"\n{'='*60}")
    print(f" MiniMax API 测试")
    print(f"{'='*60}")
    
    # 测试1: 聊天完成
    print(f"\n测试1: 聊天完成测试...")
    try:
        resp = requests.post(f"{API_BASE}/text/chatcompletion_v2", headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        }, json={
            "model": MODEL,
            "messages": [{"role": "user", "content": "你好"}],
            "max_tokens": 100,
            "extra_search": True
        }, timeout=30)
        
        print(f"状态码: {resp.status_code}")
        if resp.status_code == 200:
            data = resp.json()
            print(f"响应: {json.dumps(data, ensure_ascii=False, indent=2)[:500]}")
        else:
            print(f"错误: {resp.text[:200]}")
    except Exception as e:
        print(f"异常: {e}")
    
    # 测试2: 流式响应
    print(f"\n测试2: 流式响应测试...")
    try:
        resp = requests.post(f"{API_BASE}/text/chatcompletion_v2", headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        }, json={
            "model": MODEL,
            "messages": [{"role": "user", "content": "用一句话介绍自己"}],
            "max_tokens": 100,
            "stream": True,
            "extra_search": True
        }, timeout=30, stream=True)
        
        print(f"状态码: {resp.status_code}")
        if resp.status_code == 200:
            content = ""
            thinking = ""
            for line in resp.iter_lines():
                if line:
                    line = line.decode('utf-8')
                    if line.startswith('data: '):
                        data = line[6:]
                        if data != '[DONE]':
                            try:
                                chunk = json.loads(data)
                                delta = chunk.get('choices', [{}])[0].get('delta', {})
                                if 'content' in delta:
                                    content += delta['content']
                                if 'thinking' in delta:
                                    thinking += delta['thinking']
                            except:
                                pass
            print(f"回复: {content[:200] if content else '空'}...")
            print(f"思考: {thinking[:200] if thinking else '无'}...")
    except Exception as e:
        print(f"异常: {e}")

if __name__ == "__main__":
    test_api()
