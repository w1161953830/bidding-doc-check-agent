"""生成脱敏样例文件集：一个采购项目的整套文件，预埋真实类型错误。
真实数据（基准）：项目=办公设备采购项目，预算=200000.00
  华信科技 报价198500.00 分数88.50 第1名 拟中选
  恒达商贸 报价199200.50 分数82.30 第2名
  明州电子 报价199800.00 分数79.60 第3名
预埋错误：
  E1 主任办公会材料：恒达报价写成199,200.00（差0.50元）
  E2 主任办公会材料：明州报价全角逗号 199，800.00
  E3 中选通知书：金额模板残留 86,100.00，收件人xx
  E4 打分表：项目名串台「安装窗帘」
  E5 主任办公会材料：标题「关于关于」重复词
"""
from docx import Document
from openpyxl import Workbook
import os

OUT = os.path.join(os.path.dirname(__file__), "sample")
os.makedirs(OUT, exist_ok=True)

# 1 主任办公会材料（Word）
d = Document()
d.add_paragraph("关于关于办公设备采购项目比选结果的请示")  # E5
d.add_paragraph("项目名称：办公设备采购项目")
d.add_paragraph("项目预算：200,000.00元，采用邀请比选方式。")
d.add_paragraph("参选单位共3家：北京华信科技有限公司、北京恒达商贸有限公司、北京明州电子有限公司。")
d.add_paragraph("北京华信科技有限公司报价198,500.00元，得分88.50分，排名第1；"
                "北京恒达商贸有限公司报价199,200.00元，得分82.30分，排名第2；"  # E1
                "北京明州电子有限公司报价199，800.00元，得分79.60分，排名第3。")  # E2
d.add_paragraph("拟中选单位：北京华信科技有限公司。")
d.save(f"{OUT}/1.办公设备采购-主任办公会材料.docx")

# 2 中选通知书（Word，模板残留）
d = Document()
d.add_paragraph("中选通知书")
d.add_paragraph("xx：")  # E3 收件人
d.add_paragraph("贵单位在办公设备采购项目比选中被确定为中选单位，中选金额为人民币（大写）捌万陆仟壹佰元整（小写）¥86,100.00元。")  # E3 金额
d.save(f"{OUT}/2.办公设备采购-中选通知书.docx")

# 3 打分汇总表（Excel，项目名串台）
wb = Workbook(); ws = wb.active; ws.title = "打分汇总"
ws.append(["项目名称", "安装窗帘"])  # E4
ws.append(["单位", "报价（元）", "得分", "排名"])
ws.append(["北京华信科技有限公司", 198500.00, 88.50, 1])
ws.append(["北京恒达商贸有限公司", 199200.50, 82.30, 2])
ws.append(["北京明州电子有限公司", 199800.00, 79.60, 3])
wb.save(f"{OUT}/3.办公设备采购-打分汇总表.xlsx")

# 4 采购计划申请单（Excel，无错误，作对照）
wb = Workbook(); ws = wb.active; ws.title = "采购计划"
ws.append(["项目名称", "办公设备采购项目"])
ws.append(["预算金额（元）", 200000.00])
ws.append(["采购方式", "邀请比选"])
wb.save(f"{OUT}/4.办公设备采购-采购计划申请单.xlsx")

print("sample files created in", OUT)

# --- v0.2 新增样例错误 ---
# E6 书面报告：总分加总错误（88.50 应为三位评委均分，总分写 260.00 实际 265.50）、排名与分数不一致
wb = Workbook(); ws = wb.active; ws.title = "评审报告"
ws.append(["项目名称", "办公设备采购项目"])
ws.append(["单位", "评委1", "评委2", "评委3", "总分", "平均分", "排名"])
ws.append(["北京华信科技有限公司", 88, 89, 88.5, 260.00, 88.50, 1])   # 总分应为265.50
ws.append(["北京恒达商贸有限公司", 82, 83, 81.9, 246.90, 82.30, 3])   # 分数第2却排第3
ws.append(["北京明州电子有限公司", 79, 80, 79.8, 238.80, 79.60, 2])   # 分数第3却排第2
ws.append(["评审日期", ""])  # E7 日期空白
wb.save(f"{OUT}/5.办公设备采购-评审书面报告.xlsx")

# E8 申请单补充：签字空白、采购方式与签章不一致
d = Document()
d.add_paragraph("采购计划申请单")
d.add_paragraph("项目名称：办公设备采购项目")
d.add_paragraph("采购方式：邀请比选")
d.add_paragraph("申报部门负责人签字：")
d.add_paragraph("主管领导签字：")
d.add_paragraph("比价人（签章）：")  # 比选项目误写比价人
d.save(f"{OUT}/6.办公设备采购-采购计划申请单.docx")
print("v0.2 sample added")
