"""测试 MiniMax 多轮对话中 thinking 字段是否必须回传"""
import sys
import requests
import json

sys.stdout.reconfigure(encoding='utf-8')

API_KEY = "sk-cp-lIKpeqfwsnwDSNBmihis_XvRaYCDXWE8uHfIfEx7s63u-a3Brpa2IltklnsJTk7W0dZ0qx37rj48E1XuZawZIGjqw20iOQQLOt1R1jGRxf2gtN953bPb8Rw"
URL = "https://api.minimax.chat/anthropic/v1/messages"

def call_api(messages, thinking_config=None, label=""):
    """非流式调用，方便检查完整响应"""
    body = {
        "model": "MiniMax-M2.7",
        "max_tokens": 1024,
        "messages": messages,
    }
    if thinking_config:
        body["thinking"] = thinking_config
    else:
        body["stream"] = False  # 非流式

    print(f"\n{'='*60}")
    print(f"测试: {label}")
    print(f"  消息数: {len(messages)}")
    print(f"  thinking配置: {'有' if thinking_config else '无'}")
    print(f"  assistant内容块: ", end="")
    for i, m in enumerate(messages):
        if m["role"] == "assistant":
            blocks = m.get("content", [])
            types = [b.get("type", "?") for b in blocks] if isinstance(blocks, list) else ["str"]
            print(f"msg[{i}]:{types} ", end="")
    print()

    resp = requests.post(URL, headers={
        "Content-Type": "application/json",
        "X-Api-Key": API_KEY,
    }, json=body, timeout=(60, 120))

    print(f"  HTTP Status: {resp.status_code}")
    if resp.status_code != 200:
        try:
            err = resp.json()
            print(f"  错误: {json.dumps(err, ensure_ascii=False)[:300]}")
        except:
            print(f"  错误: {resp.text[:300]}")
    else:
        data = resp.json()
        content = data.get("content", [])
        types = [b.get("type", "?") for b in content]
        print(f"  响应content类型: {types}")
        stop = data.get("stop_reason")
        print(f"  stop_reason: {stop}")
        return data
    return None


# ============================================================
# 第1轮：开启 thinking，获取完整响应
# ============================================================
print(">>> 第1轮：正常请求 (开启thinking)")
r1 = call_api(
    messages=[{"role": "user", "content": "你好，简单回答即可"}],
    thinking_config={"type": "enabled", "budget_tokens": 5000},
    label="第1轮-正常thinking请求",
)

if not r1:
    print("第1轮失败，无法继续测试")
    sys.exit(1)

print(f"\n第1轮响应的content块:")
for i, block in enumerate(r1.get("content", [])):
    t = block.get("type")
    if t == "thinking":
        print(f"  [{i}] type=thinking, thinking长度={len(block.get('thinking',''))}, has_signature={'signature' in block}")
    elif t == "text":
        print(f"  [{i}] type=text, text={block.get('text','')[:80]}")

# ============================================================
# 第2轮A：回传完整 assistant 消息（含 thinking 块）
# ============================================================
print("\n>>> 第2轮A：回传完整assistant (含thinking)")
call_api(
    messages=[
        {"role": "user", "content": "你好，简单回答即可"},
        {"role": "assistant", "content": r1["content"]},  # 完整回传
        {"role": "user", "content": "1+1=?"},
    ],
    thinking_config={"type": "enabled", "budget_tokens": 5000},
    label="第2轮A-完整回传thinking",
)

# ============================================================
# 第2轮B：回传 assistant 消息但【去掉 thinking 块】
# ============================================================
print("\n>>> 第2轮B：回传assistant但【去掉thinking块】")
content_no_thinking = [b for b in r1["content"] if b.get("type") != "thinking"]
print(f"  去掉thinking后剩余块: {[b.get('type') for b in content_no_thinking]}")

call_api(
    messages=[
        {"role": "user", "content": "你好，简单回答即可"},
        {"role": "assistant", "content": content_no_thinking},  # 去掉thinking
        {"role": "user", "content": "1+1=?"},
    ],
    thinking_config={"type": "enabled", "budget_tokens": 5000},
    label="第2轮B-去掉thinking块",
)

# ============================================================
# 第2轮C：回传 assistant 消息但【去掉 thinking 块】，也不开 thinking
# ============================================================
print("\n>>> 第2轮C：去掉thinking块 + 关闭thinking参数")
call_api(
    messages=[
        {"role": "user", "content": "你好，简单回答即可"},
        {"role": "assistant", "content": content_no_thinking},
        {"role": "user", "content": "1+1=?"},
    ],
    thinking_config=None,
    label="第2轮C-去掉thinking块+关闭thinking",
)

# ============================================================
# 第2轮D：只回传 text（字符串形式，非content数组）
# ============================================================
print("\n>>> 第2轮D：assistant用纯文本字符串（非content数组）")
text_only = next((b["text"] for b in r1["content"] if b.get("type") == "text"), "...")
call_api(
    messages=[
        {"role": "user", "content": "你好，简单回答即可"},
        {"role": "assistant", "content": text_only},
        {"role": "user", "content": "1+1=?"},
    ],
    thinking_config={"type": "enabled", "budget_tokens": 5000},
    label="第2轮D-assistant纯文本字符串",
)

print("\n" + "="*60)
print("测试完成")
