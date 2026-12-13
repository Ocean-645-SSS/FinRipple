"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：文件与 MySQL 联调验证
负责人：待填写
学号：待填写
模块功能：对真实快照验证两种 Repository 和 Flask 数据接口。
对应实验：实验二
"""
import getpass
import json
import os
from decimal import Decimal
from pathlib import Path
from flask import Flask
from data_service.repository import FileRepository
from data_service.database import MySQLRepository
from data_service.routes import bp


def main():
    """通过交互式密码连接数据库，比较真实查询和接口响应并保存结果。"""
    os.environ['MYSQL_USER'] = os.environ.get('MYSQL_USER') or input('MySQL 用户名 [root]: ').strip() or 'root'
    os.environ['MYSQL_PASSWORD'] = os.environ.get('MYSQL_PASSWORD') or getpass.getpass('MySQL 密码（输入时不显示）: ')
    os.environ.setdefault('MYSQL_DATABASE', 'finripple')
    file_repo, mysql_repo = FileRepository('data/sample'), MySQLRepository()
    args = (['300750.SZ'], '2025-01-02', '2025-01-10')
    first = file_repo.get_stock_prices(*args)
    second = mysql_repo.get_stock_prices(*args)
    keys = ('stock_code', 'trade_date', 'open', 'high', 'low', 'close', 'volume', 'adjust_type')
    normalize = lambda rows: sorted([{k: row.get(k) for k in keys} for row in rows], key=lambda x: x['trade_date'])
    if normalize(first) != normalize(second):
        raise AssertionError('文件和 MySQL 行情核心字段不一致')
    file_fin = file_repo.get_financials(['300750.SZ'], '2025-12-31')
    mysql_fin = mysql_repo.get_financials(['300750.SZ'], '2025-12-31')
    if {(r['period_end'], r['disclosure_date']) for r in file_fin} != {(r['period_end'], r['disclosure_date']) for r in mysql_fin}:
        raise AssertionError('文件和 MySQL 财务截止日结果不一致')
    # 对照完整快照公共字段，允许数据库保有额外记录，但不允许快照记录缺失。
    parity = {}
    for name, key, fields, local, remote in (
        ('financials', ('stock_code','period_end','disclosure_date'),
         ('available_from','revenue','net_profit','assets','liabilities','operating_cash_flow'),
         file_repo.get_financials(), mysql_repo.get_financials()),
        ('news', ('news_id',), ('title','content','published_at','source_url'),
         file_repo.get_news(), mysql_repo.get_news()),
        ('documents', ('doc_id',), ('stock_code','title','source_url','published_at','pages'),
         file_repo.get_documents(), mysql_repo.get_documents()),
    ):
        index = {tuple(row[k] for k in key): row for row in remote}
        for row in local:
            identity = tuple(row[k] for k in key)
            assert identity in index, (name, identity, '缺少快照记录')
            for field in fields:
                left, right = row.get(field), index[identity].get(field)
                # 金额列按数据库两位小数存储，比较允许半分量化差。
                if name == 'financials' and field != 'available_from' and left is not None and right is not None:
                    assert abs(Decimal(str(left)) - Decimal(str(right))) <= Decimal('0.005'), (name, identity, field)
                else:
                    assert left == right, (name, identity, field)
        parity[name] = {'snapshot': len(local), 'database': len(remote)}
    for cutoff in ('2023-12-31','2024-12-31','2025-12-31','2026-12-05'):
        for repo in (file_repo, mysql_repo):
            rows = repo.get_financials(as_of_date=cutoff)
            assert all(r['disclosure_date'] <= cutoff and r['available_from'] <= cutoff for r in rows)
        expected = len(file_repo.get_financials(as_of_date=cutoff))
        actual = len(mysql_repo.get_financials(as_of_date=cutoff))
        assert expected == actual, (cutoff, expected, actual)
    app = Flask(__name__)
    app.config['DATA_REPOSITORY'] = mysql_repo
    app.register_blueprint(bp)
    client = app.test_client()
    checks = {}
    for url in ('/api/companies', '/api/stocks?stock_code=300750&start_date=2025-01-02&end_date=2025-01-10',
                '/api/financials?stock_code=300750&end_date=2025-12-31', '/api/news?start_date=2023-01-01&end_date=2025-12-31', '/api/documents', '/api/data/quality'):
        response = client.get(url)
        if response.status_code != 200:
            raise AssertionError(f'{url}: {response.status_code}')
        checks[url] = {'status': response.status_code, 'total': (response.json['data'] or {}).get('total')}
        app.config['DATA_REPOSITORY'] = file_repo
        file_result = client.get(url)
        app.config['DATA_REPOSITORY'] = mysql_repo
        assert file_result.status_code == 200
        assert checks[url]['total'] == (file_result.json['data'] or {}).get('total'), url
    bad = client.get('/api/stocks?start_date=2025-02-30')
    if bad.status_code != 400:
        raise AssertionError('非法日期未返回 400')
    result = {'stock_file_mysql_equal': True, 'stock_rows': len(first), 'finance_as_of_file_mysql_equal': True,
              'finance_as_of_rows': len(file_fin), 'snapshot_parity': parity, 'api': checks, 'invalid_date_status': bad.status_code}
    Path('data/runtime').mkdir(parents=True, exist_ok=True)
    Path('data/runtime/integration_validation.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
