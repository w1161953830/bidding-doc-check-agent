"""LLM 抽取兜底：规则抓不到的非结构化表述，用大模型抽取结构化字段。
配置走环境变量（.env，不进 Git）：
  LLM_API_KEY   必填，密钥只放后端
  LLM_BASE_URL  默认 https://api.deepseek.com
  LLM_MODEL     默认 deepseek-chat
原则：temperature=0、结构化 JSON 输出、抽取结果只作补充与交叉验证，
不覆盖规则引擎的确定性结论；不一致时作为问题报出，由人确认。
"""
import os, json, ssl, time, urllib.request, urllib.error
try:
    import certifi
    _CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    _CTX = None

def llm_configured():
    return bool(os.environ.get("LLM_API_KEY"))

PROMPT = """从下面的采购文件文本中抽取结构化信息，只输出 JSON，不要解释。
字段：project_name(项目名称), budget(预算金额数字或null),
companies(数组，每项含 name/quote报价数字/score得分数字或null/rank排名或null),
winner(拟中选单位名称或null)。
找不到的字段填 null，不要猜测。
文本：
---
{text}
---"""

def extract(text, timeout=60):
    if not llm_configured():
        return None
    base = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
    body = json.dumps({
        "model": os.environ.get("LLM_MODEL", "deepseek-chat"),
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": PROMPT.format(text=text[:6000])}],
    }).encode()
    req = urllib.request.Request(base + "/chat/completions", data=body, headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer " + os.environ["LLM_API_KEY"]})
    for attempt in range(4):  # 免费档限流：429 时退避重试
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
                data = json.load(r)
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 3:
                detail = e.read().decode(errors="ignore")[:300]
                raise RuntimeError(f"HTTP {e.code}: {detail}")
            time.sleep(3 * (attempt + 1))
    usage = data.get("usage", {})
    print(f"[LLM] model={data.get('model')} tokens={usage.get('total_tokens')} "
          f"(输入{usage.get('prompt_tokens')}/输出{usage.get('completion_tokens')})", flush=True)
    return json.loads(data["choices"][0]["message"]["content"])

def cross_check(docs):
    """对每份文件做 LLM 抽取，与规则结论交叉验证，返回补充问题列表。"""
    if not llm_configured():
        return [], "未配置 LLM_API_KEY，仅规则核对"
    issues, extracted = [], {}
    for name, lines in docs.items():
        time.sleep(1.5)  # 免费档 RPM 有限，串行限速
        try:
            got = extract("\n".join(lines))
        except Exception as e:
            return issues, f"LLM 调用失败：{e}"
        if got:
            extracted[name] = got
    # 跨文件比对 LLM 抽到的报价
    by_company = {}
    for fname, got in extracted.items():
        for c in got.get("companies") or []:
            if c.get("name") and c.get("quote") is not None:
                by_company.setdefault(c["name"], {})[fname] = c["quote"]
    for comp, per in by_company.items():
        if len(set(per.values())) > 1:
            detail = "；".join(f"{f} 中为 {v}" for f, v in per.items())
            issues.append(("跨文件", "LLM交叉验证",
                           f"「{comp}」报价不一致：{detail}"))
    return issues, f"LLM 已抽取 {len(extracted)} 份文件"
