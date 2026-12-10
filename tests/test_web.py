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
        return [{'stock_code': '000001.SZ', 'company_name': '测试公司', 'stage_id': 'test'}]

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
        """返回空财务测试记录。"""
        return []

    def get_news(self, stock_codes=None, start_date=None, end_date=None):
        """返回空新闻测试记录。"""
        return []

    def get_documents(self, stock_codes=None):
        """返回空文献测试记录。"""
        return []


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
