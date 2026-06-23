"""
MiMo OpenAI 格式代理

上游: MiMo OpenAI API (/v1/chat/completions)
下游: OpenAI chat.completion.chunk (直接透传)

IDE → localhost:7079/v1/chat/completions → MiMo API (直接转发)
"""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import json
import os
import time
from datetime import datetime

import requests

from config import TARGET_API_BASE, API_KEY

PROXY_PORT = 7079

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recorded_requests")
os.makedirs(LOG_DIR, exist_ok=True)


class MiMoOpenAIHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def do_POST(self):
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

        try:
            # 1. 读取客户端请求
            cl = int(self.headers.get("Content-Length", 0))
            body_bytes = self.rfile.read(cl)
            body_data = json.loads(body_bytes)

            with open(os.path.join(LOG_DIR, "req_{}.json".format(ts)), "w", encoding="utf-8") as f:
                json.dump(body_data, f, indent=2, ensure_ascii=False)

            msg_count = len(body_data.get("messages", []))
            model = body_data.get("model", "mimo-v2.5-pro")
            print("[{}] msg={} model={}".format(
                datetime.now().strftime("%H:%M:%S"), msg_count, model))

            # 2. 根据客户端stream参数决定转发方式
            client_stream = body_data.get("stream", False)
            print("  请求上游API... (stream={})".format(client_stream))
            
            resp = requests.post(
                "{}/chat/completions".format(TARGET_API_BASE),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": "Bearer {}".format(API_KEY),
                },
                json=body_data,
                timeout=(60, 180),
                stream=True,  # 总是用流式请求上游，便于处理
            )
            print("  上游响应: {}".format(resp.status_code))

            if resp.status_code != 200:
                error_body = resp.content
                print("  MiMo HTTP {}".format(resp.status_code))
                with open(os.path.join(LOG_DIR, "error_{}.txt".format(ts)), "wb") as f:
                    f.write(error_body)
                self.send_response(resp.status_code)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(error_body)
                return

            # 3. 根据客户端期望返回响应
            if client_stream:
                # 流式透传
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()

                output_lines = []
                buf = b""

                for chunk in resp.iter_content(chunk_size=None):
                    if not chunk:
                        continue
                    buf += chunk
                    while b"\n" in buf:
                        line_bytes, buf = buf.split(b"\n", 1)
                        line = line_bytes.decode("utf-8", errors="replace")
                        output_lines.append(line.rstrip("\r"))
                        self.wfile.write((line.rstrip("\r") + "\n").encode("utf-8"))
                        self.wfile.flush()

                print("  done, {} lines".format(len(output_lines)))
            else:
                # 非流式：收集完整响应后返回JSON
                content = resp.content  # 等待完整响应
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(content)
                print("  done, {} bytes".format(len(content)))

        except Exception as e:
            print("  Error: {}".format(e))
            import traceback
            traceback.print_exc()

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({
            "status": "MiMo OpenAI Proxy running",
            "port": PROXY_PORT,
            "upstream": TARGET_API_BASE,
            "downstream": "OpenAI chat.completion.chunk (passthrough)",
        }).encode("utf-8"))


def run_server():
    server_address = ("127.0.0.1", PROXY_PORT)
    httpd = ThreadingHTTPServer(server_address, MiMoOpenAIHandler)

    print("=" * 60)
    print("MiMo OpenAI 格式代理")
    print("-" * 40)
    print("监听地址: http://localhost:{}/v1/chat/completions".format(PROXY_PORT))
    print("上游API:  {}".format(TARGET_API_BASE))
    print("输出格式: OpenAI chat.completion.chunk (直接透传)")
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
