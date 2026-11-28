import sys
sys.path.insert(0, 'f:/Project/test/minimax')
from minimax_proxy_openai import ThinkingParser, THINK_START, THINK_END

# 模拟请求5的上游数据流
chunk1 = THINK_START + "\nThe user is asking me to say the"
chunk2 = " word \"西瓜\" (which means \"watermelon\" in Chinese). This is a simple request. Let me respond appropriately.\n" + THINK_END + "\n西瓜 🍉"

print("测试 ThinkingParser...")
print("=" * 60)
print(f"THINK_START: {repr(THINK_START)}")
print(f"THINK_END: {repr(THINK_END)}")
print(f"Chunk1: {repr(chunk1)}")
print(f"Chunk2: {repr(chunk2)}")
print("=" * 60)

parser = ThinkingParser()

# 处理第一个chunk
print("\n处理 Chunk1:")
results1 = parser.feed(chunk1)
for type, text in results1:
    print(f"  {type}: {repr(text)}")

# 处理第二个chunk
print("\n处理 Chunk2:")
results2 = parser.feed(chunk2)
for type, text in results2:
    print(f"  {type}: {repr(text)}")

# flush
print("\nFlush:")
results3 = parser.flush()
for type, text in results3:
    print(f"  {type}: {repr(text)}")

print("\n" + "=" * 60)
# 统计思考内容和正文内容
thinking_parts = []
text_parts = []
for type, text in results1 + results2 + results3:
    if type == "thinking":
        thinking_parts.append(text)
    elif type == "text":
        text_parts.append(text)

print(f"思考内容总长度: {len(''.join(thinking_parts))}")
print(f"思考内容: {repr(''.join(thinking_parts))}")
print(f"正文内容总长度: {len(''.join(text_parts))}")
print(f"正文内容: {repr(''.join(text_parts))}")

if "西瓜" in ''.join(text_parts):
    print("✅ 正文内容包含关键词'西瓜'")
else:
    print("❌ 正文内容不包含关键词'西瓜'")