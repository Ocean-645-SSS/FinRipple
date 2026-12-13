"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：行情增量采集
负责人：待填写
学号：待填写
模块功能：按已成功请求的日期区间采集缺口，并保存真实行情及质量统计。
对应实验：实验一、实验二
"""
import argparse
import csv
import json
from datetime import date, timedelta
from pathlib import Path
from data_service.cleaner import clean_prices, iso_date, stock_code
from data_service.stock_fetcher import fetch_prices
from data_service.repository import FileRepository


def missing_ranges(start, end, covered):
    """计算未成功请求的日期区间；输入起止日期与已完成区间，返回闭区间列表。"""
    pending = [(date.fromisoformat(start), date.fromisoformat(end))]
    for left, right in covered:
        a, b = date.fromisoformat(left), date.fromisoformat(right)
        updated = []
        for low, high in pending:
            if b < low or a > high:
                updated.append((low, high))
            else:
                if a > low:
                    updated.append((low, a - timedelta(days=1)))
                if b < high:
                    updated.append((b + timedelta(days=1), high))
        pending = updated
    return [(a.isoformat(), b.isoformat()) for a, b in pending]


def repair_ranges(start, end, covered, present, witnessed):
    """返回未请求区间及有同股成交证据的缺失日，避免把停牌和休市当成漏采。"""
    gaps = missing_ranges(start, end, covered)
    known_missing = {day for day in witnessed - present if start <= day <= end}
    repairs = [(day, day) for day in sorted(known_missing)
               if not any(left <= day <= right for left, right in gaps)]
    return sorted(gaps + repairs)


def save_csv(path, rows):
    """原子保存行情；输入路径和记录，先写临时文件再替换原文件。"""
    if not rows:
        return
    columns = sorted({key for row in rows for key in row})
    temporary = path.with_suffix('.tmp')
    with temporary.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def main():
    """按命令行采集每家公司缺失区间，逐公司保存并输出质量报告。"""
    parser = argparse.ArgumentParser()
    parser.add_argument('--codes', required=True)
    parser.add_argument('--start', default='2023-01-01')
    parser.add_argument('--end', default='2025-12-31')
    parser.add_argument('--output', default='data/runtime')
    args = parser.parse_args()
    start, end = iso_date(args.start), iso_date(args.end)
    if start > end:
        raise ValueError('起始日期晚于结束日期')
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=True)
    repository = FileRepository(root)
    rows = repository.get_stock_prices()
    witness_rows = repository._load('stock_prices_qfq')
    witness_path = root / 'stock_observed_dates.json'
    observed = json.loads(witness_path.read_text(encoding='utf-8')) if witness_path.exists() else {}
    # 只记录同一股票确实出现过的成交日；共同市场日不能证明它当天未停牌。
    witnesses = {code: set(days) for code, days in observed.items()}
    for row in rows + witness_rows:
        witnesses.setdefault(row['stock_code'], set()).add(row['trade_date'])
    manifest_path = root / 'stock_coverage.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else {}
    # 清单不可脱离数据文件使用，避免误跳过未保存的记录。
    if not rows:
        manifest = {}
    errors, requested, skipped, total_fetched = [], 0, 0, 0
    for raw_code in args.codes.split(','):
        try:
            code = stock_code(raw_code)
            present = {r['trade_date'] for r in rows if r['stock_code'] == code}
            covered = manifest.get(code, []) if present else []
            gaps = repair_ranges(start, end, covered, present, witnesses.get(code, set()))
            if not gaps:
                skipped += 1
            for left, right in gaps:
                requested += 1
                fresh, quality = fetch_prices(code, left, right)
                if not fresh:
                    raise ValueError('来源返回空数据，无法确认该区间完整性')
                total_fetched += len(fresh)
                rows, _ = clean_prices(rows + fresh)
                save_csv(root / 'stock_prices.csv', rows)
                witnesses.setdefault(code, set()).update(r['trade_date'] for r in fresh)
                manifest.setdefault(code, []).append([left, right])
                manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        except Exception as exc:
            errors.append({'stock_code': raw_code, 'error': str(exc)})
    witness_path.write_text(json.dumps({code: sorted(days) for code, days in witnesses.items()}), encoding='utf-8')
    _, report = clean_prices(rows)
    report.update({'failed': errors, 'requested_companies': len(args.codes.split(',')), 'requests': requested,
                   'skipped_companies': skipped, 'fetched': total_fetched})
    (root / 'quality_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
