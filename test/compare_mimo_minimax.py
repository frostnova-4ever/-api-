"""
三组对比测试:
  1. MiMo    → OpenAI 格式   (/v1/chat/completions)
  2. MiniMax → OpenAI 格式   (/v1/chat/completions)
  3. MiniMax → Anthropic 格式 (/anthropic/v1/messages)

重点对比 1 vs 2 的 OpenAI 格式差异
"""
import sys
import os
import json
import requests

sys.stdout.reconfigure(encoding="utf-8")

# MiMo 配置
MIMO_KEY = "tp-ct79a60tfi1hbogflmwfpccp7mw50a5bw5ms2lzmln0y06z8"
MIMO_MODEL = "mimo-v2.5-pro"

# MiniMax 配置
MINIMAX_KEY = "sk-cp-lIKpeqfwsnwDSNBmihis_XvRaYCDXWE8uHfIfEx7s63u-a3Brpa2IltklnsJTk7W0dZ0qx37rj48E1XuZawZIGjqw20iOQQLOt1R1jGRxf2gtN953bPb8Rw"
MINIMAX_MODEL = "MiniMax-M2.7"

QUESTION = "1+1等于几？用一句话回答。"

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "compare_output")
os.makedirs(OUTPUT_DIR, exist_ok=True)


