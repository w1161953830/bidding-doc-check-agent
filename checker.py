"""招标文件核对 Agent v0.1 —— 规则引擎版（无 LLM）
架构：抽取层（解析 Word/Excel 关键字段）→ 规则层（确定性交叉比对）→ 报告层（问题清单）
LLM 后续只做抽取兜底：非结构化表述识别。
"""
import re, os, glob
from docx import Document
from openpyxl import load_workbook

MONEY = re.compile(r"([0-9][0-9,，]*\.[0-9]{2})\s*元")

def read_docx(path):
    d = Document(path)
    lines = [p.text for p in d.paragraphs if p.text.strip()]
    for t in d.tables:
        for row in t.rows:
            lines.append(" | ".join(c.text for c in row.cells))
    return lines

def read_xlsx(path):
    wb = load_workbook(path, data_only=True)
    lines = []
    for ws in wb.worksheets:
        for row in ws.iter_rows(values_only=True):
            cells = [str(c) for c in row if c is not None]
            if cells:
                lines.append(" | ".join(cells))
    return lines

def load_folder(folder):
    docs = {}
    for p in sorted(glob.glob(os.path.join(folder, "*"))):
        name = os.path.basename(p)
        if p.endswith(".docx"): docs[name] = read_docx(p)
        elif p.endswith(".xlsx"): docs[name] = read_xlsx(p)
    return docs

