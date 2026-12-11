"""项目名称：FinRipple；模块名称：成员 D 数据导出；负责人：TODO（姓名/学号）；用途：将公共 Repository 记录序列化为 CSV、Excel 或 JSON；对应实验：实验一、实验二。"""
import csv
import io
import json
import re
from datetime import date

from data_service.cleaner import stock_code as normalize_stock_code


DATASETS = {'companies', 'stocks', 'financials', 'news', 'documents'}
FORMATS = {'csv', 'xlsx', 'json'}

# 数据集字段契约（依据 docs/data_dictionary.md）：仅当筛选结果为空且全量样本也为空时，
# 用于保证 CSV/Excel 仍输出表头。字段名随数据集契约变化，不在前端硬编码。
DATASET_COLUMNS = {
    'companies': ('stock_code', 'company_name', 'stage_id', 'source_url'),
    'stocks': ('stock_code', 'trade_date', 'open', 'high', 'low', 'close',
               'volume', 'amount', 'turnover', 'outstanding_share',
               'adjust_type', 'source_url', 'fetched_at'),
    'financials': ('stock_code', 'period_end', 'disclosure_date', 'available_from',
                   'revenue', 'net_profit', 'assets', 'liabilities',
                   'operating_cash_flow', 'debt_ratio', 'gross_margin',
                   'net_profit_growth', 'source_url', 'fetched_at'),
    'news': ('news_id', 'title', 'content', 'published_at', 'source_url',
             'source', 'fetched_at', 'content_hash'),
    'documents': ('doc_id', 'stock_code', 'title', 'published_at', 'source_url',
                  'local_path', 'extracted_text', 'content_hash', 'pages',
                  'scanned_or_empty', 'fetched_at', 'period_end', 'coverage_type'),
}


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


def _valid_stock_codes(value):
    """验证并标准化逗号分隔的多个股票代码。

    参数：value 为逗号分隔的代码文本、代码序列，None/空串表示不筛选。
    返回值：去重且保持原顺序的 000001.SZ 形式代码列表或 None；任一代码非法抛出 ValueError。
    """
    if value in (None, ''):
        return None
    items = value if isinstance(value, (list, tuple)) else str(value).split(',')
    codes = []
    for item in items:
        text = str(item).strip()
        # 允许多选控件产生空项（例如末尾逗号），但至少保留一个有效代码。
        if not text:
            continue
        try:
            code = normalize_stock_code(text)
        except (TypeError, ValueError) as error:
            raise ValueError(f'stock_codes 无效：{error}') from error
        # 去重但保留调用方顺序，避免重复代码影响导出条数。
        if code not in codes:
            codes.append(code)
    return codes or None


def _rows(repository, dataset, stock_codes, start_date, end_date, keyword):
    """从统一 Repository 查询并筛选指定数据集。

    参数：repository 为公共数据访问对象；dataset 为数据集名；stock_codes 为规范化代码列表或 None；start_date、end_date、keyword 为可选筛选条件。
    返回值：满足条件的字典记录列表。
    """
    # 多选导出时按代码集合过滤，单代码导出复用同一路径，口径与统计接口一致。
    codes = stock_codes or None
    if dataset == 'companies':
        rows = repository.get_companies()
        # 按所选企业代码集合筛选，避免“选中企业却下载全部企业”的歧义。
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


def _columns(repository, dataset, rows):
    """确定导出列顺序；空结果时回退到同数据集全量样本或字段契约。

    参数：repository 为公共数据访问对象；dataset 为数据集名；rows 为当前筛选结果。
    返回值：列名字符串列表。CSV/Excel 即使 0 条记录也写出表头，避免只下载到 BOM。
    """
    if rows:
        return list(dict.fromkeys(key for row in rows for key in row))
    # 筛选为空时用同数据集的全量样本推断字段，保持与有记录时完全相同的列顺序。
    sample = _rows(repository, dataset, None, None, None, '')
    if sample:
        return list(dict.fromkeys(key for row in sample for key in row))
    return list(DATASET_COLUMNS.get(dataset, ()))


def _serialize(rows, file_format, columns=None):
    """将字典记录序列化为指定文件格式。

    参数：rows 为 Repository 记录列表；file_format 为 csv、xlsx 或 json；
          columns 为列顺序（缺省时从记录推断）。
    返回值：(二进制流, MIME 类型, 扩展名)。空记录仍写出带表头的有效文件。
    """
    if file_format == 'json':
        stream = io.BytesIO(json.dumps(rows, ensure_ascii=False, allow_nan=False,
                                       indent=2).encode('utf-8'))
        return stream, 'application/json; charset=utf-8', 'json'

    columns = list(columns) if columns else list(dict.fromkeys(key for row in rows for key in row))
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
                 start_date=None, end_date=None, keyword='', stock_codes=None):
    """校验筛选参数并生成可下载文件流。

    参数：repository 为公共数据访问对象；dataset 为支持的数据集；file_format 为 csv、xlsx 或 json；
          stock_code 为兼容的单代码筛选；stock_codes 为逗号分隔的多代码筛选（两者可同时使用，取并集）；
          其余参数为可选筛选条件。
    返回值：(二进制流, MIME 类型, 下载文件名, 记录数)。非法参数、代码或日期抛出 ValueError。
    """
    if dataset not in DATASETS:
        raise ValueError(f'dataset 必须为 {", ".join(sorted(DATASETS))}')
    if file_format not in FORMATS:
        raise ValueError('format 必须为 csv、xlsx 或 json')
    single_code = _valid_stock_code(stock_code)
    multiple_codes = _valid_stock_codes(stock_codes)
    codes = [single_code] if single_code else []
    for code in multiple_codes or []:
        # 兼容旧参数 stock_code 并支持前端多选 stock_codes，重复代码只导出一次。
        if code not in codes:
            codes.append(code)
    start_date = _valid_date(start_date, 'start_date')
    end_date = _valid_date(end_date, 'end_date')
    if start_date and end_date and start_date > end_date:
        raise ValueError('start_date 不能晚于 end_date')
    rows = _rows(repository, dataset, codes or None, start_date, end_date, keyword)
    columns = _columns(repository, dataset, rows)
    stream, content_type, extension = _serialize(rows, file_format, columns)
    return stream, content_type, f'finripple-{dataset}.{extension}', len(rows)
