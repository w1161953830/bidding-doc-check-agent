# Flask v1.1 原型归档

源版本为 `56e3c48`。保留现有核对、修订、撤销和导出逻辑。阶段 0.7 仅调整文件位置、读取路径和运行说明。原型仍依赖仓库的 evaluation/，请保留仓库整体结构。

在仓库根目录按 [运行说明](../../README.md#运行) 安装依赖，再运行以下命令。

```sh
# 本地模式，临时忽略已有密钥
LLM_API_KEY="" .venv/bin/python legacy/flask-v1.1/app.py
```

浏览器访问 http://127.0.0.1:8765/，使用 [虚构样例](../../evaluation/) 中的 ZIP。结束时按 Ctrl+C。省略 LLM_API_KEY 覆盖时，原型仍会读取仓库根目录 .env，配置密钥后上传会自动触发模型请求。

```sh
# 仅运行规则，默认检查 evaluation/sample
.venv/bin/python legacy/flask-v1.1/checker.py

# 运行完整离线回归
.venv/bin/python run_tests.py
```

- app.py 与演示界面-v1.1.html 为当前原型入口。history/ 中保留三份历史页面，不参与启动。
- [测试指南](../../evaluation/README.md) 记录仍可复现的已知风险。请勿将测试通过理解为可直接签发。
- evaluation/make_sample.py 会重写第一套展开样例。回归直接读取现有 ZIP，无需重新生成。
