import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough-1234567890")
os.environ.setdefault("REDIS_URL", "")
os.environ.setdefault("RATE_LIMIT_STORE", "memory")
os.environ["CHAT_VIA_MCP"] = "false"  # unit tests never call a running MCP server
os.environ["GATEWAY_URL"] = ""
