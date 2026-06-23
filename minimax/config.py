"""
MiniMax API 配置文件
"""
import os

# MiniMax API 配置
# OpenAI 兼容端点（国内: api.minimax.chat  国际: api.minimaxi.com）
OPENAI_API_BASE = "https://api.minimax.chat/v1"
API_KEY = "sk-cp-lIKpeqfwsnwDSNBmihis_XvRaYCDXWE8uHfIfEx7s63u-a3Brpa2IltklnsJTk7W0dZ0qx37rj48E1XuZawZIGjqw20iOQQLOt1R1jGRxf2gtN953bPb8Rw"

# 模型名称
MODEL_NAME = "MiniMax-M3"

# 代理配置
PROXY_PORT = 7081

# 获取脚本所在目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 日志配置 (相对于脚本目录)
REQUEST_LOG_DIR = os.path.join(BASE_DIR, "recorded_requests")
LOG_FILE = os.path.join(BASE_DIR, "request_log.txt")
SESSION_DIR = os.path.join(BASE_DIR, "sessions")
