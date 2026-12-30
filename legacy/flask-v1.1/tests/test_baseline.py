"""离线接口回归。用独立读取的段落和单元格检查实际导出内容。"""
import csv
import os
import tempfile
import unittest
import zipfile
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from docx import Document
from openpyxl import load_workbook

# app 导入时会加载 .env。测试不使用本机密钥。
with patch.dict(os.environ, LLM_API_KEY=""):
    import app
    import llm_extract

EVALUATION = Path(__file__).resolve().parents[3] / "evaluation"
with (EVALUATION / "baseline.tsv").open(encoding="utf-8") as stream:
    CASES = list(csv.DictReader(stream, delimiter="\t"))


def fields(files):
    result = {}
    for name, data in files.items():
        if name.endswith(".docx"):
            for i, p in enumerate(Document(BytesIO(data)).paragraphs, 1):
                result[name, f"P{i}"] = p.text
        else:
            book = load_workbook(BytesIO(data))
            sheet, = book.worksheets
            for row in sheet:
                for cell in row:
                    result[name, cell.coordinate] = cell.value
            book.close()
    return result


class OfflineCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for guard in (
            patch.object(tempfile, "tempdir", tmp.name),
            patch.object(app, "SESSIONS", {}),
            patch.dict(os.environ, LLM_API_KEY=""),
            patch("urllib.request.urlopen", side_effect=AssertionError("禁止外调")),
        ):
            guard.start()
            self.addCleanup(guard.stop)
        self.client = app.app.test_client()

    def upload(self, data, name):
        response = self.client.post("/api/session", data={"files": (data, name)})
        self.assertEqual(response.status_code, 200)
        self.sid = response.json["session"]
        return response.json

    def post(self, route, **kwargs):
        response = self.client.post("/api/" + route, json=dict(session=self.sid, **kwargs))
        self.assertEqual(response.status_code, 200)
        return response.json

    def export(self):
        response = self.client.get("/api/export/" + self.sid)
        self.assertEqual(response.status_code, 200)
        with zipfile.ZipFile(BytesIO(response.data)) as archive:
            self.assertIsNone(archive.testzip())
            files = {n: archive.read(n) for n in archive.namelist()}
        log = files.pop("修改记录.md").decode()
        return files, log


class Packages(OfflineCase):
    def test_office(self):
        self.run_package("1", "样例文件包.zip", "办公设备采购", 13, 10, "壹拾玖万捌仟伍佰元整")

    def test_cleaning(self):
        self.run_package("2", "样例文件包2.zip", "物业保洁", 8, 6, "玖万肆仟伍佰元整")

    def match(self, fixes, rows):
        self.assertEqual(len(fixes), len(rows))
        for row in rows:
            name = self.names[int(row["文件"])]
            found = [x for x in fixes if x["file"] == name and x["type"] == row["问题"]
                     and row["提示关键词"] in x["desc"]]
            self.assertEqual(len(found), 1, row)
            fix = found[0]
            self.assertEqual((fix["level"], fix["fixable"], fix["old"], fix["new"]),
                             (row["级别"], row["级别"] != "manual",
                              row["原值"] or None, row["建议值"] or None), row)
            yield row, fix

    def run_package(self, package, filename, project, count, actions, capital):
        rows = [r for r in CASES if r["包"] == package]
        source = (EVALUATION / filename).read_bytes()
        session = self.upload(BytesIO(source), filename)
        self.assertEqual(session["missing"], [])
        types = ["主任办公会材料", "中选通知书", "打分汇总表", "采购计划申请单", "评审书面报告"]
        if package == "1":
            types.append("采购计划申请单")
        self.names = {i: f"{i}.{project}-{t}." + ("docx" if i in (1, 2, 6) else "xlsx")
                      for i, t in enumerate(types, 1)}
        categories = {self.names[i]: "打分/评审表" if i in (3, 5) else t
                      for i, t in enumerate(types, 1)}
        self.assertEqual({f["name"]: f["category"] for f in session["files"]}, categories)
        # 从原包直接取字节，以文件编号对应两个 ZIP 的不同文件名编码。
        with zipfile.ZipFile(BytesIO(source)) as archive:
            originals = {self.names[int(Path(n).name.split(".")[0])]: archive.read(n)
                         for n in archive.namelist() if n.endswith((".docx", ".xlsx"))}
        expected = fields(originals)
        self.assertEqual(len(session["fixes"]), count)
        applied = []
        manual = []
        for row, fix in self.match(session["fixes"], rows):
            key = fix["file"], row["位置"]
            before = expected[key]
            if not fix["fixable"]:
                manual.append(row)
                continue
            old, new = fix["old"], fix["new"]
            if isinstance(before, str):
                self.assertEqual(before.count(old), 1, key)
                expected[key] = before.replace(old, new)
            else:
                self.assertEqual(before, float(old))
                expected[key] = float(new)
            self.assertEqual(self.post("fix", fix=fix)["applied"], 1, row)
            applied.append(fix)
        self.assertEqual(len(applied), actions)
        remaining = self.post("recheck")["fixes"]
        # v1.1 已知缺陷，修复联动时同步更新这段基线。
        conflicts = [x for x in remaining if x["type"] == "大写金额不一致"]
        self.assertEqual(len(conflicts), 1)
        conflict = conflicts[0]
        self.assertEqual((conflict["file"], conflict["old"], conflict["new"]),
                         (self.names[2], "捌万陆仟壹佰元整", capital))
        list(self.match([x for x in remaining if x != conflict], manual))
        exported, log = self.export()
        self.assertEqual(set(exported), set(originals))
        self.assertDictEqual(fields(exported), expected)
        self.assertEqual(log.count("\n- "), actions)
        for fix in applied:
            self.assertIn(f'{fix["file"]}：{fix["old"]} → {fix["new"]}（1 处）', log)
        self.assertEqual(self.post("fix", fix=conflict)["applied"], 1)
        list(self.match(self.post("recheck")["fixes"], manual))
        key = self.names[2], "P3"
        expected[key] = expected[key].replace(conflict["old"], capital)
        self.assertDictEqual(fields(self.export()[0]), expected)
        for fix in reversed(applied + [conflict]):
            restored = self.post("undo")
            self.assertEqual(restored["undone"], fix["file"])
        self.assertEqual(restored["docs"], session["docs"])
        self.assertEqual(restored["fixes"], session["fixes"])
        files, log = self.export()
        self.assertEqual(files, originals)
        self.assertNotIn("\n- ", log)


