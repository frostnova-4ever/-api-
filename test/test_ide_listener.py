"""
IDE 请求监听器 - 监听 7080 端口，记录 IDE 发出的完整请求格式
同时返回一个模拟的 SSE 流式响应，防止 IDE 报错
"""
from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import os
from datetime import datetime
from urllib.parse import urlparse, parse_qs
import threading

LISTEN_PORT = 7080
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "minimax", "recorded_requests")
os.makedirs(LOG_DIR, exist_ok=True)


class IDERequestListener(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, format, *args):
        pass

    def record_request(self, method):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        request_id = "{}_{}".format(timestamp, threading.current_thread().ident)

        # 解析请求行和路径
        parsed = urlparse(self.path)
        query_params = dict(parse_qs(parsed.query))

        # 读取 Body
        content_length = int(self.headers.get('Content-Length', 0))
        body_bytes = self.rfile.read(content_length) if content_length > 0 else b''

        # 保存原始 HTTP 请求帧
        raw_file = os.path.join(LOG_DIR, "ide_raw_{}.txt".format(request_id))
        raw_http = "{} {} {}\r\n".format(method, self.path, self.request_version)
        for key, value in self.headers.items():
            raw_http += "{}: {}\r\n".format(key, value)
        raw_http += "\r\n"
        raw_http += body_bytes.decode('utf-8', errors='replace')
        with open(raw_file, 'w', encoding='utf-8') as f:
            f.write(raw_http)

        # 保存 Headers 单独文件
        header_file = os.path.join(LOG_DIR, "ide_headers_{}.txt".format(request_id))
        with open(header_file, 'w', encoding='utf-8') as f:
            f.write("{} {}\n".format(method, self.path))
            for key, value in self.headers.items():
                f.write("{}: {}\n".format(key, value))

        # 保存 Body JSON
        body_text = body_bytes.decode('utf-8', errors='replace')
        try:
            body_json = json.loads(body_bytes)
            body_file = os.path.join(LOG_DIR, "ide_body_{}.json".format(request_id))
            with open(body_file, 'w', encoding='utf-8') as f:
                json.dump(body_json, f, indent=2, ensure_ascii=False)
        except Exception:
            body_json = None

        # 终端打印摘要
        print("\n" + "=" * 80)
        print("[{}] IDE 请求: {} {}".format(
            datetime.now().strftime('%H:%M:%S.%f')[:-3],
            method, self.path))
        print("-" * 40)
        print("Headers:")
        for key, value in self.headers.items():
            if key.lower() in ('authorization', 'x-api-key', 'api-key'):
                print("  {}: {}***".format(key, value[:20] if len(value) > 20 else value))
            else:
                print("  {}: {}".format(key, value))
        print("-" * 40)
        if body_json:
            print("Body (JSON, {}字节):".format(len(body_bytes)))
            body_summary = {k: v for k, v in body_json.items() if k not in ('messages',)}
            print(json.dumps(body_summary, indent=2, ensure_ascii=False))
            msgs = body_json.get('messages', [])
            print("Messages ({}条):".format(len(msgs)))
            for i, msg in enumerate(msgs):
                role = msg.get('role', '?')
                content = msg.get('content', '')
                if isinstance(content, str):
                    content_preview = content[:100].replace('\n', '\\n')
                elif isinstance(content, list):
                    content_preview = "[多模态, {}部分]".format(len(content))
                else:
                    content_preview = str(type(content))
                print("  [{}] role={}, content={}".format(i, role, content_preview))
                if 'tool_calls' in msg:
                    print("         tool_calls={}".format(json.dumps(msg['tool_calls'], ensure_ascii=False)[:200]))
                if 'tool_call_id' in msg:
                    print("         tool_call_id={}".format(msg['tool_call_id']))
        else:
            print("Body (原始): {}".format(body_text[:500]))
        print("=" * 80)

        return request_id, body_json, body_bytes, query_params

    def build_mock_sse_response(self, body_json):
        """构造模拟的 SSE 流式响应，防止 IDE 报错"""
        model = body_json.get('model', 'unknown') if body_json else 'unknown'
        msg_content = ""
        if body_json:
            msgs = body_json.get('messages', [])
            if msgs:
                last = msgs[-1]
                content = last.get('content', '')
                if isinstance(content, str):
                    msg_content = content
                elif isinstance(content, list):
                    for part in content:
                        if isinstance(part, dict) and part.get('type') == 'text':
                            msg_content = part.get('text', '')
                            break

        resp_id = "chatcmpl-{}".format(datetime.now().strftime("%Y%m%d%H%M%S"))
        created = int(datetime.now().timestamp())

        reply = "已收到你的消息。当前为请求监听模式，未连接后端 API。"
        lines = []

        # role chunk
        role_chunk = {
            "id": resp_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}]
        }
        lines.append("data: {}".format(json.dumps(role_chunk, ensure_ascii=False)))

        # content chunks
        for i, ch in enumerate(reply):
            content_chunk = {
                "id": resp_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": model,
                "choices": [{"index": 0, "delta": {"content": ch}, "finish_reason": None}]
            }
            lines.append("data: {}".format(json.dumps(content_chunk, ensure_ascii=False)))

        # finish chunk
        finish_chunk = {
            "id": resp_id,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": len(msg_content), "completion_tokens": len(reply), "total_tokens": len(msg_content) + len(reply)}
        }
        lines.append("data: {}".format(json.dumps(finish_chunk, ensure_ascii=False)))

        lines.append("data: [DONE]")
        return "\n".join(lines).encode('utf-8')

    def handle_request(self, method):
        request_id, body_json, body_bytes, query_params = self.record_request(method)

        # 返回模拟 SSE 流式响应
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Connection', 'close')
        self.end_headers()

        sse_body = self.build_mock_sse_response(body_json)
        self.wfile.write(sse_body)

        # 保存最终返回的模拟响应
        resp_file = os.path.join(LOG_DIR, "ide_mock_response_{}.txt".format(request_id))
        with open(resp_file, 'wb') as f:
            f.write(sse_body)

    def do_GET(self):
        self.handle_request("GET")

    def do_POST(self):
        self.handle_request("POST")

    def do_PUT(self):
        self.handle_request("PUT")

    def do_DELETE(self):
        self.handle_request("DELETE")

    def do_PATCH(self):
        self.handle_request("PATCH")


def run_server(port=LISTEN_PORT):
    server_address = ('127.0.0.1', port)
    httpd = HTTPServer(server_address, IDERequestListener)

    print("=" * 80)
    print("IDE 请求监听器")
    print("-" * 40)
    print("监听地址: http://localhost:{}".format(port))
    print("保存目录: {}".format(os.path.abspath(LOG_DIR)))
    print("模式: 仅记录请求，返回模拟 SSE 响应")
    print("=" * 80)
    print("\n等待 IDE 请求... (按 Ctrl+C 停止)\n")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n服务器已停止")
        httpd.server_close()


if __name__ == "__main__":
    import sys
    port = int(sys.argv[1]) if len(sys.argv) > 1 else LISTEN_PORT
    run_server(port)
