"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：前复权快照
负责人：待填写
学号：待填写
模块功能：独立保存新浪前复权数据和分阶段统计。
对应实验：实验一、实验二
"""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from data_service.cleaner import clean_prices
from data_service.repository import FileRepository
from scripts.collect_data import save_csv


def main():
    """逐股采集 2023—2025 年前复权日线，对照不复权交易日和成交量。"""
    root = Path('data/sample')
    repo = FileRepository(root)
    rows, reports = [], {}
    rawdir = root / 'qfq_raw'
    rawdir.mkdir(exist_ok=True)
    previous = repo._load('stock_prices_qfq')
    for company in repo.get_companies():
        code = company['stock_code']
        symbol = code[-2:].lower() + code[:6]
        try:
            result = subprocess.run([sys.executable, '-m', 'data_service.sina_worker', symbol,
                                     '20230101', '20251231', 'qfq'], capture_output=True,
                                    check=True, timeout=40, encoding='utf-8')
            raw = json.loads(result.stdout)
            fetched = datetime.now().astimezone().isoformat()
            (rawdir / (code + '.json')).write_text(result.stdout, encoding='utf-8')
            # 新浪成交量字段已按股计，复权仅改变价格。
            normalized = [dict(r, trade_date=r['date'][:10], stock_code=code, adjust_type='qfq',
                               source_url=f'https://finance.sina.com.cn/realstock/company/{symbol}/hisdata_klc2/klc_kl.js',
                               fetched_at=fetched) for r in raw]
            clean, report = clean_prices(normalized)
            if not clean:
                raise ValueError('无有效前复权行情')
            baseline = {r['trade_date']: r['volume'] for r in repo.get_stock_prices([code])}
            report.update(source_records=len(raw), normalized_records=len(normalized),
                          missing_dates=sorted(baseline.keys() - {r['trade_date'] for r in clean}),
                          volume_mismatches=sum(r['trade_date'] in baseline and r['volume'] != baseline[r['trade_date']] for r in clean))
            rows.extend(clean)
            reports[code] = report
        except Exception as exc:
            rows.extend(r for r in previous if r['stock_code'] == code)
            reports[code] = {'failure': type(exc).__name__}
    save_csv(root / 'stock_prices_qfq.csv', rows)
    (root / 'qfq_quality.json').write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding='utf-8')
    print('qfq_rows', len(rows), 'failures', sum('failure' in r for r in reports.values()))


if __name__ == '__main__':
    main()