def check(docs):
    issues = []
    full = {n: "\n".join(ls) for n, ls in docs.items()}

    # 规则1 模板残留：xx 收件人
    for n, text in full.items():
        if re.search(r"(^|\n)\s*xx\s*[:：]", text):
            issues.append((n, "模板残留", "收件人仍为「xx」，未填写中选单位名称"))

    # 规则2 重复词：关于关于
    for n, text in full.items():
        if "关于关于" in text:
            issues.append((n, "文字错误", "标题出现重复词「关于关于」"))

    # 规则3 全角逗号金额
    for n, text in full.items():
        for m in MONEY.finditer(text):
            if "，" in m.group(1):
                issues.append((n, "格式错误", f"金额「{m.group(1)}元」使用全角逗号，应为半角"))

    # 规则4 项目名一致性：以出现最多的项目名为基准
    names = []
    for n, text in full.items():
        for m in re.finditer(r"项目名称[:：| ]+([^\n|，。；;]+)", text):
            names.append((n, m.group(1).strip()))
    if names:
        from collections import Counter
        base = Counter(v for _, v in names).most_common(1)[0][0]
        for n, v in names:
            if v != base:
                issues.append((n, "项目名不一致", f"项目名写为「{v}」，与其他文件「{base}」不一致（疑似串台）"))

    # 规则5 金额交叉比对：同一单位在不同文件中的报价必须一致
    quotes = {}  # 单位简称 -> {文件: 金额}
    for n, ls in docs.items():
        for line in ls:
            for cm in re.finditer(r"北京([\u4e00-\u9fa5]{2,8}?)(?:有限公司|有限责任公司|中心|事务所|研究院)", line):
                # 公司名之后第一个金额（Excel 中无「元」、整数金额无小数点；跳过分数/排名等小数字）
                for m in re.finditer(r"([0-9][0-9,，]*(?:\.[0-9]{1,2})?)", line[cm.end():]):
                    val = float(m.group(1).replace(",", "").replace("，", ""))
                    if val >= 1000:
                        quotes.setdefault(cm.group(1), {}).setdefault(n, set()).add(val)
                        break
    for comp, per_file in quotes.items():
        vals = set().union(*per_file.values()) if per_file else set()
        if len(vals) > 1:
            detail = "；".join(f"{f} 中为 {sorted(v)}" for f, v in per_file.items())
            issues.append(("跨文件", "金额不一致", f"「{comp}」报价在不同文件中不一致：{detail}"))

    # 规则6 中选金额核对：通知书金额应等于拟中选单位报价
    winner_quote = None
    for n, text in full.items():
        m = re.search(r"拟中选(?:单位)?[:：]?\s*([^\n。]*)", text)
        if m:
            for comp in quotes:
                if comp in m.group(1):
                    winner_quote = min(set().union(*quotes[comp].values()))
    if winner_quote is None and quotes:
        winner_quote = min(min(set().union(*pf.values())) for pf in quotes.values())
    for n, text in full.items():
        if "中选通知书" in n or "中选金额" in text:
            for m in MONEY.finditer(text):
                val = float(m.group(1).replace(",", "").replace("，", ""))
                if winner_quote and abs(val - winner_quote) > 0.001:
                    issues.append((n, "中选金额错误",
                        f"中选金额为 {val:,.2f} 元，与拟中选单位报价 {winner_quote:,.2f} 元不一致（疑似模板残留）"))
    # 规则7 空白必填项：签字/日期等字段后无内容
    for n, ls in docs.items():
        for line in ls:
            m = re.match(r"\s*([^：:|]{2,12}(?:签字|签章|日期|汇报人|审核意见))\s*[:：|]?\s*$", line)
            if m:
                issues.append((n, "空白项遗漏", f"「{m.group(1)}」未填写"))

    # 规则8 采购方式与签章不一致：比选项目出现「比价人」或反之
    methods = set()
    for text in full.values():
        methods.update(re.findall(r"邀请(比选|比价)", text))
    if len(methods) == 1:
        method = methods.pop()
        wrong = "比价人" if method == "比选" else "比选人"
        for n, text in full.items():
            if wrong in text:
                issues.append((n, "采购方式不一致", f"项目为邀请{method}，文件中却出现「{wrong}」"))

    # 规则9 报价超预算
    budget = None
    for text in full.values():
        m = re.search(r"预算[^0-9]{0,6}([0-9][0-9,，]*\.[0-9]{2})", text)
        if m:
            budget = float(m.group(1).replace(",", "").replace("，", ""))
    if budget:
        for comp, per_file in quotes.items():
            for f, vals in per_file.items():
                for v in vals:
                    if v > budget:
                        issues.append((f, "报价超预算", f"「{comp}」报价 {v:,.2f} 元超过预算 {budget:,.2f} 元"))

    # 规则10 表格加总与排名逻辑（评审报告类表格）
    for n, ls in docs.items():
        if not any("总分" in line for line in ls):
            continue  # 只有含总分列的评审表才做加总/排名校验，避免把报价列误判
        rows = []
        for line in ls:
            cells = [c.strip() for c in line.split("|")]
            nums = []
            for c in cells[1:]:
                try: nums.append(float(c))
                except ValueError: pass
            if len(nums) >= 3 and "北京" in cells[0]:
                rows.append((cells[0], nums))
        for name, nums in rows:
            if len(nums) >= 6:
                judges, total = nums[:3], nums[3]
                if abs(sum(judges) - total) > 0.01:
                    issues.append((n, "总分加总错误",
                        f"{name} 三位评委分数合计 {sum(judges):.2f}，表中总分写为 {total:.2f}"))
            elif len(nums) >= 3:
                total, avg = nums[0], nums[1]
                if avg > 0:
                    ratio = total / avg
                    if abs(ratio - round(ratio)) > 0.01 or not (2 <= round(ratio) <= 15):
                        issues.append((n, "总分加总错误",
                            f"{name} 总分 {total:.2f} 与平均分 {avg:.2f} 不成整数倍（评委人数应为整数），疑似加总错误"))
        if len(rows) >= 2:
            by_score = sorted(rows, key=lambda r: -(r[1][4] if len(r[1]) >= 6 else r[1][1]))
            for expect, (name, nums) in enumerate(by_score, 1):
                rank = nums[5] if len(nums) >= 6 else nums[2]
                avg = nums[4] if len(nums) >= 6 else nums[1]
                if int(rank) != expect:
                    issues.append((n, "排名逻辑错误",
                        f"{name} 平均分 {avg:.2f} 应排第{expect}，表中排名为第{int(rank)}"))
    return issues

if __name__ == "__main__":
    import sys
    folder = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "sample")
    docs = load_folder(folder)
    issues = check(docs)
    print(f"# 核对报告\n\n共核对 {len(docs)} 份文件，发现 {len(issues)} 个问题。\n")
    for i, (f, kind, desc) in enumerate(issues, 1):
        print(f"{i}. 【{kind}】{f}：{desc}")
    clean = [n for n in docs if not any(n == f for f, _, _ in issues)]
    if clean:
        print("\n可直接发送（未发现问题）：", "、".join(clean))
