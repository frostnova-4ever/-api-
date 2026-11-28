"""
验证 MiniMax→MiMo OpenAI 代理的输出是否和 MiMo 真实输出格式一致
前提: 需要先启动 minimax_proxy_openai.py (端口 7081)
"""
import sys
import os
import json
import requests

sys.stdout.reconfigure(encoding="utf-8")

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "compare_output")
os.makedirs(OUTPUT_DIR, exist_ok=True)

QUESTION = "1+1等于几？用一句话回答。"

# MiMo 配置
MIMO_URL = "https://token-plan-cn.xiaomimimo.com/v1/chat/completions"
MIMO_KEY = "tp-ct79a60tfi1hbogflmwfpccp7mw50a5bw5ms2lzmln0y06z8"
MIMO_MODEL = "mimo-v2.5-pro"

# MiniMax 代理配置
PROXY_URL = "http://localhost:7081/v1/chat/completions"
PROXY_MODEL = "MiniMax-M2.7"


def call_api(name, url, key, model, question, is_proxy=False):
    """调用 API 并返回 chunks 列表"""
    log_path = os.path.join(OUTPUT_DIR, "{}_raw.txt".format(name))
    chunks = []
    raw_lines = []

    print("\n[{}] 调用 {} ...".format(name, url))

    headers = {
        "Content-Type": "application/json",
    }
    if is_proxy:
        headers["Authorization"] = "Bearer proxy-key"
    else:
        headers["Authorization"] = "Bearer {}".format(key)

    try:
        resp = requests.post(
            url,
            headers=headers,
            json={
                "model": model,
                "max_tokens": 1024,
                "stream": True,
                "messages": [{"role": "user", "content": question}],
            },
            stream=True,
            timeout=(30, 120),
        )

        print("  HTTP Status: {}".format(resp.status_code))

        if resp.status_code != 200:
            print("  ERROR: {}".format(resp.text[:300]))
            return chunks

        buf = ""
        for chunk_data in resp.iter_content(chunk_size=1, decode_unicode=True):
            if chunk_data:
                buf += chunk_data
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    line = line.strip()
                    raw_lines.append(line)
                    if line.startswith("data: ") and line != "data: [DONE]":
                        try:
                            chunks.append(json.loads(line[6:]))
                        except json.JSONDecodeError:
                            pass

    except requests.exceptions.ConnectionError:
        print("  连接失败! 请确保代理已启动 (python minimax/minimax_proxy_openai.py)")
        return chunks
    except Exception as e:
        print("  EXCEPTION: {}".format(e))
        return chunks

    with open(log_path, "w", encoding="utf-8") as f:
        f.write("\n".join(raw_lines))

    print("  共 {} chunks, 已保存到 {}".format(len(chunks), log_path))
    return chunks


