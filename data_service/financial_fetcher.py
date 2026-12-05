"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：财务数据采集
负责人：待填写
学号：待填写
模块功能：读取东方财富公开业绩报告并保留披露日期；未提供字段保留缺失。
对应实验：实验一、实验二
"""
import math
import time
import requests
from .cleaner import stock_code, iso_date

URL = 'https://datacenter-web.eastmoney.com/api/data/v1/get'


def fetch_financials(code, period_end, retries=2):
    """采集单只股票指定季度财务；输入代码、报告期和重试次数，返回记录及原始响应。"""
    code, period_end = stock_code(code), iso_date(period_end)
    params = {'reportName': 'RPT_LICO_FN_CPD', 'columns': 'ALL', 'pageSize': '10', 'pageNumber': '1',
              'filter': f'(REPORTDATE=\'{period_end}\')(SECURITY_CODE="{code[:6]}")'}
    for attempt in range(retries + 1):
        try:
            # 参数化 URL、有限超时；来源未提供的指标不估算，缺少公告日期不能用于历史截面。
            response = requests.get(URL, params=params, timeout=15)
            response.raise_for_status()
            payload = response.json()
            if not payload.get('success'):
                raise ValueError('财务数据源返回失败')
            records = []
            for raw in (payload.get('result') or {}).get('data', []):
                if str(raw.get('SECURITY_CODE', '')) != code[:6]:
                    continue
                def number(field):
                    """读取有限数值；field 为来源字段，缺失或非有限值返回 None。"""
                    try:
                        value = float(raw[field])
                        return value if math.isfinite(value) else None
                    except (KeyError, TypeError, ValueError):
                        return None
                disclosure = raw.get('NOTICE_DATE')
                dates = [str(raw[key])[:10] for key in ('NOTICE_DATE', 'UPDATE_DATE') if raw.get(key)]
                available_from = max(dates) if disclosure and dates else None
                records.append({'stock_code': code, 'period_end': period_end,
                                'disclosure_date': str(disclosure)[:10] if disclosure else None, 'available_from': available_from,
                                'revenue': number('TOTAL_OPERATE_INCOME'), 'net_profit': number('PARENT_NETPROFIT'),
                                'assets': None, 'liabilities': None, 'operating_cash_flow': None,
                                'source_url': 'https://data.eastmoney.com/bbsj/',
                                'net_profit_definition': '归属于母公司股东的净利润'})
            return records, payload
        except (requests.RequestException, ValueError):
            if attempt == retries:
                raise
            time.sleep(2 ** attempt)
