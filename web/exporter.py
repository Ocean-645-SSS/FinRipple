"""项目名称：FinRipple；模块名称：成员 D 数据导出；负责人：TODO（姓名/学号）；用途：将公共 Repository 记录序列化为 CSV、Excel 或 JSON；对应实验：实验一、实验二。"""
import csv
import io
import json
import re
from datetime import date

from data_service.cleaner import stock_code as normalize_stock_code


DATASETS = {'companies', 'stocks', 'financials', 'news', 'documents'}
FORMATS = {'csv', 'xlsx', 'json'}


def _valid_date(value, name):
    """验证可选日期参数。

    参数：value 为日期文本或 None；name 为参数名。
    返回值：规范化的 YYYY-MM-DD 文本或 None；非法日期抛出 ValueError。
    """
    if value in (None, ''):
        return None
    text = str(value).strip()
    # 公共契约只接受 YYYY-MM-DD；先做格式检查，避免 fromisoformat 接受 20250101 等紧凑写法。
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', text):
        raise ValueError(f'{name} 必须为 YYYY-MM-DD 日期')
    try:
        return date.fromisoformat(text).isoformat()
    except (TypeError, ValueError) as error:
        raise ValueError(f'{name} 必须为 YYYY-MM-DD 日期') from error


def _valid_stock_code(value):
    """验证并标准化可选股票代码。

    参数：value 为六位代码或带交易所后缀的代码，None/空串表示不筛选。
    返回值：000001.SZ 形式的代码或 None；非法代码抛出 ValueError。
    """
    if value in (None, ''):
        return None
    try:
        # 复用成员 B 的公共清洗规则，保证导出与行情/财务接口的代码口径一致。
        return normalize_stock_code(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f'stock_code 无效：{error}') from error


def _rows(repository, dataset, stock_code, start_date, end_date, keyword):
    """从统一 Repository 查询并筛选指定数据集。

    参数：repository 为公共数据访问对象；dataset 为数据集名；stock_code、start_date、end_date、keyword 为可选筛选条件。
    返回值：满足条件的字典记录列表。
    """
    codes = [stock_code] if stock_code else None
    if dataset == 'companies':
        rows = repository.get_companies()
        # 单企业筛选时也只导出该企业，避免“选中一家却下载全部企业”的歧义。
        if codes:
            rows = [row for row in rows if row.get('stock_code') in codes]
    elif dataset == 'stocks':
        rows = repository.get_stock_prices(codes, start_date, end_date)
    elif dataset == 'financials':
        rows = repository.get_financials(codes, end_date)
        if start_date:
            rows = [row for row in rows if (row.get('period_end') or '') >= start_date]
    elif dataset == 'news':
        rows = repository.get_news(codes, start_date, end_date)
    else:
        rows = repository.get_documents(codes)
        rows = [row for row in rows
                if (not start_date or (row.get('published_at') or '')[:10] >= start_date)
                and (not end_date or (row.get('published_at') or '')[:10] <= end_date)]
    if keyword:
        needle = keyword.casefold()
        rows = [row for row in rows
                if needle in ' '.join(str(value or '') for value in row.values()).casefold()]
    return rows


def _serialize(rows, file_format):
    """将字典记录序列化为指定文件格式。

    参数：rows 为 Repository 记录列表；file_format 为 csv、xlsx 或 json。
    返回值：(二进制流, MIME 类型, 扩展名)。空记录仍写出有效空文件。
    """
    if file_format == 'json':
        stream = io.BytesIO(json.dumps(rows, ensure_ascii=False, allow_nan=False,
                                       indent=2).encode('utf-8'))
        return stream, 'application/json; charset=utf-8', 'json'

    columns = list(dict.fromkeys(key for row in rows for key in row))
    if file_format == 'csv':
        text = io.StringIO(newline='')
        writer = csv.DictWriter(text, fieldnames=columns, extrasaction='ignore')
        if columns:
            writer.writeheader()
            writer.writerows(rows)
        stream = io.BytesIO(('\ufeff' + text.getvalue()).encode('utf-8'))
        # 只声明基础 MIME；Flask/Werkzeug 会为文本响应补一次 charset，避免重复 charset。
        return stream, 'text/csv', 'csv'

    from openpyxl import Workbook
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = 'data'
    if columns:
        sheet.append(columns)
        for row in rows:
            # Excel 单元格不能直接保存嵌套对象，将其序列化为可读 JSON 文本。
            sheet.append([json.dumps(row.get(key), ensure_ascii=False, allow_nan=False)
                          if isinstance(row.get(key), (dict, list)) else row.get(key)
                          for key in columns])
    output = io.BytesIO()
    workbook.save(output)
    output.seek(0)
    return output, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'xlsx'


def build_export(repository, dataset, file_format, stock_code=None,
                 start_date=None, end_date=None, keyword=''):
    """校验筛选参数并生成可下载文件流。

    参数：repository 为公共数据访问对象；dataset 为支持的数据集；file_format 为 csv、xlsx 或 json；其余参数为可选筛选条件。
    返回值：(二进制流, MIME 类型, 下载文件名, 记录数)。非法参数、代码或日期抛出 ValueError。
    """
    if dataset not in DATASETS:
        raise ValueError(f'dataset 必须为 {", ".join(sorted(DATASETS))}')
    if file_format not in FORMATS:
        raise ValueError('format 必须为 csv、xlsx 或 json')
    stock_code = _valid_stock_code(stock_code)
    start_date = _valid_date(start_date, 'start_date')
    end_date = _valid_date(end_date, 'end_date')
    if start_date and end_date and start_date > end_date:
        raise ValueError('start_date 不能晚于 end_date')
    rows = _rows(repository, dataset, stock_code, start_date, end_date, keyword)
    stream, content_type, extension = _serialize(rows, file_format)
    return stream, content_type, f'finripple-{dataset}.{extension}', len(rows)
