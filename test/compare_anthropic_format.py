"""
对比测试：MiMo vs MiniMax 的 Anthropic SSE 响应格式
相同 prompt，逐事件对比结构差异
"""
import sys
import requests
import json
import re

sys.stdout.reconfigure(encoding='utf-8')
LOG_FILE = open("test/compare_result.txt", "w", encoding="utf-8")
_original_print = print
def print(*args, **kwargs):
    _original_print(*args, file=LOG_FILE, flush=True)
    _original_print(*args, **kwargs)

# MiMo 配置
MIMO_URL = "https://token-plan-cn.xiaomimimo.com/v1/messages"
MIMO_KEY = "tp-ct79a60tfi1hbogflmwfpccp7mw50a5bw5ms2lzmln0y06z8"
MIMO_MODEL = "mimo-v2.5-pro"

# MiniMax 配置
MINIMAX_URL = "https://api.minimax.chat/anthropic/v1/messages"
MINIMAX_KEY = "sk-cp-lIKpeqfwsnwDSNBmihis_XvRaYCDXWE8uHfIfEx7s63u-a3Brpa2IltklnsJTk7W0dZ0qx37rj48E1XuZawZIGjqw20iOQQLOt1R1jGRxf2gtN953bPb8Rw"
MINIMAX_MODEL = "MiniMax-M2.7"

COMMON_BODY = {
    "model": "placeholder",
    "max_tokens": 512,
    "stream": True,
    "thinking": {
        "type": "enabled",
        "budget_tokens": 3000,
    },
    "messages": [
        {"role": "user", "content": "1+1=? 简短回答"}
    ],
}


def fetch_sse_events(url, api_key, model):
    """调用 API，返回解析后的 (event_type, data_dict) 列表"""
    body = dict(COMMON_BODY)
    body["model"] = model
    resp = requests.post(url, headers={
        "Content-Type": "application/json",
        "X-Api-Key": api_key,
    }, json=body, stream=True, timeout=(60, 120))

    if resp.status_code != 200:
        return None, resp.status_code, resp.text

    events = []
    current_event = ""
    for line in resp.iter_lines():
        if not line:
            continue
        text = line.decode("utf-8", errors="replace")
        if text.startswith("event: "):
            current_event = text[7:].strip()
        elif text.startswith("data: "):
            try:
                data = json.loads(text[6:])
                events.append((current_event, data))
            except:
                pass

    return events, 200, None


def get_schema(obj, depth=2):
    """递归获取 JSON 对象的 schema（类型结构），忽略具体值"""
    if depth <= 0:
        return type(obj).__name__
    if isinstance(obj, dict):
        return {k: get_schema(v, depth - 1) for k, v in obj.items()}
    elif isinstance(obj, list):
        if len(obj) > 0:
            return [get_schema(obj[0], depth - 1)]
        return []
    elif isinstance(obj, str):
        if len(obj) > 30:
            return f"str({len(obj)}chars)"
        return f"str({repr(obj)})"
    elif isinstance(obj, bool):
        return "bool"
    elif isinstance(obj, int):
        return "int"
    elif isinstance(obj, float):
        return "float"
    elif obj is None:
        return "null"
    return type(obj).__name__


def compare_events(events_a, events_b, name_a, name_b):
    """逐事件对比两个模型的 SSE 结构"""
    print(f"\n{'='*70}")
    print(f"  {name_a}: {len(events_a)} events")
    print(f"  {name_b}: {len(events_b)} events")
    print(f"{'='*70}")

    diffs = []
    max_len = max(len(events_a), len(events_b))

    for i in range(max_len):
        ev_a = events_a[i] if i < len(events_a) else ("(missing)", {})
        ev_b = events_b[i] if i < len(events_b) else ("(missing)", {})

        # 对比 event type
        type_match = ev_a[0] == ev_b[0]

        # 对比 data schema
        schema_a = get_schema(ev_a[1])
        schema_b = get_schema(ev_b[1])
        schema_match = schema_a == schema_b

        # 对比 data keys
        keys_a = set(ev_a[1].keys()) if isinstance(ev_a[1], dict) else set()
        keys_b = set(ev_b[1].keys()) if isinstance(ev_b[1], dict) else set()
        keys_only_a = keys_a - keys_b
        keys_only_b = keys_b - keys_a

        if not type_match or not schema_match or keys_only_a or keys_only_b:
            diffs.append(i)
            print(f"\n--- Event #{i} ---")
            if not type_match:
                print(f"  EVENT TYPE: {name_a}=[{ev_a[0]}] vs {name_b}=[{ev_b[0]}]  *** MISMATCH ***")
            else:
                print(f"  EVENT TYPE: [{ev_a[0]}]  OK")

            if keys_only_a:
                print(f"  KEYS only in {name_a}: {keys_only_a}")
            if keys_only_b:
                print(f"  KEYS only in {name_b}: {keys_only_b}")

            if not schema_match:
                print(f"  SCHEMA {name_a}: {json.dumps(schema_a, ensure_ascii=False, default=str)[:120]}")
                print(f"  SCHEMA {name_b}: {json.dumps(schema_b, ensure_ascii=False, default=str)[:120]}")

            # 打印具体值的差异
            data_a = ev_a[1] if isinstance(ev_a[1], dict) else {}
            data_b = ev_b[1] if isinstance(ev_b[1], dict) else {}
            all_keys = (keys_a | keys_b) - {"usage"}
            for k in sorted(all_keys):
                va = data_a.get(k, "(absent)")
                vb = data_b.get(k, "(absent)")
                if va != vb:
                    a_str = json.dumps(va, ensure_ascii=False, default=str)[:100]
                    b_str = json.dumps(vb, ensure_ascii=False, default=str)[:100]
                    print(f"    ['{k}']: {name_a}={a_str}")
                    print(f"    ['{k}']: {name_b}={b_str}")

    if not diffs:
        print("\n  >>> 所有事件结构完全一致！格式无差异。<<<")
    else:
        print(f"\n  >>> 共 {len(diffs)} 个事件有差异 <<<")

    return len(diffs) == 0


# ============================================================
# 执行对比
# ============================================================
print("正在调用 MiMo...")
mimo_events, mimo_status, mimo_err = fetch_sse_events(MIMO_URL, MIMO_KEY, MIMO_MODEL)
print(f"正在调用 MiniMax...")
minimax_events, minimax_status, minimax_err = fetch_sse_events(MINIMAX_URL, MINIMAX_KEY, MINIMAX_MODEL)

if mimo_status != 200:
    print(f"MiMo 错误 HTTP {mimo_status}: {mimo_err[:300]}")
    sys.exit(1)
if minimax_status != 200:
    print(f"MiniMax 错误 HTTP {minimax_status}: {minimax_err[:300]}")
    sys.exit(1)

# 保存原始事件
with open("test/mimo_raw_events.json", "w", encoding="utf-8") as f:
    json.dump([(e, d) for e, d in mimo_events], f, ensure_ascii=False, indent=2)
with open("test/minimax_raw_events.json", "w", encoding="utf-8") as f:
    json.dump([(e, d) for e, d in minimax_events], f, ensure_ascii=False, indent=2)

# 逐事件对比
identical = compare_events(minimax_events, mimo_events, "MiniMax", "MiMo")

print(f"\n{'='*70}")
print(f"总结: {'格式完全一致' if identical else '存在结构差异，详见上方'}")
print(f"原始数据已保存: test/mimo_raw_events.json / test/minimax_raw_events.json")
print(f"{'='*70}")
