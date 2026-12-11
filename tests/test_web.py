"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：成员 D 页面与导出接口测试
负责人：TODO（成员D姓名）
学号：TODO（成员D学号）
模块功能：使用明确标注的虚构夹具验证页面路由、数据导出、格式及参数异常。
对应实验：实验一、实验二

说明：本文件中的企业、行情、新闻均为虚构测试夹具，不代表真实金融记录。
"""
from io import BytesIO

import pytest
from openpyxl import load_workbook

from app import create_app


class _TestRepository:
    """提供只用于成员 D 测试的虚构 Repository 记录。"""

    def get_companies(self):
        """返回虚构企业测试夹具。"""
        return [
            {'stock_code': '000001.SZ', 'company_name': '测试公司', 'stage_id': 'test'},
            {'stock_code': '600000.SH', 'company_name': '测试银行', 'stage_id': 'test'},
        ]

    def get_stock_prices(self, stock_codes=None, start_date=None, end_date=None):
        """返回可按代码和闭区间筛选的虚构行情测试夹具。"""
        rows = [{'stock_code': '000001.SZ', 'trade_date': '2025-01-02',
                 'open': 10.0, 'high': 11.0, 'low': 9.0, 'close': 10.5,
                 'volume': 100, 'adjust_type': 'none'}]
        return [row for row in rows
                if (not stock_codes or row['stock_code'] in stock_codes)
                and (not start_date or row['trade_date'] >= start_date)
                and (not end_date or row['trade_date'] <= end_date)]

    def get_financials(self, stock_codes=None, as_of_date=None):
        """返回可按代码和披露日筛选的虚构财务测试记录。"""
        rows = [{'stock_code': '000001.SZ', 'period_end': '2025-03-31',
                 'disclosure_date': '2025-04-30', 'revenue': 100.0}]
        return [row for row in rows
                if (not stock_codes or row['stock_code'] in stock_codes)
                and (not as_of_date or row['disclosure_date'] <= as_of_date)]

    def get_news(self, stock_codes=None, start_date=None, end_date=None):
        """返回可按代码和日期筛选的虚构新闻测试记录。"""
        rows = [{'news_id': 'n1', 'stock_code': '000001.SZ',
                 'published_at': '2025-01-03T09:00:00+08:00', 'title': '测试新闻'}]
        return [row for row in rows
                if (not stock_codes or row['stock_code'] in stock_codes)
                and (not start_date or row['published_at'][:10] >= start_date)
                and (not end_date or row['published_at'][:10] <= end_date)]

    def get_documents(self, stock_codes=None):
        """返回可按代码筛选的虚构文献测试记录。"""
        rows = [{'doc_id': 'd1', 'stock_code': '000001.SZ',
                 'title': '测试公告', 'published_at': '2025-01-04',
                 'extracted_text': '测试正文'}]
        return [row for row in rows
                if not stock_codes or row['stock_code'] in stock_codes]


@pytest.fixture
def client():
    """创建绑定虚构 Repository 的 Flask 测试客户端。"""
    app = create_app({'TESTING': True, 'DATA_REPOSITORY': _TestRepository()})
    return app.test_client()


def test_workbench_and_local_chart_asset(client):
    """确认工作台页面和本地 ECharts 静态文件可访问。"""
    page = client.get('/')
    asset = client.get('/web-assets/vendor/echarts.min.js')
    assert page.status_code == 200
    assert b'FinRipple' in page.data
    assert asset.status_code == 200
    assert len(asset.data) > 1000


@pytest.mark.parametrize('file_format,content_type', [
    ('csv', 'text/csv'),
    ('json', 'application/json'),
    ('xlsx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
])
def test_export_supported_formats(client, file_format, content_type):
    """确认 CSV、JSON 和 Excel 导出返回附件且文件内容可解析。"""
    response = client.get(f'/api/export?dataset=stocks&format={file_format}')
    assert response.status_code == 200
    assert content_type in response.content_type
    assert 'attachment' in response.headers['Content-Disposition']
    if file_format == 'csv':
        assert '000001.SZ' in response.get_data(as_text=True)
    elif file_format == 'json':
        assert b'2025-01-02' in response.data
    else:
        workbook = load_workbook(BytesIO(response.data), read_only=True, data_only=True)
        assert workbook.active['A1'].value == 'stock_code'
        assert workbook.active['B2'].value == '2025-01-02'


@pytest.mark.parametrize('query', [
    '/api/export',
    '/api/export?dataset=unknown&format=json',
    '/api/export?dataset=stocks&format=pdf',
    '/api/export?dataset=stocks&format=csv&start_date=not-a-date',
    '/api/export?dataset=stocks&format=csv&start_date=20250101',
    '/api/export?dataset=stocks&format=csv&stock_code=badcode',
    '/api/export?dataset=stocks&format=csv&start_date=2025-02-01&end_date=2025-01-01',
])
def test_export_rejects_invalid_parameters(client, query):
    """确认缺失或非法导出参数以契约规定的 400 JSON 返回。"""
    response = client.get(query)
    assert response.status_code == 400
    body = response.get_json()
    assert body['code'] == 400
    assert body['data'] is None
    assert body['message']


def test_export_csv_headers_and_bom(client):
    """确认 CSV 只声明一次 charset，并返回记录数、文件名和 Excel 兼容 BOM。"""
    response = client.get('/api/export?dataset=stocks&format=csv')
    assert response.status_code == 200
    assert response.headers['Content-Type'] == 'text/csv; charset=utf-8'
    assert response.headers['X-Result-Count'] == '1'
    assert 'filename=finripple-stocks.csv' in response.headers['Content-Disposition']
    assert response.data.startswith(b'\xef\xbb\xbf')


def test_export_accepts_and_normalizes_six_digit_stock_code(client):
    """确认六位股票代码按 B 模块规则归一化后仍能导出。"""
    response = client.get('/api/export?dataset=stocks&format=csv&stock_code=000001')
    assert response.status_code == 200
    assert response.headers['X-Result-Count'] == '1'
    assert '000001.SZ' in response.get_data(as_text=True)


def test_export_filters_companies_and_counts_empty_result(client):
    """确认企业导出按代码过滤，且合法空结果用 200 + 计数 0 表达。"""
    filtered = client.get('/api/export?dataset=companies&format=csv&stock_code=600000.SH')
    assert filtered.status_code == 200
    assert filtered.headers['X-Result-Count'] == '1'
    text = filtered.get_data(as_text=True)
    assert '测试银行' in text
    assert '测试公司' not in text

    empty = client.get('/api/export?dataset=stocks&format=csv&stock_code=999999.SZ')
    assert empty.status_code == 200
    assert empty.headers['X-Result-Count'] == '0'


@pytest.mark.parametrize('dataset_name', [
    'companies', 'stocks', 'financials', 'news', 'documents',
])
def test_export_supports_all_datasets(client, dataset_name):
    """确认五个数据集均可导出并返回统一附件文件名。"""
    response = client.get(f'/api/export?dataset={dataset_name}&format=json')
    assert response.status_code == 200
    assert f'filename=finripple-{dataset_name}.json' in response.headers['Content-Disposition']
    assert response.headers['X-Result-Count'].isdigit()


def test_page_has_per_chart_export_controls(client):
    """确认页面为每张图提供独立 PNG 导出入口，而不是只能导出第一张图。"""
    page = client.get('/')
    assert page.status_code == 200
    assert b'exportChart' in page.data
    assert b'chart-export' in page.data


def test_page_escapes_graph_tooltip_fields(client):
    """确认图谱、桑基图和散点图 tooltip 对数据文本调用 esc() 转义。"""
    page = client.get('/').get_data(as_text=True)
    assert 'esc(item.description' in page
    assert 'esc(item.evidence_url' in page
    assert 'esc(item.data.source' in page


def test_export_filters_multiple_companies_by_stock_codes(client):
    """确认 stock_codes 逗号分隔时按多选企业过滤并返回全部匹配记录。"""
    response = client.get(
        '/api/export?dataset=companies&format=csv&stock_codes=000001.SZ,600000.SH')
    assert response.status_code == 200
    assert response.headers['X-Result-Count'] == '2'
    text = response.get_data(as_text=True)
    assert '测试公司' in text
    assert '测试银行' in text


def test_export_stock_codes_normalizes_and_deduplicates(client):
    """确认多代码支持六位简写、空项忽略与重复代码去重。"""
    response = client.get(
        '/api/export?dataset=companies&format=json&stock_codes=000001,000001.SZ,600000.SH,')
    assert response.status_code == 200
    assert response.headers['X-Result-Count'] == '2'
    rows = response.get_json()
    assert {row['stock_code'] for row in rows} == {'000001.SZ', '600000.SH'}


def test_export_combines_single_and_multiple_stock_codes(client):
    """确认 stock_code 兼容参数与 stock_codes 同时使用时按并集过滤。"""
    response = client.get(
        '/api/export?dataset=companies&format=json'
        '&stock_code=600000.SH&stock_codes=000001')
    assert response.status_code == 200
    assert response.headers['X-Result-Count'] == '2'
    rows = response.get_json()
    assert {row['stock_code'] for row in rows} == {'000001.SZ', '600000.SH'}


def test_export_rejects_invalid_multi_stock_codes(client):
    """确认多代码中任一非法代码仍返回契约 400，而不是静默忽略。"""
    response = client.get(
        '/api/export?dataset=stocks&format=csv&stock_codes=000001.SZ,badcode')
    assert response.status_code == 400
    body = response.get_json()
    assert body['code'] == 400
    assert body['data'] is None
    assert 'stock_codes' in body['message']


def test_page_multi_select_export_scope_hint(client):
    """确认导出区提示已选企业数量，并把全部选中企业以 stock_codes 传给后端。"""
    page = client.get('/').get_data(as_text=True)
    assert 'exportSelection' in page
    assert '已选 0 家' in page
    assert "params.set('stock_codes',chosen.join(','))" in page


def test_page_resizes_only_visible_charts(client):
    """确认 window resize 与页签切换共用可见性守卫，避免隐藏页图表 resize 抛空引用异常。"""
    page = client.get('/').get_data(as_text=True)
    assert 'function resizeVisibleCharts(' in page
    assert "instance.getDom().offsetParent!==null" in page
    assert "addEventListener('resize',resizeVisibleCharts)" in page
    assert 'setTimeout(resizeVisibleCharts,20)' in page


def test_page_renders_crawl_and_event_summaries(client):
    """确认 D08 采集统计块与 D09 事件/证据/核验三块及原始 JSON 折叠入口存在。"""
    page = client.get('/').get_data(as_text=True)
    assert 'renderCrawlSummary' in page
    assert 'crawlSummary' in page and 'crawlRaw' in page
    assert "['抓取 fetched',result.fetched]" in page
    assert "['入库 inserted',result.inserted]" in page
    assert 'renderEventSummary' in page
    assert 'eventSummary' in page and 'eventResult' in page
    assert '<h4>事件</h4>' in page
    assert '<h4>证据</h4>' in page
    assert '<h4>核验状态</h4>' in page
    assert page.count('<summary>原始 JSON</summary>') == 2
