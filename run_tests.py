"""统一运行本地与 CI 离线回归，避免空测试集被判定为成功。"""
import os
import sys
import unittest
from pathlib import Path


if __name__ == "__main__":
    prototype = Path(__file__).resolve().parent / "legacy" / "flask-v1.1"
    sys.path.insert(0, str(prototype))
    os.environ["LLM_API_KEY"] = ""
    suite = unittest.defaultTestLoader.discover(str(prototype / "tests"))
    if not suite.countTestCases():
        raise SystemExit("未发现测试，请检查 legacy/flask-v1.1/tests 目录。")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
