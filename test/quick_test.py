"""测试 7079 和 7081 的 OpenAI 格式代理"""
import sys, requests, json
sys.stdout.reconfigure(encoding='utf-8')

tests = [
    ("MiMo_7079", 7079, "mimo-v2.5-pro"),
    ("MiniMax_7081", 7081, "MiniMax-M2.7"),
]

for name, port, model in tests:
    url = "http://localhost:{}/v1/chat/completions".format(port)
    print("\n=== {} ===".format(name))
    print("URL: {}  model: {}".format(url, model))
    try:
        r = requests.post(url,
            headers={"Content-Type": "application/json", "Authorization": "Bearer test"},
            json={"model": model, "max_tokens": 256, "stream": True,
                  "messages": [{"role": "user", "content": "你好，一句话介绍自己"}]},
            stream=True, timeout=(10, 60))
        print("HTTP: {}".format(r.status_code))
        if r.status_code != 200:
            print("ERROR: {}".format(r.text[:300]))
            continue
        for line in r.iter_lines():
            s = line.decode('utf-8','replace').strip()
            if not s: continue
            if s == 'data: [DONE]':
                print('[DONE]')
                continue
            if s.startswith('data: '):
                try:
                    d = json.loads(s[6:])
                except: continue
                choices = d.get('choices',[])
                if choices:
                    delta = choices[0].get('delta',{})
                    rc = delta.get('reasoning_content')
                    c = delta.get('content')
                    tc = delta.get('tool_calls')
                    fr = choices[0].get('finish_reason')
                    if rc: print('[thinking]', rc[:120])
                    elif c: print('[answer]', c[:120])
                    elif tc: print('[tool_call]', json.dumps(tc, ensure_ascii=False)[:120])
                    elif fr: print('[finish]', fr)
                elif d.get('usage'):
                    print('[usage]', json.dumps(d['usage']))
    except requests.exceptions.ConnectionError:
        print("连接失败 - 代理未启动")
    except Exception as e:
        print("ERROR: {}".format(e))
