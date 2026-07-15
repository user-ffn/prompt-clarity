# Vercel Python Serverless 入口。
# 把 backend/ 加入模块路径，复用 main.py 里的 app，不重复任何业务逻辑。
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from main import app  # noqa: E402

__all__ = ["app"]
