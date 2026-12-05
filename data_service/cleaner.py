"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：数据清洗
负责人：待填写
学号：待填写
模块功能：标准化代码和日期，校验行情并生成质量统计。
对应实验：实验一、实验二
"""
import math
import re
from datetime import date


def stock_code(value):
    """标准化 A 股代码；参数为原始代码，返回带交易所后缀的字符串，无效时抛 ValueError。"""
    value = str(value).strip().upper()
    if re.fullmatch(r'\d{6}\.(SH|SZ|BJ)', value):
        return value
    if not re.fullmatch(r'\d{6}', value):
        raise ValueError('股票代码必须为六位数字或带交易所后缀的代码')
    if value.startswith(('6', '9')):
        suffix = 'SH'
    elif value.startswith(('0', '2', '3')):
        suffix = 'SZ'
    elif value.startswith(('4', '8')):
        suffix = 'BJ'
    else:
        raise ValueError('无法识别交易所')
    return value + '.' + suffix


def iso_date(value):
    """校验日期；参数为 ISO 日期字符串，返回标准日期，无效时抛 ValueError。"""
    return date.fromisoformat(str(value)).isoformat()


def clean_prices(records):
    """清洗行情；records 为字典列表，返回清洗结果和质量统计；不填充缺失值。"""
    result, seen, duplicates, invalid = [], set(), 0, 0
    fields = ('open', 'high', 'low', 'close', 'volume')
    for source in records:
        row = dict(source)
        try:
            row['stock_code'] = stock_code(row['stock_code'])
            row['trade_date'] = iso_date(row['trade_date'])
            row['adjust_type'] = row.get('adjust_type') or 'none'
            for field in fields:
                value = row.get(field)
                row[field] = None if value in (None, '') else float(value)
                if row[field] is not None and (not math.isfinite(row[field]) or row[field] < 0):
                    raise ValueError('非有限值或负值')
            # 只拒绝不可能的 OHLC 组合，不将真实极端涨跌误判为错误。
            prices = [row.get(k) for k in ('open', 'close', 'low')]
            if row['high'] is not None and any(x is not None and x > row['high'] for x in prices):
                raise ValueError('最高价与其他价格冲突')
            if row['low'] is not None and any(row.get(k) is not None and row[k] < row['low'] for k in ('open', 'close')):
                raise ValueError('最低价与其他价格冲突')
            key = (row['stock_code'], row['trade_date'], row['adjust_type'])
        except (ValueError, TypeError, KeyError):
            invalid += 1
            continue
        if key in seen:
            duplicates += 1
            continue
        seen.add(key)
        result.append(row)
    result.sort(key=lambda x: (x['stock_code'], x['trade_date']))
    missing = {field: sum(row[field] is None for row in result) for field in fields}
    coverage = {}
    for row in result:
        dates = coverage.setdefault(row['stock_code'], [])
        dates.append(row['trade_date'])
    report = {'raw_count': len(records), 'clean_count': len(result), 'duplicates': duplicates,
              'invalid': invalid, 'missing': missing,
              'missing_ratio': {k: v / len(result) if result else None for k, v in missing.items()},
              'coverage': {k: {'start': min(v), 'end': max(v), 'count': len(v)} for k, v in coverage.items()}}
    return result, report
