"""
模拟 IDE 多轮对话测试
7081: MiniMax OpenAI 代理 (接收 OpenAI 格式, 输出 MiMo 风格)

测试流程:
  Round 1: 简单问题 → 纯文本回答
  Round 2: 追问 → 多轮对话 (带历史 assistant 消息)
  Round 3: 触发工具调用 → assistant 带 tool_calls 回答
  Round 4: 工具结果回传 → 完成闭环
"""
import sys
import os
import json
import requests

sys.stdout.reconfigure(encoding="utf-8")

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "compare_output")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# MiniMax OpenAI 代理
PROXIES = {
    "MiniMax_7081": {
        "url": "http://localhost:7081/v1/chat/completions",
        "headers": {
            "Content-Type": "application/json",
            "Authorization": "Bearer test-key",
        },
        "format": "openai",
    },
}


def call_and_parse(proxy_name, proxy_cfg, messages, tools=None):
    """调用代理并解析流式响应 (OpenAI 格式)"""
    url = proxy_cfg["url"]
    headers = dict(proxy_cfg["headers"])

    body = {
        "model": "MiniMax-M2.7",
        "max_tokens": 4096,
        "stream": True,
        "messages": messages,
    }
    if tools:
        body["tools"] = tools

    result = {
        "thinking": [],
        "text": [],
        "tool_calls": [],
        "finish": None,
        "usage": None,
        "raw_chunks": [],
        "ok": False,
    }

    print("  [{}] POST {} ({}条消息)...".format(proxy_name, url, len(messages)))

    try:
        resp = requests.post(url, headers=headers, json=body, stream=True, timeout=(30, 120))
        print("  [{}] HTTP {}".format(proxy_name, resp.status_code))

        if resp.status_code != 200:
            result["error"] = resp.text[:500]
            print("  [{}] ERROR: {}".format(proxy_name, result["error"][:200]))
            return result

        buf = ""
        for chunk in resp.iter_content(chunk_size=1, decode_unicode=True):
            if not chunk:
                continue
            buf += chunk
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                line = line.strip()

                if not line or line == "data: [DONE]":
                    continue

                if not line.startswith("data: "):
                    continue

                try:
                    data = json.loads(line[6:])
                except json.JSONDecodeError:
                    continue

                result["raw_chunks"].append(data)

                choices = data.get("choices", [])
                if choices:
                    delta = choices[0].get("delta", {})
                    rc = delta.get("reasoning_content")
                    if rc:
                        result["thinking"].append(rc)
                    c = delta.get("content")
                    if c:
                        result["text"].append(c)
                    tc = delta.get("tool_calls")
                    if tc:
                        result["tool_calls"].extend(tc)
                    fr = choices[0].get("finish_reason")
                    if fr:
                        result["finish"] = fr
                if data.get("usage") and not choices:
                    result["usage"] = data["usage"]

        result["ok"] = True

    except Exception as e:
        result["error"] = str(e)
        print("  [{}] EXCEPTION: {}".format(proxy_name, e))

    thinking_text = "".join(result["thinking"])
    answer_text = "".join(result["text"])
    print("  [{}] thinking={}字  answer={}字  finish={}  tools={}".format(
        proxy_name, len(thinking_text), len(answer_text),
        result["finish"], len(result["tool_calls"])))

    return result