def word(*lines):
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    data = BytesIO()
    doc.save(data)
    data.seek(0)
    return data


class Controls(OfflineCase):
    def test_clean_and_missing(self):
        session = self.upload(word("项目名称：设备采购", "拟中选单位：北京华信科技有限公司。",
                                   "北京华信科技有限公司报价 90,000.00元。"), "办公会材料.docx")
        self.assertEqual(session["fixes"], [])
        self.assertCountEqual(session["missing"], ["中选通知书", "打分/评审表", "采购计划申请单"])
        self.assertIsNone(self.post("undo")["undone"])

    def test_valid_nonlowest_winner(self):
        from checker import check
        issues = check({"评审.docx": ["北京甲方有限公司报价 80,000.00元。",
                                     "北京乙方有限公司报价 90,000.00元。",
                                     "拟中选单位：北京乙方有限公司。"],
                        "中选通知书.docx": ["中选金额：90,000.00元"]})
        self.assertEqual(issues, [])

    def test_missing_key(self):
        self.upload(word("项目名称：设备采购"), "采购计划.docx")
        result = self.client.get("/api/llm/" + self.sid).json
        self.assertFalse(result["configured"])
        self.assertEqual(result["issues"], [])
        self.assertIn("未配置", result["msg"])

    def test_model_failure_and_timeout(self):
        for error in (TimeoutError("模拟超时"), RuntimeError("模拟调用失败")):
            with self.subTest(error=error), patch.dict(os.environ, LLM_API_KEY="fake"), \
                    patch.object(llm_extract.time, "sleep"), \
                    patch.object(llm_extract, "extract", side_effect=error) as extract:
                session = self.upload(word("xx："), "中选通知书.docx")
                extract.assert_not_called()
                result = self.client.get("/api/llm/" + self.sid).json
                extract.assert_called_once()
                self.assertIn(str(error), result["msg"])
                self.assertEqual(result["issues"], [])
                self.assertEqual(self.post("recheck")["fixes"], session["fixes"])
                self.assertEqual(session["fixes"][0]["type"], "模板残留")


class KnownRisks(OfflineCase):
    """描述 v1.1 的实际缺陷，修复时应将断言改为新的业务预期。"""

    def test_missing_winner_assumes_minimum(self):
        from checker import check
        issues = check({"评审.docx": ["北京甲方有限公司报价 80,000.00元。",
                                     "北京乙方有限公司报价 90,000.00元。"],
                        "中选通知书.docx": ["中选金额：90,000.00元"]})
        self.assertEqual([kind for _, kind, _ in issues], ["中选金额错误"])
        self.assertIn("80,000.00", issues[0][2])

    def test_unknown_judges_assumes_five(self):
        from openpyxl import Workbook
        book = Workbook()
        book.active.append(["单位", "总分", "平均分", "排名"])
        book.active.append(["北京华信科技有限公司", 260, 90, 1])
        data = BytesIO()
        book.save(data)
        data.seek(0)
        fix, = self.upload(data, "评审表.xlsx")["fixes"]
        self.assertEqual((fix["type"], fix["fixable"], fix["new"]),
                         ("总分加总错误", True, "450.00"))

    def test_equal_value_replaced_twice(self):
        data = word("项目名称：旧项目", "历史项目：旧项目", "项目名称：新项目", "项目名称：新项目")
        fix, = self.upload(data, "采购计划.docx")["fixes"]
        result = self.post("fix", fix=fix)
        self.assertEqual(result["applied"], 2)
        self.assertIn("历史项目：新项目", result["doc"])

    def test_fraction_rounded(self):
        data = word("（大写）壹万元整（小写）10,000.60元")
        fix, = self.upload(data, "采购计划.docx")["fixes"]
        self.assertEqual((fix["type"], fix["new"]), ("大写金额不一致", "壹万壹元整"))

    def test_duplicate_names_overwritten(self):
        data = BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            for folder in ("甲", "乙"):
                archive.writestr(folder + "/采购计划.docx", word(folder).getvalue())
        data.seek(0)
        session = self.upload(data, "同名.zip")
        self.assertEqual(session["docs"], {"采购计划.docx": "乙"})