def compare_chunks(mimo_chunks, proxy_chunks):
    """对比两个 chunk 列表的结构"""
    report_path = os.path.join(OUTPUT_DIR, "verify_proxy.txt")

    def get_schema(chunk):
        """提取 chunk 的结构骨架（不含值）"""
        schema = {}
        for k, v in chunk.items():
            if isinstance(v, dict):
                schema[k] = "dict:{}".format(sorted(v.keys()))
            elif isinstance(v, list):
                if v and isinstance(v[0], dict):
                    schema[k] = "list[dict:{}]".format(sorted(v[0].keys()) if v else "")
                else:
                    schema[k] = "list({})".format(len(v))
            elif isinstance(v, str):
                schema[k] = "str({})".format(len(v))
            elif v is None:
                schema[k] = "null"
            else:
                schema[k] = type(v).__name__
        return schema

    def get_delta_schema(chunk):
        """提取 choices[0].delta 的结构"""
        try:
            delta = chunk["choices"][0]["delta"] if chunk.get("choices") else {}
            return sorted(delta.keys())
        except (IndexError, KeyError):
            return []

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("=" * 70 + "\n")
        f.write("MiniMax 代理输出 vs MiMo 真实输出 格式验证\n")
        f.write("=" * 70 + "\n\n")

        if not mimo_chunks:
            f.write("MiMo 无数据!\n")
            return
        if not proxy_chunks:
            f.write("代理无数据!\n")
            return

        # 1. 顶层 keys 对比
        mimo_top = set(mimo_chunks[0].keys())
        proxy_top = set(proxy_chunks[0].keys())
        f.write("[1] 第一个 chunk 顶层 keys:\n")
        f.write("  MiMo:  {}\n".format(sorted(mimo_top)))
        f.write("  Proxy: {}\n".format(sorted(proxy_top)))
        f.write("  差异:   MiMo独有={} Proxy独有={}\n\n".format(
            sorted(mimo_top - proxy_top), sorted(proxy_top - mimo_top)))

        # 2. delta keys 对比
        mimo_deltas = set()
        proxy_deltas = set()
        for c in mimo_chunks:
            if c.get("choices"):
                mimo_deltas.update(c["choices"][0].get("delta", {}).keys())
        for c in proxy_chunks:
            if c.get("choices"):
                proxy_deltas.update(c["choices"][0].get("delta", {}).keys())

        f.write("[2] 所有 delta keys 并集:\n")
        f.write("  MiMo:  {}\n".format(sorted(mimo_deltas)))
        f.write("  Proxy: {}\n".format(sorted(proxy_deltas)))
        f.write("  差异:   MiMo独有={} Proxy独有={}\n\n".format(
            sorted(mimo_deltas - proxy_deltas), sorted(proxy_deltas - mimo_deltas)))

        # 3. 逐 chunk 对比
        f.write("[3] 逐 chunk 结构对比:\n")
        max_len = max(len(mimo_chunks), len(proxy_chunks))
        all_match = True
        for i in range(min(max_len, 10)):  # 最多比前10个
            mc = mimo_chunks[i] if i < len(mimo_chunks) else None
            pc = proxy_chunks[i] if i < len(proxy_chunks) else None

            if mc and pc:
                ms = get_schema(mc)
                ps = get_schema(pc)
                md = get_delta_schema(mc)
                pd = get_delta_schema(pc)

                match = (ms == ps and md == pd)
                if not match:
                    all_match = False

                f.write("  chunk[{}] {}:\n".format(i, "OK" if match else "!! DIFFER"))
                f.write("    MiMo  delta_keys={}  schema={}\n".format(md, ms))
                f.write("    Proxy delta_keys={}  schema={}\n".format(pd, ps))
            elif mc:
                f.write("  chunk[{}] MiMo only (Proxy 已结束)\n".format(i))
                all_match = False
            elif pc:
                f.write("  chunk[{}] Proxy only (MiMo 已结束)\n".format(i))
                all_match = False

        # 4. 最后几个 chunk 对比
        f.write("\n[4] 尾部 chunks:\n")
        f.write("  MiMo 最后chunk:\n")
        f.write("  {}\n\n".format(json.dumps(mimo_chunks[-1], indent=2, ensure_ascii=False)))
        f.write("  Proxy 最后chunk:\n")
        f.write("  {}\n\n".format(json.dumps(proxy_chunks[-1], indent=2, ensure_ascii=False)))

        # 5. usage chunk 对比
        f.write("[5] usage chunk:\n")
        mimo_usage = None
        proxy_usage = None
        for c in mimo_chunks:
            if c.get("usage") and not c.get("choices"):
                mimo_usage = c
        for c in proxy_chunks:
            if c.get("usage") and not c.get("choices"):
                proxy_usage = c

        if mimo_usage:
            f.write("  MiMo:  {}\n".format(json.dumps(mimo_usage.get("usage", {}), indent=2)))
        else:
            f.write("  MiMo:  未找到独立 usage chunk\n")
        if proxy_usage:
            f.write("  Proxy: {}\n".format(json.dumps(proxy_usage.get("usage", {}), indent=2)))
        else:
            f.write("  Proxy: 未找到独立 usage chunk\n")

        # 总结
        f.write("\n" + "=" * 70 + "\n")
        f.write("结论: {}\n".format("格式完全一致!" if all_match else "格式有差异，见上方标记"))

    print("\n验证报告已保存到 {}".format(report_path))

    # 输出报告
    print("\n" + "=" * 60)
    with open(report_path, "r", encoding="utf-8") as f:
        print(f.read())


if __name__ == "__main__":
    print("=" * 60)
    print("验证 MiniMax→MiMo 代理输出格式")
    print("问题: {}".format(QUESTION))
    print("=" * 60)

    # 1. 调用 MiMo 真实 API
    mimo_chunks = call_api("MiMo", MIMO_URL, MIMO_KEY, MIMO_MODEL, QUESTION)

    # 2. 调用 MiniMax 代理
    proxy_chunks = call_api("Proxy", PROXY_URL, "none", PROXY_MODEL, QUESTION, is_proxy=True)

    # 3. 对比
    if mimo_chunks and proxy_chunks:
        compare_chunks(mimo_chunks, proxy_chunks)
    else:
        print("\n无法对比：某个调用无数据")
        if not proxy_chunks:
            print("请先启动代理: python minimax/minimax_proxy_openai.py")
