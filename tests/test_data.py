"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：数据服务测试
负责人：待填写
学号：待填写
模块功能：使用明确的虚构夹具验证清洗、时间过滤与 Flask 接口。
对应实验：实验一、实验二
"""
import csv
import io
import json
import pytest
from flask import Flask
from data_service.cleaner import stock_code, iso_date, clean_prices
from data_service.repository import FileRepository
from data_service.routes import bp


def test_code_and_dates():
    """验证代码保留前导零及非法日期被拒绝；无参数与返回值。"""
    assert stock_code('000001') == '000001.SZ'
    assert stock_code('600000') == '600000.SH'
    assert iso_date('2025-12-31') == '2025-12-31'
    with pytest.raises(ValueError):
        iso_date('2025-02-30')


def test_cleaning_preserves_extreme_changes():
    """验证重复及非法数据统计，真实可能的极端波动不会被删除。"""
    row = {'stock_code': '000001', 'trade_date': '2025-01-03', 'open': 1, 'close': 9, 'high': 10, 'low': 1, 'volume': 100}
    records, report = clean_prices([row, row, dict(row, high=-1)])
    assert len(records) == 1
    assert report['duplicates'] == 1 and report['invalid'] == 1
    assert records[0]['close'] == 9


def test_no_financial_future_leakage(tmp_path):
    """验证未披露及未来披露数据不会进入历史截面。"""
    with (tmp_path / 'financials.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['stock_code', 'period_end', 'disclosure_date'])
        writer.writeheader()
        writer.writerows([{'stock_code': '000001.SZ', 'period_end': '2024-12-31', 'disclosure_date': x} for x in ('2025-04-01', '', '2025-01-15')])
    rows = FileRepository(tmp_path).get_financials(['000001.SZ'], '2025-02-01')
    assert [r['disclosure_date'] for r in rows] == ['2025-01-15']


def test_api(tmp_path):
    """验证空结果、非法日期和恶意上传；使用独立临时目录。"""
    app = Flask(__name__)
    app.config['DATA_DIR'] = str(tmp_path)
    app.register_blueprint(bp)
    client = app.test_client()
    assert client.get('/api/stocks').json['data']['items'] == []
    assert client.get('/api/stocks?start_date=2025-02-30').status_code == 400
    assert client.get('/api/stocks?start_date=2025-02-01&end_date=2025-01-01').status_code == 400
    assert client.post('/api/documents/upload', data={'stock_code': '000001', 'file': (io.BytesIO(b'not PDF'), 'test.pdf', 'application/pdf')}).status_code == 400


def test_news_mock():
    """使用模拟 HTTP 数据验证新闻网页解析及去重，绝不作为真实采集结果。"""
    from data_service.news_crawler import crawl_news
    class Response:
        """模拟 HTTP 响应，内容全部为测试文本。"""
        def __init__(self, content):
            """保存模拟响应字节。"""
            self.content = content.encode()
            self.text = content
    class Client:
        """模拟 RSS 和网页响应。"""
        def get(self, url):
            """返回相应模拟内容。"""
            if 'roll.xml' in url:
                return Response('<rss><item><title>电池测试新闻</title><link>https://finance.sina.com.cn/test</link><pubDate>Tue, 01 Apr 2025 08:00:00 +0800</pubDate></item></rss>')
            return Response('<article>测试正文<script>广告</script></article>')
    raw, rows, errors = crawl_news('电池', client=Client())
    assert len(raw) == len(rows) == 1 and not errors
    assert rows[0]['content'] == '测试正文'


def test_database_rollback():
    """使用模拟连接验证批量写入失败时回滚；不代表真实 MySQL 测试。"""
    from data_service.database import batch_upsert
    class Cursor:
        """模拟抛出错误的数据库游标。"""
        def __enter__(self):
            """返回游标。"""
            return self
        def __exit__(self, *args):
            """退出游标上下文。"""
            return False
        def executemany(self, sql, values):
            """模拟写入失败。"""
            raise RuntimeError('模拟数据库故障')
    class Connection:
        """记录是否执行回滚。"""
        rolled_back = False
        def cursor(self):
            """返回模拟游标。"""
            return Cursor()
        def rollback(self):
            """记录回滚。"""
            self.rolled_back = True
    conn = Connection()
    with pytest.raises(RuntimeError):
        batch_upsert(conn, 'companies', [{'stock_code': '000001.SZ'}])
    assert conn.rolled_back


def test_financial_fetch_mock(monkeypatch):
    """用模拟响应验证财报披露日及缺失字段，不代表真实来源成功。"""
    from data_service.financial_fetcher import fetch_financials
    class Response:
        """模拟财报服务响应。"""
        def raise_for_status(self):
            """模拟成功状态。"""
            return None
        def json(self):
            """返回纯测试财报。"""
            return {'success': True, 'result': {'data': [{'SECURITY_CODE': '300750', 'NOTICE_DATE': '2025-04-01 00:00:00', 'TOTAL_OPERATE_INCOME': 10, 'PARENT_NETPROFIT': 2}]}}
    monkeypatch.setattr('data_service.financial_fetcher.requests.get', lambda *args, **kwargs: Response())
    rows, raw = fetch_financials('300750', '2024-12-31')
    assert rows[0]['disclosure_date'] == '2025-04-01' and rows[0]['assets'] is None


def test_incremental_coverage():
    """验证部分已采区间只请求未覆盖日期。"""
    from scripts.collect_data import missing_ranges
    assert missing_ranges('2025-01-01', '2025-01-10', [['2025-01-03', '2025-01-06']]) == [('2025-01-01', '2025-01-02'), ('2025-01-07', '2025-01-10')]
    assert missing_ranges('2025-01-01', '2025-01-10', [['2025-01-01', '2025-01-10']]) == []


def test_financial_revisions_not_backfilled(tmp_path):
    """报告已披露但数值后来更新时，历史查询不能使用修订后的记录。"""
    with (tmp_path / 'financials.csv').open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['stock_code', 'period_end', 'disclosure_date', 'available_from'])
        writer.writeheader()
        writer.writerow({'stock_code': '300750.SZ', 'period_end': '2024-12-31', 'disclosure_date': '2025-03-15', 'available_from': '2026-03-10'})
    repo = FileRepository(tmp_path)
    assert repo.get_financials(['300750.SZ'], '2025-12-31') == []
    assert len(repo.get_financials(['300750.SZ'], '2026-03-10')) == 1


def test_real_snapshot_endpoints():
    """使用真实快照验证企业、行情、财务及文献接口；缺少样本时跳过。"""
    from pathlib import Path
    root = Path('data/sample')
    if not (root / 'stock_prices.csv').exists():
        pytest.skip('真实快照尚未采集')
    app = Flask(__name__)
    app.config['DATA_DIR'] = str(root)
    app.register_blueprint(bp)
    client = app.test_client()
    assert client.get('/api/companies').json['data']['total'] >= 10
    assert client.get('/api/stocks?stock_code=300750&start_date=2025-01-02&end_date=2025-01-10').json['data']['total'] == 7
    assert client.get('/api/data/query?dataset=news&keyword=汽车').status_code == 200
    assert client.get('/api/documents?stock_code=300750').json['data']['total'] >= 1


def test_real_pdf_upload_idempotent(tmp_path):
    """上传真实年报 PDF 两次，检查页数、文本及本地文献去重。"""
    from pathlib import Path
    pdfs = [p for p in Path('data/sample/pdf').glob('*.pdf') if p.stat().st_size < 1000000]
    if not pdfs:
        pytest.skip('真实 PDF 尚未采集')
    app = Flask(__name__)
    app.config['DATA_DIR'] = str(tmp_path)
    app.register_blueprint(bp)
    client = app.test_client()
    payload = pdfs[0].read_bytes()
    for _ in range(2):
        result = client.post('/api/documents/upload', data={'stock_code': '002594', 'file': (io.BytesIO(payload), 'report.pdf', 'application/pdf')})
        assert result.status_code == 200
        assert result.json['data']['page_count'] > 0
        assert result.json['data']['text']
    assert len(FileRepository(tmp_path).get_documents()) == 1

def test_missing_day_requires_same_stock_evidence():
    """覆盖区间内只补采曾观测到成交的缺失日，不自行补造休市或停牌记录。"""
    from scripts.collect_data import repair_ranges
    assert repair_ranges('2025-01-01', '2025-01-07', [('2025-01-01', '2025-01-06')],
                         {'2025-01-02'}, {'2025-01-02', '2025-01-03'}) == [
                             ('2025-01-03', '2025-01-03'), ('2025-01-07', '2025-01-07')]


def test_interrupted_collection_resumes_without_redownloading(tmp_path, monkeypatch):
    """模拟第二家公司断网，恢复时只请求失败公司且保留第一家公司。"""
    import sys
    from scripts import collect_data
    calls = []

    def fetch(code, start, end):
        """首次第二家公司失败，其余返回明确的测试用记录。"""
        calls.append(code)
        if code == '300750.SZ' and calls.count(code) == 1:
            raise OSError('模拟断网')
        return [{'stock_code': code, 'trade_date': start, 'adjust_type': 'none',
                 'open': 1, 'close': 1, 'low': 1, 'high': 1, 'volume': 10}], {}

    monkeypatch.setattr(collect_data, 'fetch_prices', fetch)
    monkeypatch.setattr(sys, 'argv', ['collect_data', '--codes', '002460,300750',
                                    '--start', '2025-01-02', '--end', '2025-01-02',
                                    '--output', str(tmp_path)])
    with pytest.raises(SystemExit):
        collect_data.main()
    assert len(FileRepository(tmp_path).get_stock_prices()) == 1
    collect_data.main()
    assert calls == ['002460.SZ', '300750.SZ', '300750.SZ']
    assert len(FileRepository(tmp_path).get_stock_prices()) == 2

def test_research_news_snapshot_evidence_and_uniqueness():
    """核对真实历史新闻的来源、时间、内容唯一性及公司关联证据。"""
    repo = FileRepository('data/sample')
    rows = repo.get_news(start_date='2023-01-01', end_date='2025-12-31')
    if not rows:
        pytest.skip('历史新闻快照未分发')
    assert len({r['source_url'] for r in rows}) == len(rows)
    assert len({r['content_hash'] for r in rows}) == len(rows)
    companies = {r['stock_code']: r['company_name'] for r in repo.get_companies()}
    news = {r['news_id']: r for r in rows}
    for link in repo._load('news_companies'):
        row = news.get(link['news_id'])
        if row:
            assert companies[link['stock_code']] in row['association_evidence']
            assert companies[link['stock_code']] in row['title'] + row['content']
