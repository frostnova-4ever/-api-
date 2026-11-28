"""
MiniMax OpenAI 格式代理（带 thinking 拆分）

上游: MiniMax OpenAI API (/v1/chat/completions)
下游: OpenAI chat.completion.chunk (reasoning_content 独立字段, 模拟 MiMo 输出)

IDE → localhost:7081/v1/chat/completions → MiniMax API
                                          ↓ 解析💭/🎤标记
                                reasoning_content (thinking)
                                content (answer)
"""
from http.server import HTTPServer, BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import sys
import time
import uuid
from datetime import datetime

import requests

from config import OPENAI_API_BASE, API_KEY, MODEL_NAME

PROXY_PORT = 7081

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recorded_requests")
os.makedirs(LOG_DIR, exist_ok=True)

# MiniMax thinking 标记
THINK_START = "<think>"
THINK_END = "</think>"


class ThinkingParser:
    """
    状态机解析 MiniMax 流式 content 中的 💭...🎤 thinking block
    
    状态:
        NORMAL   - 正常文本输出
        THINKING - 在💭...🎤 之间, 内容为推理
    
    每次输入一段 content 文本, 输出 (type, text) 列表:
        type: "thinking" 或 "text"
    """
    
    def __init__(self):
        self.state = "NORMAL"
        self.buf = ""  # 缓冲区，用于跨 chunk 匹配标记
        self.thinking_outputted = False  # 当前 thinking 块是否已输出过内容
    
    def feed(self, content):
        """输入一段 content，返回 [(type, text), ...] 列表"""
        self.buf += content
        results = []

        def find_marker_prefix(buf, marker):
            """检查 buf 末尾的后缀是否是 marker 的前缀，返回需要保留的字符数"""
            # 检查 buf 的所有可能后缀（从最长到最短）
            for suffix_len in range(min(len(buf), len(marker)), 0, -1):
                suffix = buf[-suffix_len:]
                # 检查这个后缀是否是 marker 的前缀
                if marker.startswith(suffix):
                    return suffix_len
            return 0

        while self.buf:
            if self.state == "NORMAL":
                # 查找标记开始
                idx = self.buf.find(THINK_START)
                if idx == -1:
                    # 未找到完整标记 - 检查末尾是否有标记前缀
                    keep = find_marker_prefix(self.buf, THINK_START)
                    if keep > 0:
                        # 末尾有标记前缀，保留前缀等待下个 chunk
                        if len(self.buf) > keep:
                            results.append(("text", self.buf[:-keep]))
                            self.buf = self.buf[-keep:]
                        break
                    else:
                        # 末尾没有标记前缀，输出全部文本
                        results.append(("text", self.buf))
                        self.buf = ""
                else:
                    # 找到标记 - 输出之前的普通文本
                    if idx > 0:
                        results.append(("text", self.buf[:idx]))
                    self.buf = self.buf[idx + len(THINK_START):]
                    self.state = "THINKING"
                    self.thinking_outputted = False  # 进入新的 thinking 块

            elif self.state == "THINKING":
                # 查找标记结束
                idx = self.buf.find(THINK_END)
                if idx == -1:
                    # 未找到完整结束标记 - 检查末尾是否有标记前缀
                    keep = find_marker_prefix(self.buf, THINK_END)
                    if keep > 0:
                        # 末尾有标记前缀，保留前缀等待下个 chunk
                        if len(self.buf) > keep:
                            results.append(("thinking", self.buf[:-keep]))
                            self.thinking_outputted = True
                            self.buf = self.buf[-keep:]
                        break
                    else:
                        # 末尾没有标记前缀，输出全部 thinking 文本
                        results.append(("thinking", self.buf))
                        self.thinking_outputted = True
                        self.buf = ""
                else:
                    # 标记结束之前的 thinking 文本
                    if idx > 0:
                        results.append(("thinking", self.buf[:idx]))
                        self.thinking_outputted = True
                    elif not self.thinking_outputted:
                        # 空 thinking 块 - 输出空 thinking
                        results.append(("thinking", ""))
                    self.buf = self.buf[idx + len(THINK_END):]
                    self.state = "NORMAL"
                    # 跳过标记后面的换行
                    if self.buf.startswith("\n"):
                        self.buf = self.buf[1:]

        return results
    
    def flush(self):
        """刷出缓冲区剩余内容"""
        if self.buf:
            results = []
            if self.state == "THINKING":
                results.append(("thinking", self.buf))
            else:
                results.append(("text", self.buf))
            self.buf = ""
            return results
        return []


class MiniMaxOpenAIHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def do_POST(self):
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        req_id = uuid.uuid4().hex
        created = int(time.time())

        try:
            # 1. 读取客户端请求
            cl = int(self.headers.get("Content-Length", 0))
            body_bytes = self.rfile.read(cl)
            body_data = json.loads(body_bytes)

            # 1.1 强制开启思考：添加 thinking 参数 + 用户消息触发词
            # MiniMax API 只支持 adaptive 和 disabled，不支持 enabled
            if "thinking" not in body_data:
                body_data["thinking"] = {"type": "adaptive"}
            
            # 在最后一条用户消息前添加思考触发词
            messages = body_data.get("messages", [])
            THINK_TRIGGER = "Please think step by step before answering. "
            
            # 找到最后一条用户消息并添加触发词
            for i in range(len(messages) - 1, -1, -1):
                if messages[i].get("role") == "user":
                    original_content = messages[i].get("content", "")
                    # 如果是字符串，直接添加前缀
                    if isinstance(original_content, str):
                        messages[i]["content"] = THINK_TRIGGER + original_content
                    # 如果是列表（多模态），在第一个 text 类型前添加
                    elif isinstance(original_content, list):
                        for part in original_content:
                            if part.get("type") == "text":
                                part["text"] = THINK_TRIGGER + part.get("text", "")
                                break
                    break
            
            body_data["messages"] = messages

            with open(os.path.join(LOG_DIR, "req_{}.json".format(ts)), "w", encoding="utf-8") as f:
                json.dump(body_data, f, indent=2, ensure_ascii=False)

            msg_count = len(body_data.get("messages", []))
            model = body_data.get("model", MODEL_NAME)
            print("[{}] msg={} model={}".format(
                datetime.now().strftime("%H:%M:%S"), msg_count, model))

            # 2. 转发到 MiniMax OpenAI API（带 SSL 重试）
            max_retries = 3
            for retry in range(max_retries):
                try:
                    resp = requests.post(
                        "{}/chat/completions".format(OPENAI_API_BASE),
                        headers={
                            "Content-Type": "application/json",
                            "Authorization": "Bearer {}".format(API_KEY),
                        },
                        json=body_data,
                        timeout=(60, 180),
                        stream=True,
                    )
                    break  # 成功则跳出重试循环
                except requests.exceptions.SSLError as e:
                    if retry < max_retries - 1:
                        print("  SSL 错误，重试 {}...".format(retry + 1))
                        time.sleep(1)  # 等待 1 秒后重试
                        continue
                    else:
                        # 最后一次重试仍失败，返回错误
                        error_msg = "SSL 错误: {}".format(str(e))
                        print("  " + error_msg)
                        self.send_response(500)
                        self.send_header("Content-Type", "application/json")
                        self.end_headers()
                        self.wfile.write(json.dumps({"error": error_msg}).encode())
                        return

            if resp.status_code != 200:
                error_body = resp.content
                print("  MiniMax HTTP {}".format(resp.status_code))
                with open(os.path.join(LOG_DIR, "error_{}.txt".format(ts)), "wb") as f:
                    f.write(error_body)
                self.send_response(resp.status_code)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(error_body)
                return

            # 3. 流式解析 + 转换输出
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()

            output_lines = []
            raw_upstream_lines = []  # 保存上游原始响应用于调试
            parser = ThinkingParser()
            total_prompt_tokens = 0
            total_completion_tokens = 0
            has_tool_calls = False  # 是否包含工具调用
            thinking_started = False  # 是否已输出 💭 前缀

            def print_thinking(text):
                """终端实时打印思考内容，首次输出 💭 前缀"""
                nonlocal thinking_started
                # 首次输出时去掉开头的空白/换行（上游常在 💭 后紧跟 \n）
                if not thinking_started:
                    text = text.lstrip()
                    if not text:
                        return
                    sys.stdout.write("\033[36m💭 \033[0m")
                    thinking_started = True
                sys.stdout.write("\033[36m{}\033[0m".format(text))
                sys.stdout.flush()

            connection_aborted = False  # 连接中断标志

            def emit_chunk(delta, finish_reason=None, usage=None):
                """发送 MiMo 风格 OpenAI chunk，处理连接中断"""
                nonlocal connection_aborted
                if connection_aborted:
                    return  # 连接已中断，不再发送

                chunk = {
                    "id": req_id,
                    "choices": [{
                        "index": 0,
                        "delta": delta,
                        "finish_reason": finish_reason,
                    }],
                    "created": created,
                    "model": model,
                    "object": "chat.completion.chunk",
                }
                if usage is not None:
                    chunk["usage"] = usage
                line = "data: " + json.dumps(chunk, ensure_ascii=False)
                output_lines.append(line)
                try:
                    self.wfile.write((line + "\n\n").encode("utf-8"))
                    self.wfile.flush()
                except (ConnectionAbortedError, BrokenPipeError):
                    # 客户端提前关闭连接，标记中断并优雅退出
                    connection_aborted = True
                    print("  连接中断，停止发送")
                    return

            # 首个 chunk: role
            emit_chunk({
                "content": "",
                "role": "assistant",
                "tool_calls": None,
                "reasoning_content": None,
            })

            # 逐行解析上游 SSE
            buf = b""
            for chunk in resp.iter_content(chunk_size=1):
                if connection_aborted:
                    break  # 连接已中断，停止处理
                if not chunk:
                    continue
                buf += chunk
                while b"\n" in buf:
                    if connection_aborted:
                        break  # 连接已中断，停止处理
                    line_bytes, buf = buf.split(b"\n", 1)
                    line = line_bytes.decode("utf-8", errors="replace").strip()
                    
                    if not line:
                        continue
                    if line == "data: [DONE]":
                        continue
                    if not line.startswith("data: "):
                        continue

                    raw_upstream_lines.append(line)  # 记录上游原始数据

                    try:
                        data = json.loads(line[6:])
                    except json.JSONDecodeError:
                        continue

                    choices = data.get("choices", [])
                    if not choices:
                        # usage chunk (choices 为空)
                        usage = data.get("usage")
                        if usage:
                            total_prompt_tokens = usage.get("prompt_tokens", total_prompt_tokens)
                            total_completion_tokens = usage.get("completion_tokens", total_completion_tokens)
                        continue

                    delta = choices[0].get("delta", {})
                    content = delta.get("content")
                    tool_calls = delta.get("tool_calls")
                    reasoning_content = delta.get("reasoning_content")
                    finish_reason = choices[0].get("finish_reason")

                    # 提取 usage（如果有）
                    usage = data.get("usage")
                    if usage:
                        total_prompt_tokens = usage.get("prompt_tokens", total_prompt_tokens)
                        total_completion_tokens = usage.get("completion_tokens", total_completion_tokens)

                    # 处理工具调用 chunk - 直接透传上游的 tool_calls
                    if tool_calls:
                        has_tool_calls = True
                        emit_chunk({
                            "content": None,
                            "role": None,
                            "tool_calls": tool_calls,
                            "reasoning_content": None,
                        })
                        continue

                    # 先处理 content 和 reasoning_content（如果存在）
                    if content or reasoning_content:
                        # 处理 reasoning_content（直接透传）
                        if reasoning_content:
                            print_thinking(reasoning_content)  # 终端打印思考
                            emit_chunk({
                                "content": None,
                                "role": None,
                                "tool_calls": None,
                                "reasoning_content": reasoning_content,
                            })
                            # 如果上游已提供 reasoning_content，则 content 中不应再有 thinking 标记
                            # 直接输出 content 作为普通文本，避免推理内容重复
                            if content:
                                emit_chunk({
                                    "content": content,
                                    "role": None,
                                    "tool_calls": None,
                                    "reasoning_content": None,
                                })
                        # 解析 thinking block（处理 content 中的💭...🎤标记）
                        elif content:
                            segments = parser.feed(content)
                            for seg_type, seg_text in segments:
                                if seg_type == "thinking":
                                    print_thinking(seg_text)  # 终端打印思考
                                    emit_chunk({
                                        "content": None,
                                        "role": None,
                                        "tool_calls": None,
                                        "reasoning_content": seg_text,
                                    })
                                elif seg_type == "text":
                                    emit_chunk({
                                        "content": seg_text,
                                        "role": None,
                                        "tool_calls": None,
                                        "reasoning_content": None,
                                    })

                    # 处理 finish chunk（在处理完content后）
                    if finish_reason:
                        emit_chunk({
                            "content": None,
                            "role": None,
                            "tool_calls": None,
                            "reasoning_content": None,
                        }, finish_reason=finish_reason)

                        # 发送 usage chunk（在 finish 之后）
                        usage_chunk = {
                            "id": req_id,
                            "choices": [],
                            "created": created,
                            "model": model,
                            "object": "chat.completion.chunk",
                            "usage": {
                                "completion_tokens": total_completion_tokens,
                                "prompt_tokens": total_prompt_tokens,
                                "total_tokens": total_prompt_tokens + total_completion_tokens,
                            },
                        }
                        usage_line = "data: " + json.dumps(usage_chunk, ensure_ascii=False)
                        output_lines.append(usage_line)
                        self.wfile.write((usage_line + "\n\n").encode("utf-8"))
                        self.wfile.flush()

            # 刷出 parser 缓冲
            remaining = parser.flush()
            for seg_type, seg_text in remaining:
                if seg_type == "thinking":
                    print_thinking(seg_text)  # 终端打印思考
                    emit_chunk({
                        "content": None,
                        "role": None,
                        "tool_calls": None,
                        "reasoning_content": seg_text,
                    })
                elif seg_type == "text":
                    emit_chunk({
                        "content": seg_text,
                        "role": None,
                        "tool_calls": None,
                        "reasoning_content": None,
                    })

            # 保存上游原始响应用于调试
            if has_tool_calls or len(raw_upstream_lines) > 0:
                with open(os.path.join(LOG_DIR, "upstream_raw_{}.txt".format(ts)), "w", encoding="utf-8") as f:
                    f.write("\n".join(raw_upstream_lines))

            # [DONE]
            done_line = "data: [DONE]"
            output_lines.append(done_line)
            self.wfile.write((done_line + "\n\n").encode("utf-8"))
            self.wfile.flush()

            # 日志
            with open(os.path.join(LOG_DIR, "openai_output_{}.txt".format(ts)), "w", encoding="utf-8") as f:
                f.write("\n".join(output_lines))

            # 思考结束后换行，避免与后续日志混在一起
            if thinking_started:
                sys.stdout.write("\n")
                sys.stdout.flush()
            print("  done, {} chunks".format(len(output_lines)))

        except Exception as e:
            print("  Error: {}".format(e))
            import traceback
            traceback.print_exc()

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({
            "status": "MiniMax OpenAI Proxy running (with thinking split)",
            "port": PROXY_PORT,
            "upstream": OPENAI_API_BASE,
            "downstream": "OpenAI chat.completion.chunk (reasoning_content separated)",
            "thinking_marker": "💭...🎤",
        }).encode("utf-8"))


def run_server():
    server_address = ("127.0.0.1", PROXY_PORT)
    httpd = ThreadingHTTPServer(server_address, MiniMaxOpenAIHandler)

    print("=" * 60)
    print("MiniMax OpenAI 格式代理 (thinking 拆分)")
    print("-" * 40)
    print("监听地址: http://localhost:{}/v1/chat/completions".format(PROXY_PORT))
    print("上游API:  {}".format(OPENAI_API_BASE))
    print("输出格式: OpenAI chat.completion.chunk")
    print("特殊处理: 💭...🎤 → reasoning_content (独立字段)")
    print("保存目录: {}".format(os.path.abspath(LOG_DIR)))
    print("=" * 60)
    print("\n等待请求... (按 Ctrl+C 停止)\n")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n服务器已停止")
        httpd.server_close()


if __name__ == "__main__":
    run_server()