def run_test_suite(proxy_name, proxy_cfg):
    """对单个代理运行完整多轮对话测试"""
    results = {}
    fmt = proxy_cfg["format"]

    # ============ Round 1: 简单问题 ============
    print("\n--- Round 1: 简单问题 ---")
    round1_msgs = [{"role": "user", "content": "1+1等于几？"}]
    r1 = call_and_parse(proxy_name, proxy_cfg, round1_msgs)
    results["round1"] = r1

    if not r1["ok"]:
        print("  !! Round 1 失败，终止测试")
        return results

    # 保存 assistant 回答用于下一轮
    assistant_text_1 = "".join(r1["text"])
    assistant_thinking_1 = "".join(r1["thinking"])

    # ============ Round 2: 追问 (多轮) ============
    print("\n--- Round 2: 追问 (多轮) ---")
    if fmt == "anthropic":
        # Anthropic: assistant 消息是 content 数组
        round2_msgs = [
            {"role": "user", "content": "1+1等于几？"},
            {"role": "assistant", "content": assistant_text_1},
            {"role": "user", "content": "那2+2呢？"},
        ]
    else:
        # OpenAI: assistant 消息带 content + reasoning_content
        round2_msgs = [
            {"role": "user", "content": "1+1等于几？"},
            {"role": "assistant", "content": assistant_text_1, "reasoning_content": assistant_thinking_1},
            {"role": "user", "content": "那2+2呢？"},
        ]

    r2 = call_and_parse(proxy_name, proxy_cfg, round2_msgs)
    results["round2"] = r2

    if not r2["ok"]:
        print("  !! Round 2 失败，终止测试")
        return results

    assistant_text_2 = "".join(r2["text"])
    assistant_thinking_2 = "".join(r2["thinking"])

    # ============ Round 3: 带工具调用 ============
    print("\n--- Round 3: 工具调用 ---")
    tools_openai = [
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "获取指定城市的天气",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "city": {"type": "string", "description": "城市名"},
                    },
                    "required": ["city"],
                },
            },
        }
    ]
    tools_anthropic = [
        {
            "name": "get_weather",
            "description": "获取指定城市的天气",
            "input_schema": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "城市名"},
                },
                "required": ["city"],
            },
        }
    ]

    if fmt == "anthropic":
        round3_msgs = [
            {"role": "user", "content": "1+1等于几？"},
            {"role": "assistant", "content": assistant_text_1},
            {"role": "user", "content": "那2+2呢？"},
            {"role": "assistant", "content": assistant_text_2},
            {"role": "user", "content": "帮我查一下北京今天的天气"},
        ]
        r3 = call_and_parse(proxy_name, proxy_cfg, round3_msgs, tools=tools_anthropic)
    else:
        round3_msgs = [
            {"role": "user", "content": "1+1等于几？"},
            {"role": "assistant", "content": assistant_text_1, "reasoning_content": assistant_thinking_1},
            {"role": "user", "content": "那2+2呢？"},
            {"role": "assistant", "content": assistant_text_2, "reasoning_content": assistant_thinking_2},
            {"role": "user", "content": "帮我查一下北京今天的天气"},
        ]
        r3 = call_and_parse(proxy_name, proxy_cfg, round3_msgs, tools=tools_openai)

    results["round3"] = r3

    # ============ Round 4: 工具结果回传 (完成闭环) ============
    if r3["ok"] and r3["tool_calls"]:
        print("\n--- Round 4: 工具结果回传 ---")
        tool_call = r3["tool_calls"][0]
        tool_name = tool_call.get("function", {}).get("name", "") if fmt == "openai" else ""
        tool_id = tool_call.get("id", "") if fmt == "openai" else ""
        tool_args = tool_call.get("function", {}).get("arguments", "{}") if fmt == "openai" else "{}"

        if fmt == "anthropic":
            # Anthropic: tool_use block → tool_result
            # 简化: 直接传文本
            round4_msgs = list(round3_msgs)
            round4_msgs.append({
                "role": "user",
                "content": [{
                    "type": "tool_result",
                    "tool_use_id": "tool_test_1",
                    "content": "北京今天晴天，温度25度，适合外出。",
                }],
            })
        else:
            round4_msgs = list(round3_msgs)
            round4_msgs.append({
                "role": "assistant",
                "content": None,
                "tool_calls": r3["tool_calls"],
            })
            round4_msgs.append({
                "role": "tool",
                "tool_call_id": tool_id,
                "content": "北京今天晴天，温度25度，适合外出。",
            })

        r4 = call_and_parse(proxy_name, proxy_cfg, round4_msgs, tools=tools_openai if fmt == "openai" else tools_anthropic)
        results["round4"] = r4
    else:
        print("\n  Round 3 无工具调用，跳过 Round 4")
        results["round4"] = None

    return results


def write_report(all_results):
    """输出测试报告"""
    report_path = os.path.join(OUTPUT_DIR, "multi_turn_test.txt")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("=" * 70 + "\n")
        f.write("模拟 IDE 多轮对话测试报告\n")
        f.write("=" * 70 + "\n\n")

        for name, results in all_results.items():
            f.write("=" * 70 + "\n")
            f.write("[{}]\n".format(name))
            f.write("=" * 70 + "\n")

            for round_name, r in results.items():
                if r is None:
                    f.write("  {}: 跳过\n".format(round_name))
                    continue

                f.write("\n  --- {} ---\n".format(round_name))
                f.write("  OK: {}\n".format(r["ok"]))
                if not r["ok"]:
                    f.write("  Error: {}\n".format(r.get("error", "?")))
                    continue

                thinking = "".join(r["thinking"])
                text = "".join(r["text"])
                f.write("  Thinking: {}字\n".format(len(thinking)))
                f.write("  Thinking预览: {}\n".format(thinking[:100] if thinking else "(无)"))
                f.write("  回答: {}字\n".format(len(text)))
                f.write("  回答预览: {}\n".format(text[:100] if text else "(无)"))
                f.write("  Finish: {}\n".format(r["finish"]))
                f.write("  Tool calls: {}\n".format(len(r["tool_calls"])))
                if r["tool_calls"]:
                    f.write("  Tool calls详情: {}\n".format(json.dumps(r["tool_calls"], ensure_ascii=False, indent=2)))
                f.write("  Usage: {}\n".format(r["usage"]))
                f.write("  Raw chunks: {}\n".format(len(r["raw_chunks"])))
            f.write("\n")

        # 总结
        f.write("\n" + "=" * 70 + "\n")
        f.write("总结\n")
        f.write("=" * 70 + "\n")
        for name, results in all_results.items():
            rounds_ok = sum(1 for r in results.values() if r and r["ok"])
            rounds_total = sum(1 for r in results.values() if r is not None)
            all_thinking = all("".join(r["thinking"]) for r in results.values() if r and r["ok"])
            f.write("  [{}]: {}/{} 轮成功, 所有轮有thinking: {}\n".format(
                name, rounds_ok, rounds_total, all_thinking))

    print("\n报告已保存到 {}".format(report_path))
    return report_path


if __name__ == "__main__":
    print("=" * 60)
    print("模拟 IDE 多轮对话测试")
    print("7079: MiMo (Anthropic)  7081: MiniMax (OpenAI)")
    print("=" * 60)

    all_results = {}

    for name, cfg in PROXIES.items():
        print("\n" + "#" * 60)
        print("# 测试: {}".format(name))
        print("#" * 60)
        all_results[name] = run_test_suite(name, cfg)

    # 报告
    report = write_report(all_results)
    print("\n" + "=" * 60)
    with open(report, "r", encoding="utf-8") as f:
        print(f.read())
