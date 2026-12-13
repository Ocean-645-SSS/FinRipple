"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：财务快照采集
负责人：待填写
学号：待填写
模块功能：采集企业年度报表并保留来源原始响应与保守可用日期。
对应实验：实验一、实验二
"""
import csv
import sys
import json
import math
from datetime import datetime
from pathlib import Path
import requests
from data_service.repository import FileRepository

URL = 'https://datacenter-web.eastmoney.com/api/data/v1/get'
REPORTS = {'profit': 'RPT_LICO_FN_CPD', 'balance': 'RPT_DMSK_FN_BALANCE', 'cash': 'RPT_DMSK_FN_CASHFLOW'}


def source_rows(code, report, retries=2):
    """按企业和报告类型获取原始记录；返回字典列表，失败抛异常。"""
    import time
    field = 'REPORTDATE' if report == REPORTS['profit'] else 'REPORT_DATE'
    params = {'reportName': report, 'columns': 'ALL', 'pageSize': '100', 'pageNumber': '1',
              'sortColumns': field, 'sortTypes': '-1', 'filter': f"(SECURITY_CODE=\"{code[:6]}\")({field}>='2023-01-01')({field}<='2025-12-31')"}
    for attempt in range(retries + 1):
        try:
            response = requests.get(URL, params=params, timeout=15)
            response.raise_for_status()
            data = response.json()
            if not data.get('success'):
                raise ValueError(str(data.get('message')))
            result = data.get('result') or {}
            if result.get('pages', 0) > 1:
                raise ValueError('财务结果超过一页，避免截断')
            return result.get('data') or []
        except (requests.RequestException, ValueError):
            if attempt == retries:
                raise
            time.sleep(1 + attempt)


def finite(value):
    """将来源数值转为有限浮点数；缺失或无效时返回 None。"""
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (ValueError, TypeError):
        return None


def main():
    """采集研究企业 2023—2025 年报，生成 CSV 和原始来源 JSON。"""
    root = Path('data/sample')
    quarterly = '--quarterly' in sys.argv
    stem = 'financials_quarterly' if quarterly else 'financials'
    records, original, failures = [], [], []
    previous_records = FileRepository(root)._load(stem)
    raw_path = root / (stem + '_raw.json')
    previous_raw = json.loads(raw_path.read_text(encoding='utf-8')) if raw_path.exists() else []
    for company in FileRepository(root).get_companies():
        code = company['stock_code']
        try:
            data = {name: source_rows(code, report) for name, report in REPORTS.items()}
            original.append({'stock_code': code, 'fetched_at': datetime.now().astimezone().isoformat(), 'reports': data})
            # 只合并同一报告期；保守地把各来源的公告/更新日期取最晚值作为可用日期。
            for profit in data['profit']:
                period = str(profit.get('REPORTDATE') or '')[:10]
                if period[5:] not in (('03-31', '06-30', '09-30') if quarterly else ('12-31',)):
                    continue
                matching = {}
                for name in ('balance', 'cash'):
                    matches = [x for x in data[name] if str(x.get('REPORT_DATE') or '')[:10] == period]
                    matching[name] = matches[0] if matches else {}
                all_sources = [profit, matching['balance'], matching['cash']]
                dates = [str(r.get(k))[:10] for r in all_sources for k in ('NOTICE_DATE', 'UPDATE_DATE') if r.get(k)]
                disclosure = str(profit.get('NOTICE_DATE') or '')[:10] or None
                available = max(dates) if dates and disclosure else None
                assets, liabilities = finite(matching['balance'].get('TOTAL_ASSETS')), finite(matching['balance'].get('TOTAL_LIABILITIES'))
                row = {'stock_code': code, 'period_end': period, 'disclosure_date': disclosure, 'available_from': available,
                       'revenue': finite(profit.get('TOTAL_OPERATE_INCOME')), 'net_profit': finite(profit.get('PARENT_NETPROFIT')),
                       'assets': assets, 'liabilities': liabilities, 'operating_cash_flow': finite(matching['cash'].get('NETCASH_OPERATE')),
                       'debt_ratio': liabilities / assets if liabilities is not None and assets else None,
                       'gross_margin': finite(profit.get('XSMLL')) / 100 if finite(profit.get('XSMLL')) is not None else None,
                       'net_profit_growth': finite(profit.get('SJLTZ')) / 100 if finite(profit.get('SJLTZ')) is not None else None,
                       'source_url': 'https://data.eastmoney.com/bbsj/', 'fetched_at': original[-1]['fetched_at']}
                records.append(row)
            print(code, '累计', len(records), flush=True)
        except Exception as exc:
            failures.append({'stock_code': code, 'error': str(exc)})
            # 本次单个企业失败时保留上次真实结果，且在质量报告中显式标为未更新。
            records.extend(row for row in previous_records if row.get('stock_code') == code)
            original.extend(row for row in previous_raw if row.get('stock_code') == code)
            print(code, '失败，保留旧快照', str(exc), flush=True)
    records.sort(key=lambda r: (r['stock_code'], r['period_end'], r['disclosure_date'] or ''))
    if records:
        with (root / (stem + '.csv')).open('w', encoding='utf-8', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    raw_path.write_text(json.dumps(original, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    report = {'financial_records': len(records), 'companies_requested': len(FileRepository(root).get_companies()), 'failures': failures,
              'missing': {k: sum(r[k] is None for r in records) for k in ('disclosure_date', 'available_from', 'revenue', 'net_profit', 'assets', 'liabilities', 'operating_cash_flow', 'gross_margin', 'net_profit_growth')}}
    (root / ('financial_quarterly_quality.json' if quarterly else 'financial_quality.json')).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))
    if failures:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
