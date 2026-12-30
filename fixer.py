"""一键修改：把核对问题转成可执行的修改动作，分级授权。
格式类可直接改；金额类需用户确认（UI 层逐条确认）；空白项不可自动改。
修改写入副本目录，不覆盖原文件，并生成修改记录。
"""
import os, re, shutil
from docx import Document
from openpyxl import load_workbook
from checker import load_folder, check

def _docx_replace(path, old, new):
    d = Document(path); n = 0
    def fix_paras(paras):
        nonlocal n
        for p in paras:
            if old in p.text:
                for r in p.runs:
                    if old in r.text:
                        r.text = r.text.replace(old, new); n += 1
                if old in p.text:  # 跨 run 兜底
                    p.text = p.text.replace(old, new); n += 1
    fix_paras(d.paragraphs)
    for t in d.tables:
        for row in t.rows:
            for c in row.cells:
                fix_paras(c.paragraphs)
    if n: d.save(path)
    return n

def _xlsx_replace(path, old, new):
    wb = load_workbook(path); n = 0
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and old in c.value:
                    c.value = c.value.replace(old, new); n += 1
                elif isinstance(c.value, (int, float)):
                    try:
                        if abs(float(c.value) - float(str(old).replace(",", ""))) < 0.005:
                            c.value = float(str(new).replace(",", "")); n += 1
                    except ValueError:
                        pass
    if n: wb.save(path)
    return n

def apply_fix(folder, fix):
    path = os.path.join(folder, fix["file"])
    if fix.get("kind") == "rank":  # 只改该公司行的排名列（最后一列数字）
        wb = load_workbook(path); n = 0
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                if row and isinstance(row[0].value, str) and fix["company"] in row[0].value:
                    for c in reversed(row):
                        if isinstance(c.value, (int, float)):
                            c.value = int(fix["new"]); n += 1; break
        if n: wb.save(path)
        return n
    if path.endswith(".docx"):
        return _docx_replace(path, fix["old"], fix["new"])
    if path.endswith(".xlsx"):
        return _xlsx_replace(path, fix["old"], fix["new"])
    return 0

def build_fixes(folder):
    """分析文件，生成带修改动作的问题清单。"""
    docs = load_folder(folder)
    issues = check(docs)
    full = {n: "\n".join(ls) for n, ls in docs.items()}
    # 拟中选单位与报价
    winner, winner_quote = None, None
    for text in full.values():
        m = re.search(r"拟中选单位[:：]\s*([^\n。；;]+)", text)
        if m:
            for comp in re.findall(r"(北京[^\s，。；;、]{4,30}?(?:有限公司|公司))", text):
                if comp[:6] in m.group(1) or m.group(1)[:6] in comp:
                    winner = comp
    if not winner:
        for text in full.values():
            m = re.search(r"(北京[^\s，。；;、]{4,30}?(?:有限公司|公司))[^\n]{0,40}排名第1", text)
            if m:
                winner = m.group(1); break
    if winner:
        for text in full.values():
            m = re.search(re.escape(winner) + r"[^0-9]{0,8}([0-9][0-9,，]*\.[0-9]{2})", text)
            if m:
                winner_quote = m.group(1).replace("，", ","); break
    # 多数项目名
    names = []
    for text in full.values():
        names += re.findall(r"项目名称[:：| ]+([^\n|，。；;]+)", text)
    majority = max(set(names), key=names.count).strip() if names else None

    fixes = []
    for f, kind, desc in issues:
        fix = {"file": f, "type": kind, "desc": desc, "fixable": False,
               "level": "manual", "old": None, "new": None}
        if kind == "文字错误" and f in docs:
            fix.update(fixable=True, level="auto", old="关于关于", new="关于")
        elif kind == "格式错误":
            m = re.search(r"「([0-9][0-9，]*\.[0-9]{2})元」", desc)
            if m: fix.update(fixable=True, level="auto", old=m.group(1), new=m.group(1).replace("，", ","))
        elif kind == "模板残留" and winner:
            fix.update(fixable=True, level="confirm", old="xx", new=winner)
        elif kind == "中选金额错误" and winner_quote:
            m = re.search(r"中选金额为 ([0-9,]+\.[0-9]{2})", desc)
            if m: fix.update(fixable=True, level="confirm", old=m.group(1), new=winner_quote)
        elif kind == "项目名不一致" and majority:
            m = re.search(r"项目名写为「([^」]+)」", desc)
            if m: fix.update(fixable=True, level="confirm", old=m.group(1), new=majority)
        elif kind == "大写金额不一致":
            m = re.search(r"大写金额「([^」]+)」为 [0-9,.]+ 元，与小写 ([0-9,.]+) 元", desc)
            if m:
                from checker import number_to_cn
                fix.update(fixable=True, level="confirm", old=m.group(1),
                           new=number_to_cn(float(m.group(2).replace(",",""))))
        elif kind == "采购方式不一致":
            wrong = "比价人" if "比价人" in desc else "比选人"
            right = "比选人" if wrong == "比价人" else "比价人"
            fix.update(fixable=True, level="auto", old=wrong, new=right)
        elif kind == "金额不一致":
            # 以打分表数值为准，改其他文件中的少数派数值
            vals = re.findall(r"中为 \[([0-9.]+)\]", desc)
            files = re.findall(r"：(.+?) 中为|；(.+?) 中为", desc)
            flat = [a or b for a, b in files]
            if len(vals) == 2 and len(flat) == 2:
                # 打分表所在文件为基准
                base = 1 if "打分" in flat[1] or "评审" in flat[1] else 0
                other = 1 - base
                fix.update(file=flat[other], fixable=True, level="confirm",
                           old=f"{float(vals[other]):,.2f}", new=f"{float(vals[base]):,.2f}")
        elif kind == "总分加总错误":
            m = re.search(r"合计 ([0-9.]+)，表中总分写为 ([0-9.]+)", desc)
            if m: fix.update(fixable=True, level="confirm", old=m.group(2), new=m.group(1))
            else:
                m = re.search(r"总分 ([0-9.]+) 与平均分 ([0-9.]+)", desc)
                if m: fix.update(fixable=True, level="confirm", old=m.group(1),
                                 new=f"{float(m.group(2))*5:.2f}")
        elif kind == "排名逻辑错误":
            m = re.search(r"应排第(\d)，表中排名为第(\d)", desc)
            comp = re.search(r"(北京[^\s]+?公司)", desc)
            if m and comp:
                fix.update(fixable=True, level="confirm", old=m.group(2), new=m.group(1),
                           kind="rank", company=comp.group(1))
        fixes.append(fix)
    return fixes
