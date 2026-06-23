"""测试 MiniMax Anthropic API 的 thinking 推理格式"""
import sys
import requests
import json

sys.stdout.reconfigure(encoding='utf-8')

API_KEY = "sk-cp-lIKpeqfwsnwDSNBmihis_XvRaYCDXWE8uHfIfEx7s63u-a3Brpa2IltklnsJTk7W0dZ0qx37rj48E1XuZawZIGjqw20iOQQLOt1R1jGRxf2gtN953bPb8Rw"

resp = requests.post(
    "https://api.minimax.chat/anthropic/v1/messages",
    headers={
        "Content-Type": "application/json",
        "X-Api-Key": API_KEY,
    },
    json={
        "model": "MiniMax-M2.7",
        "max_tokens": 1024,
        "stream": True,
        "thinking": {
            "type": "enabled",
            "budget_tokens": 5000,
        },
        "messages": [
            {"role": "user", "content": "1+1=? just answer with thinking"}
        ],
    },
    stream=True,
    timeout=(60, 120),
)

print(f"HTTP Status: {resp.status_code}")
print("=" * 60)

if resp.status_code != 200:
    print(resp.text)
    sys.exit(1)

has_thinking = False
has_thinking_delta = False
has_reasoning_content = False
has_text_delta = False

for line in resp.iter_lines():
    if not line:
        print()
        continue
    text = line.decode("utf-8", errors="replace")
    print(text)

    if '"thinking"' in text:
        has_thinking = True
    if 'thinking_delta' in text:
        has_thinking_delta = True
    if 'reasoning_content' in text:
        has_reasoning_content = True
    if 'text_delta' in text:
        has_text_delta = True

print("=" * 60)
print(f"\n分析结果:")
print(f"  thinking block:        {'有' if has_thinking else '无'}")
print(f"  thinking_delta:        {'有' if has_thinking_delta else '无'}")
print(f"  reasoning_content:     {'有' if has_reasoning_content else '无'}")
print(f"  text_delta:            {'有' if has_text_delta else '无'}")
print()
if has_thinking_delta:
    print("=> MiniMax 使用 Anthropic 标准 thinking_delta 格式")
elif has_reasoning_content:
    print("=> MiniMax 使用 OpenAI 风格 reasoning_content 格式")
else:
    print("=> 未检测到推理内容")
