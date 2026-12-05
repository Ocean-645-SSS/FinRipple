"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：PDF 文本解析
负责人：待填写
学号：待填写
模块功能：按页提取 PDF 文本，标记可能的扫描版。
对应实验：实验一、实验二
"""


def parse_pdf(path):
    """解析 PDF；path 为本地文件路径，返回页码文本及扫描件标记；损坏文件抛异常。"""
    import pdfplumber
    with pdfplumber.open(path) as pdf:
        pages = [{'page': i, 'text': page.extract_text() or ''} for i, page in enumerate(pdf.pages, 1)]
    return {'page_count': len(pages), 'pages': pages, 'scanned_or_empty': not any(p['text'].strip() for p in pages)}
