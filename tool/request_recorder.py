"""
请求记录器 - 监听并记录VS客户端的请求
用于分析AIIDE的请求格式
"""
from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import time
import os
from datetime import datetime
from urllib.parse import urlparse, parse_qs
import threading

REQUEST_LOG_DIR = "recorded_requests"
LOG_FILE = "request_log.txt"

if not os.path.exists(REQUEST_LOG_DIR):
    os.makedirs(REQUEST_LOG_DIR)

class RequestRecorder(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass
    
    def record_request(self, method):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        request_id = f"{timestamp}_{threading.current_thread().ident}"
        
        request_data = {
            "timestamp": datetime.now().isoformat(),
            "method": method,
            "path": self.path,
            "headers": dict(self.headers),
            "query_params": dict(parse_qs(urlparse(self.path).query))
        }
        
        content_length = int(self.headers.get('Content-Length', 0))
        if content_length > 0:
            body = self.rfile.read(content_length)
            request_data["body_raw"] = body.decode('utf-8', errors='replace')
            try:
                request_data["body_json"] = json.loads(body)
            except:
                pass
        
        request_file = os.path.join(REQUEST_LOG_DIR, f"{request_id}.json")
        with open(request_file, 'w', encoding='utf-8') as f:
            json.dump(request_data, f, indent=2, ensure_ascii=False)
        
        log_entry = f"\n{'='*80}\n"
        log_entry += f"[{request_data['timestamp']}] {method} {self.path}\n"
        log_entry += f"Headers: {json.dumps(dict(self.headers), indent=2)}\n"
        if 'body_json' in request_data:
            log_entry += f"Body: {json.dumps(request_data['body_json'], indent=2, ensure_ascii=False)}\n"
        elif 'body_raw' in request_data:
            log_entry += f"Body (raw): {request_data['body_raw'][:500]}\n"
        log_entry += f"Saved to: {request_file}\n"
        
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(log_entry)
        
        print(log_entry)
        
        return request_data
    
    def send_simple_response(self, status_code=200, message="OK"):
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        response = {"status": "recorded", "message": message}
        self.wfile.write(json.dumps(response).encode('utf-8'))
    
    def do_GET(self):
        self.record_request("GET")
        self.send_simple_response(200, "GET request recorded")
    
    def do_POST(self):
        self.record_request("POST")
        self.send_simple_response(200, "POST request recorded")
    
    def do_PUT(self):
        self.record_request("PUT")
        self.send_simple_response(200, "PUT request recorded")
    
    def do_DELETE(self):
        self.record_request("DELETE")
        self.send_simple_response(200, "DELETE request recorded")
    
    def do_PATCH(self):
        self.record_request("PATCH")
        self.send_simple_response(200, "PATCH request recorded")

def run_server(port=8080):
    server_address = ('', port)
    httpd = HTTPServer(server_address, RequestRecorder)
    
    print(f"\n{'='*80}")
    print(f"🚀 请求记录器已启动")
    print(f"📍 监听地址: http://localhost:{port}")
    print(f"📁 请求保存目录: {os.path.abspath(REQUEST_LOG_DIR)}")
    print(f"📝 日志文件: {os.path.abspath(LOG_FILE)}")
    print(f"{'='*80}\n")
    print("等待请求中... (按 Ctrl+C 停止)\n")
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n\n服务器已停止")
        httpd.server_close()

if __name__ == "__main__":
    import sys
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    run_server(port)