def call_openai(name, url, key, model, question, extra_body=None):
    """调用 OpenAI 格式端点"""
    log_path = os.path.join(OUTPUT_DIR, "{}_raw.txt".format(name))
    lines = []

    print("\n[{}] 调用 {} ...".format(name, url))
    print("  model={} stream=True".format(model))

    body = {
        "model": model,
        "max_tokens": 1024,
        "stream": True,
        "messages": [{"role": "user", "content": question}],
    }
    if extra_body:
        body.update(extra_body)

    try:
        resp = requests.post(
            url,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer {}".format(key),
            },
            json=body,
            stream=True,
            timeout=(30, 120),
        )

        print("  HTTP Status: {}".format(resp.status_code))

        if resp.status_code != 200:
            error = resp.text[:500]
            print("  ERROR: {}".format(error))
            lines.append("HTTP {} - {}".format(resp.status_code, error))
            with open(log_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            return lines, resp.status_code

        buf = ""
        for chunk in resp.iter_content(chunk_size=1, decode_unicode=True):
            if chunk:
                buf += chunk
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    line = line.rstrip("\r")
                    lines.append(line)
                    # 只打印前3行和后3行，中间用 ... 省略
                    if len(lines) <= 3 or line.strip().startswith("data: [DONE]"):
                        print("  > {}".format(line[:200]))

        # 省略提示
        if len(lines) > 6:
            print("  > ... (共{}行, 中间省略) ...".format(len(lines)))
            print("  > {}".format(lines[-1][:200]))

    except Exception as e:
        print("  EXCEPTION: {}".format(e))
        lines.append("EXCEPTION: {}".format(e))

    with open(log_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print("  共 {} 行, 已保存到 {}".format(len(lines), log_path))
    return lines, resp.status_code


def call_anthropic(name, url, key, model, question):
    """调用 Anthropic 格式端点"""
    log_path = os.path.join(OUTPUT_DIR, "{}_raw.txt".format(name))
    lines = []

    print("\n[{}] 调用 {} ...".format(name, url))
    print("  model={} stream=True thinking=enabled".format(model))

    try:
        resp = requests.post(
            url,
            headers={
                "Content-Type": "application/json",
                "X-Api-Key": key,
                "anthropic-version": "2023-06-01",
            },
            json={
                "model": model,
                "max_tokens": 1024,
                "stream": True,
                "thinking": {"type": "enabled", "budget_tokens": 5000},
                "messages": [{"role": "user", "content": question}],
            },
            stream=True,
            timeout=(30, 120),
        )

        print("  HTTP Status: {}".format(resp.status_code))

        if resp.status_code != 200:
            error = resp.text[:500]
            print("  ERROR: {}".format(error))
            lines.append("HTTP {} - {}".format(resp.status_code, error))
            with open(log_path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            return lines, resp.status_code

        buf = ""
        for chunk in resp.iter_content(chunk_size=1, decode_unicode=True):
            if chunk:
                buf += chunk
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    line = line.rstrip("\r")
                    lines.append(line)
                    if len(lines) <= 3 or "message_stop" in line:
                        print("  > {}".format(line[:200]))

        if len(lines) > 6:
            print("  > ... (共{}行) ...".format(len(lines)))
            print("  > {}".format(lines[-1][:200]))

    except Exception as e:
        print("  EXCEPTION: {}".format(e))
        lines.append("EXCEPTION: {}".format(e))

    with open(log_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print("  共 {} 行, 已保存到 {}".format(len(lines), log_path))
    return lines, resp.status_code


def extract_first_chunks(lines, count=5):
    """提取前N个 data: 行的完整JSON"""
    chunks = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("data: ") and stripped != "data: [DONE]":
            try:
                chunks.append(json.loads(stripped[6:]))
            except json.JSONDecodeError:
                chunks.append({"_raw": stripped[:200]})
            if len(chunks) >= count:
                break
    return chunks


def extract_last_chunks(lines, count=3):
    """提取最后N个 data: 行"""
    chunks = []
    for line in reversed(lines):
        stripped = line.strip()
        if stripped.startswith("data: ") and stripped != "data: [DONE]":
            try:
                chunks.append(json.loads(stripped[6:]))
            except json.JSONDecodeError:
                chunks.append({"_raw": stripped[:200]})
            if len(chunks) >= count:
                break
    chunks.reverse()
    return chunks


def analyze_openai(name, lines):
    """分析 OpenAI 格式响应"""
    report_path = os.path.join(OUTPUT_DIR, "{}_analysis.txt".format(name))
    chunks = []
    thinking_parts = []
    answer_parts = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("data: ") and stripped != "data: [DONE]":
            try:
                data = json.loads(stripped[6:])
                chunks.append(data)

                if "choices" in data and data["choices"]:
                    delta = data["choices"][0].get("delta", {})
                    rc = delta.get("reasoning_content")
                    if rc:
                        thinking_parts.append(rc)
                    c = delta.get("content")
                    if c:
                        answer_parts.append(c)
            except json.JSONDecodeError:
                pass

    first = extract_first_chunks(lines, 3)
    last = extract_last_chunks(lines, 2)

    all_delta_keys = set()
    top_keys = set()
    for chunk in chunks:
        top_keys.update(chunk.keys())
        if "choices" in chunk and chunk["choices"]:
            all_delta_keys.update(chunk["choices"][0].get("delta", {}).keys())

    has_reasoning = "reasoning_content" in all_delta_keys
    has_thinking_text = len(thinking_parts) > 0
    has_answer = len(answer_parts) > 0

    # 检查特殊字段
    first_chunk = chunks[0] if chunks else {}
    last_chunk = chunks[-1] if chunks else {}
    finish_reason = None
    if "choices" in last_chunk and last_chunk["choices"]:
        finish_reason = last_chunk["choices"][0].get("finish_reason")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("=== {} OpenAI 格式分析 ===\n\n".format(name))
        f.write("--- 第一个 chunk 完整 JSON ---\n")
        f.write(json.dumps(first_chunk, indent=2, ensure_ascii=False) + "\n\n")
        f.write("--- 最后一个 chunk 完整 JSON ---\n")
        f.write(json.dumps(last_chunk, indent=2, ensure_ascii=False) + "\n\n")
        f.write("--- 统计 ---\n")
        f.write("  总 chunk 数: {}\n".format(len(chunks)))
        f.write("  顶层 keys: {}\n".format(sorted(top_keys)))
        f.write("  delta keys: {}\n".format(sorted(all_delta_keys)))
        f.write("  finish_reason: {}\n".format(finish_reason))
        f.write("  有 reasoning_content 字段: {}\n".format(has_reasoning))
        f.write("  有推理文本: {}\n".format(has_thinking_text))
        f.write("  推理长度: {}字\n".format(len("".join(thinking_parts))))
        f.write("  有回答: {}\n".format(has_answer))
        f.write("  回答: {}\n".format("".join(answer_parts)[:100]))
        f.write("\n--- 推理内容前200字 ---\n")
        f.write("  " + "".join(thinking_parts)[:200] + "\n")

    result = {
        "name": name,
        "chunk_count": len(chunks),
        "top_keys": sorted(top_keys),
        "delta_keys": sorted(all_delta_keys),
        "finish_reason": finish_reason,
        "has_reasoning_field": has_reasoning,
        "has_thinking_text": has_thinking_text,
        "thinking_len": len("".join(thinking_parts)),
        "has_answer": has_answer,
        "answer": "".join(answer_parts)[:100],
        "first_chunk": first_chunk,
        "last_chunk": last_chunk,
    }

    print("  chunks: {}  delta_keys: {}  reasoning: {}  answer: {}".format(
        len(chunks), sorted(all_delta_keys), has_thinking_text, has_answer))
    print("  分析已保存到 {}".format(report_path))
    return result


def analyze_anthropic(name, lines):
    """分析 Anthropic 格式响应"""
    report_path = os.path.join(OUTPUT_DIR, "{}_analysis.txt".format(name))
    events = []
    event_type = ""
    thinking_parts = []
    answer_parts = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("event: "):
            event_type = stripped[7:].strip()
            events.append({"event": event_type})
            continue
        if stripped.startswith("data: "):
            try:
                data = json.loads(stripped[6:])
                events[-1]["data_keys"] = list(data.keys())

                if event_type == "content_block_delta":
                    dt = data.get("delta", {}).get("type", "")
                    if dt == "thinking_delta":
                        thinking_parts.append(data["delta"].get("thinking", ""))
                    elif dt == "text_delta":
                        answer_parts.append(data["delta"].get("text", ""))

                events[-1]["data_type"] = data.get("type", "")
            except json.JSONDecodeError:
                pass

    has_thinking = len(thinking_parts) > 0
    has_answer = len(answer_parts) > 0
    event_types = [e.get("event") for e in events]

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("=== {} Anthropic 格式分析 ===\n\n".format(name))
        f.write("--- 事件序列 ---\n")
        for e in events:
            f.write("  event: {}  data_keys: {}\n".format(
                e.get("event", "?"), e.get("data_keys", [])))
        f.write("\n--- 统计 ---\n")
        f.write("  事件类型序列: {}\n".format(event_types))
        f.write("  有推理: {}\n".format(has_thinking))
        f.write("  推理长度: {}字\n".format(len("".join(thinking_parts))))
        f.write("  有回答: {}\n".format(has_answer))
        f.write("  回答: {}\n".format("".join(answer_parts)[:100]))

    print("  events: {}  types: {}  thinking: {}  answer: {}".format(
        len(events), list(set(event_types)), has_thinking, has_answer))
    print("  分析已保存到 {}".format(report_path))
    return {
        "name": name,
        "event_count": len(events),
        "event_types": list(set(event_types)),
        "has_thinking_text": has_thinking,
        "thinking_len": len("".join(thinking_parts)),
        "has_answer": has_answer,
        "answer": "".join(answer_parts)[:100],
    }


def write_report(mimo_openai, minimax_openai, minimax_anthropic):
    """生成三组对比报告"""
    report_path = os.path.join(OUTPUT_DIR, "comparison.txt")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("=" * 70 + "\n")
        f.write("三组格式对比报告\n")
        f.write("=" * 70 + "\n\n")

        f.write("=" * 70 + "\n")
        f.write("1. MiMo (OpenAI 格式)\n")
        f.write("=" * 70 + "\n")
        f.write("  chunks: {}\n".format(mimo_openai["chunk_count"]))
        f.write("  顶层 keys: {}\n".format(mimo_openai["top_keys"]))
        f.write("  delta keys: {}\n".format(mimo_openai["delta_keys"]))
        f.write("  finish_reason: {}\n".format(mimo_openai["finish_reason"]))
        f.write("  reasoning_content字段: {}\n".format(mimo_openai["has_reasoning_field"]))
        f.write("  推理文本: {} ({}字)\n".format(mimo_openai["has_thinking_text"], mimo_openai["thinking_len"]))
        f.write("  回答: {}\n".format(mimo_openai["answer"]))
        f.write("  第一个chunk:\n")
        f.write("  {}\n".format(json.dumps(mimo_openai["first_chunk"], indent=4, ensure_ascii=False)))

        f.write("\n" + "=" * 70 + "\n")
        f.write("2. MiniMax (OpenAI 格式)\n")
        f.write("=" * 70 + "\n")
        f.write("  chunks: {}\n".format(minimax_openai["chunk_count"]))
        f.write("  顶层 keys: {}\n".format(minimax_openai["top_keys"]))
        f.write("  delta keys: {}\n".format(minimax_openai["delta_keys"]))
        f.write("  finish_reason: {}\n".format(minimax_openai["finish_reason"]))
        f.write("  reasoning_content字段: {}\n".format(minimax_openai["has_reasoning_field"]))
        f.write("  推理文本: {} ({}字)\n".format(minimax_openai["has_thinking_text"], minimax_openai["thinking_len"]))
        f.write("  回答: {}\n".format(minimax_openai["answer"]))
        f.write("  第一个chunk:\n")
        f.write("  {}\n".format(json.dumps(minimax_openai["first_chunk"], indent=4, ensure_ascii=False)))

        f.write("\n" + "=" * 70 + "\n")
        f.write("3. MiniMax (Anthropic 格式)\n")
        f.write("=" * 70 + "\n")
        f.write("  events: {}\n".format(minimax_anthropic["event_count"]))
        f.write("  event_types: {}\n".format(minimax_anthropic["event_types"]))
        f.write("  推理文本: {} ({}字)\n".format(minimax_anthropic["has_thinking_text"], minimax_anthropic["thinking_len"]))
        f.write("  回答: {}\n".format(minimax_anthropic["answer"]))

        # 重点：OpenAI 格式差异
        f.write("\n" + "=" * 70 + "\n")
        f.write("*** 关键对比: MiMo vs MiniMax OpenAI 格式差异 ***\n")
        f.write("=" * 70 + "\n\n")

        a, b = mimo_openai, minimax_openai

        f.write("[1] 顶层 keys 差异:\n")
        f.write("  MiMo:    {}\n".format(a["top_keys"]))
        f.write("  MiniMax: {}\n".format(b["top_keys"]))
        only_a = set(a["top_keys"]) - set(b["top_keys"])
        only_b = set(b["top_keys"]) - set(a["top_keys"])
        common = set(a["top_keys"]) & set(b["top_keys"])
        if only_a:
            f.write("  >> MiMo 独有: {}\n".format(sorted(only_a)))
        if only_b:
            f.write("  >> MiniMax 独有: {}\n".format(sorted(only_b)))
        if common:
            f.write("  >> 共有: {}\n".format(sorted(common)))
        if not only_a and not only_b:
            f.write("  >> 完全一致!\n")

        f.write("\n[2] delta keys 差异:\n")
        f.write("  MiMo:    {}\n".format(a["delta_keys"]))
        f.write("  MiniMax: {}\n".format(b["delta_keys"]))
        only_a = set(a["delta_keys"]) - set(b["delta_keys"])
        only_b = set(b["delta_keys"]) - set(a["delta_keys"])
        common = set(a["delta_keys"]) & set(b["delta_keys"])
        if only_a:
            f.write("  >> MiMo 独有: {}\n".format(sorted(only_a)))
        if only_b:
            f.write("  >> MiniMax 独有: {}\n".format(sorted(only_b)))
        if common:
            f.write("  >> 共有: {}\n".format(sorted(common)))
        if not only_a and not only_b:
            f.write("  >> 完全一致!\n")

        f.write("\n[3] finish_reason:\n")
        f.write("  MiMo:    {}\n".format(a["finish_reason"]))
        f.write("  MiniMax: {}\n".format(b["finish_reason"]))
        f.write("  >> {}!\n".format("一致" if a["finish_reason"] == b["finish_reason"] else "不同"))

        f.write("\n[4] reasoning_content:\n")
        f.write("  MiMo:    field={}  text={}\n".format(a["has_reasoning_field"], a["has_thinking_text"]))
        f.write("  MiniMax: field={}  text={}\n".format(b["has_reasoning_field"], b["has_thinking_text"]))
        if a["has_reasoning_field"] != b["has_reasoning_field"]:
            f.write("  >> [!!] 字段存在性不同!\n")
        elif a["has_thinking_text"] != b["has_thinking_text"]:
            f.write("  >> [!!] 有字段但一个有文本一个没有!\n")
        else:
            f.write("  >> 一致\n")

        f.write("\n[5] 回答内容:\n")
        f.write("  MiMo:    {}\n".format(repr(a["answer"])))
        f.write("  MiniMax: {}\n".format(repr(b["answer"])))

        # MiniMax OpenAI 第一个 chunk 详情
        fc = minimax_openai["first_chunk"]
        f.write("\n[6] MiniMax OpenAI 第一个chunk完整结构:\n")
        f.write(json.dumps(fc, indent=2, ensure_ascii=False) + "\n")

        # MiniMax OpenAI 最后一个 chunk 详情
        lc = minimax_openai["last_chunk"]
        f.write("\n[7] MiniMax OpenAI 最后一个chunk完整结构:\n")
        f.write(json.dumps(lc, indent=2, ensure_ascii=False) + "\n")

    print("\n对比报告已保存到 {}".format(report_path))
    return report_path


if __name__ == "__main__":
    print("=" * 60)
    print("三组格式对比测试")
    print("问题: {}".format(QUESTION))
    print("=" * 60)

    # 1. MiMo OpenAI
    mimo_lines, mimo_status = call_openai(
        "MiMo_OpenAI",
        "https://token-plan-cn.xiaomimimo.com/v1/chat/completions",
        MIMO_KEY, MIMO_MODEL, QUESTION,
    )
    mimo_result = analyze_openai("MiMo_OpenAI", mimo_lines) if mimo_status == 200 else {"name": "MiMo_OpenAI", "error": True}

    print("\n" + "-" * 60)

    # 2. MiniMax OpenAI
    minimax_oai_lines, minimax_oai_status = call_openai(
        "MiniMax_OpenAI",
        "https://api.minimax.chat/v1/chat/completions",
        MINIMAX_KEY, MINIMAX_MODEL, QUESTION,
    )
    minimax_oai_result = analyze_openai("MiniMax_OpenAI", minimax_oai_lines) if minimax_oai_status == 200 else {"name": "MiniMax_OpenAI", "error": True}

    print("\n" + "-" * 60)

    # 3. MiniMax Anthropic
    minimax_ant_lines, minimax_ant_status = call_anthropic(
        "MiniMax_Anthropic",
        "https://api.minimax.chat/anthropic/v1/messages",
        MINIMAX_KEY, MINIMAX_MODEL, QUESTION,
    )
    minimax_ant_result = analyze_anthropic("MiniMax_Anthropic", minimax_ant_lines) if minimax_ant_status == 200 else {"name": "MiniMax_Anthropic", "error": True}

    # 报告
    if not mimo_result.get("error") and not minimax_oai_result.get("error"):
        report = write_report(mimo_result, minimax_oai_result, minimax_ant_result)
        print("\n" + "=" * 60)
        with open(report, "r", encoding="utf-8") as f:
            print(f.read())
    else:
        print("\n某个API调用失败，无法生成完整对比报告")
