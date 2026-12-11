"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：成员 D 页面与导出接口测试
负责人：TODO（成员D姓名）
学号：TODO（成员D学号）
模块功能：使用明确标注的虚构夹具验证页面路由、数据导出、格式及参数异常。
对应实验：实验一、实验二

说明：本文件中的企业、行情、新闻均为虚构测试夹具，不代表真实金融记录。
"""
import json
import re
import shutil
import subprocess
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


def test_export_empty_result_keeps_csv_header(client):
    """确认合法空结果不再只下载 3 字节 BOM，而是带同数据集字段表头的 CSV。"""
    response = client.get('/api/export?dataset=stocks&format=csv&stock_code=999999.SZ')
    assert response.status_code == 200
    assert response.headers['X-Result-Count'] == '0'
    text = response.data.decode('utf-8-sig')
    header, *rows = text.splitlines()
    assert not rows
    assert header.split(',')[0] == 'stock_code'
    assert 'trade_date' in header.split(',')


def test_export_empty_result_keeps_xlsx_header(client):
    """确认空结果 Excel 也有表头行，而不是一张完全空白的表。"""
    response = client.get('/api/export?dataset=stocks&format=xlsx&stock_code=999999.SZ')
    assert response.status_code == 200
    sheet = load_workbook(BytesIO(response.data)).active
    assert sheet.max_row == 1
    assert sheet.cell(row=1, column=1).value == 'stock_code'


def test_export_empty_source_uses_dataset_column_contract():
    """确认数据源本身为空时仍按数据集字段契约输出 CSV 表头（不伪造记录）。"""

    class _EmptyRepository(_TestRepository):
        def get_stock_prices(self, stock_codes=None, start_date=None, end_date=None):
            return []

    app = create_app({'TESTING': True, 'DATA_REPOSITORY': _EmptyRepository()})
    response = app.test_client().get('/api/export?dataset=stocks&format=csv')
    assert response.status_code == 200
    assert response.headers['X-Result-Count'] == '0'
    text = response.data.decode('utf-8-sig')
    header = text.splitlines()[0].split(',')
    assert header[0] == 'stock_code'
    assert len(header) == 13
    assert 'adjust_type' in header and 'outstanding_share' in header


def test_page_pagination_advances_by_page_size_and_disables_edges(client):
    """确认 D08 分页按页大小推进、越界收敛到末页，并在首/末页禁用按钮。"""
    page = client.get('/').get_data(as_text=True)
    assert 'function pageOffsetFor(step,offset,total,pageSize=PAGE_SIZE)' in page
    assert 'Math.ceil(total/pageSize)-1' in page
    assert 'Math.floor(offset/pageSize)' in page
    assert 'id="queryPrev"' in page and 'id="queryNext"' in page
    assert 'prev.disabled=current<=0' in page
    assert 'next.disabled=current>=maxPage' in page
    # 旧实现把 offset 截到 total-1，会在末页重复最后一条记录；此处回归守卫。
    assert 'Math.min(Math.max(0,queryTotal-1),queryOffset+100)' not in page


def test_page_crawl_page_limit_matches_backend(client):
    """静态守卫：新闻页数控件 max=1、公告 1–5，且页面不含静默截断实现。"""
    page = client.get('/').get_data(as_text=True)
    assert 'function crawlPageLimit(type=crawlType.value){return type===\'news\'?1:5}' in page
    assert 'function validateCrawlPages(' in page
    assert 'pages.max=String(limit)' in page
    assert 'id="pages" type="number" min="1" max="1"' in page
    assert 'oninput="crawlPagesFeedback()"' in page
    assert 'role="alert"' in page
    # 旧实现会静默把 3–5 页改成 1 页，导致控件无效且无提示；此处回归守卫。
    assert 'Math.min(Number(pages.value),type===\'news\'?1:5)' not in page
    assert 'pages.value=String(limit)' not in page


def test_page_renders_cluster_centers_table(client):
    """确认 D10 聚类不仅画簇规模柱状图，还把 metrics.centers 渲染为可读表格。"""
    page = client.get('/').get_data(as_text=True)
    assert 'id="clusterCenters"' in page
    assert 'function renderClusterCenters(result)' in page
    assert 'metrics.centers' in page
    assert 'renderClusterCenters(result)' in page
    assert 'clusterFeatureLabels' in page
    assert '聚类中心（标准化特征空间）' in page


def test_page_overview_uses_allsettled_for_partial_render(client):
    """确认总览三接口用 allSettled 局部渲染，单个接口失败不再清空全部真实图表。"""
    page = client.get('/').get_data(as_text=True)
    assert 'Promise.allSettled' in page
    assert '部分接口失败' in page
    assert 'statsEmpty' in page
    assert "await Promise.all([api('/api/stocks?" not in page
    assert "catch(error){clearOverviewCharts();show('overviewMsg'" not in page


def test_page_export_scope_copy_matches_selected_companies(client):
    """确认导出范围文案与实现一致：按已选企业导出，行业筛选项不参与导出。"""
    page = client.get('/').get_data(as_text=True)
    assert '按已选企业导出数据集' in page
    assert '按当前筛选范围下载数据' not in page
    assert "if(chosen.length)params.set('stock_codes',chosen.join(','))" in page



# ---------------------------------------------------------------------------
# 行为测试：直接执行页面中的纯函数（Node），不是对源码做字符串断言。
# ---------------------------------------------------------------------------
NODE = shutil.which('node')


def _page_functions(client, *names):
    """从页面内联脚本中取出指定函数源码，供 Node 载入执行。"""
    page = client.get('/').get_data(as_text=True)
    chunks = []
    for name in names:
        match = re.search(r'^function ' + re.escape(name) + r'\(.*$', page, re.MULTILINE)
        assert match, f'页面缺少函数 {name}'
        chunks.append(match.group(0))
    return '\n'.join(chunks)


def _run_node(source, script):
    """在 Node 中执行页面函数源码并返回 JSON 结果。"""
    completed = subprocess.run([NODE, '-e', source + '\n' + script],
                               capture_output=True, text=True, encoding='utf-8',
                               errors='replace', timeout=30)
    assert completed.returncode == 0, completed.stderr
    return json.loads(completed.stdout.strip().splitlines()[-1])


@pytest.mark.skipif(NODE is None, reason='需要 node 执行页面纯函数行为测试')
def test_page_pagination_behavior_executes_page_function(client):
    """执行 pageOffsetFor：按页大小推进、越界收敛到末页，不能重复最后一条记录。"""
    source = _page_functions(client, 'pageOffsetFor')
    cases = [[1, 0, 62], [1, 0, 7270], [-1, 7200, 7270], [1, 7200, 7270],
             [1, 50, 0], [1, 99999, 7270], [0, 7170, 7270], [1, 0, 120, 50]]
    script = f'const cases={json.dumps(cases)}; console.log(JSON.stringify(cases.map(([s,o,t,p])=>pageOffsetFor(s,o,t,p||100))));'
    result = _run_node(source, script)
    assert result == [0, 100, 7100, 7200, 0, 7200, 7100, 50]


@pytest.mark.skipif(NODE is None, reason='需要 node 执行页面纯函数行为测试')
def test_page_crawl_pages_behavior_rejects_without_silent_clamp(client):
    """执行页数校验函数：新闻输入 3 必须保留 3 并给出可见错误，公告 1–5 正常。"""
    source = _page_functions(client, 'crawlPageLimit', 'crawlPagesError',
                             'defaultCrawlPagesHint', 'crawlPagesFeedback',
                             'syncCrawlPageLimit', 'validateCrawlPages')
    stub = """
const hint={textContent:'',className:'hint',classList:{_s:new Set(['hint']),add(c){this._s.add(c)},remove(c){this._s.delete(c)},contains(c){return this._s.has(c)}}};
const pages={value:'3',min:'1',max:'1'};
const crawlType={value:'news'};
const document={getElementById:id=>id==='crawlPagesHint'?hint:null};
"""
    script = """
const out={};
syncCrawlPageLimit();
out.newsMax=pages.max; out.newsValue=pages.value;
out.newsMessage=crawlPagesFeedback();
out.newsValueAfter=pages.value;
out.newsHint=hint.textContent; out.newsError=hint.classList.contains('error');
let thrown=''; try{validateCrawlPages()}catch(e){thrown=e.message}
out.newsThrown=thrown;
crawlType.value='document'; pages.value='3'; syncCrawlPageLimit();
out.docMax=pages.max; out.docMessage=crawlPagesFeedback(); out.docError=hint.classList.contains('error');
pages.value='6'; out.docOver=crawlPagesFeedback();
pages.value='1'; out.docOk=crawlPagesFeedback();
crawlType.value='news'; pages.value='1'; syncCrawlPageLimit();
out.newsOk=crawlPagesFeedback();
console.log(JSON.stringify(out));
"""
    result = _run_node(source + stub, script)
    assert result['newsMax'] == '1'
    assert result['newsValue'] == '3' and result['newsValueAfter'] == '3'  # 不再静默改成 1
    assert '新闻来源仅支持 1 页' in result['newsMessage'] == result['newsHint'] == result['newsThrown']
    assert result['newsError'] is True
    assert result['docMax'] == '5' and result['docMessage'] is None and result['docError'] is False
    assert result['docOver'] and result['docOk'] is None and result['newsOk'] is None


def test_export_empty_csv_behavior_bytes_and_header(client):
    """行为测试：空结果 CSV 返回 200/BOM/13 列表头，字节数包含 BOM（非仅 3 字节）。"""
    response = client.get('/api/export?dataset=stocks&format=csv&stock_code=999999.SZ')
    assert response.status_code == 200
    assert response.headers['X-Result-Count'] == '0'
    assert response.data.startswith(b'\xef\xbb\xbf')
    text = response.data.decode('utf-8-sig')
    # 字节数 = BOM(3) + UTF-8 表头；不再只有 3 字节 BOM。
    assert len(response.data) == len(text.encode('utf-8')) + 3
    assert len(response.data) > 3
    header = text.splitlines()[0].split(',')
    assert header[0] == 'stock_code' and 'trade_date' in header
    body = text.splitlines()[1:]
    assert body == []  # 只有表头，不伪造记录


def test_data_query_pagination_offsets_are_contiguous(client):
    """行为测试：查询接口按 offset 分页，末页之后 offset 返回空页且总数不变。"""
    first = client.get('/api/data/query?dataset=stocks&limit=100&offset=0').get_json()['data']
    assert first['total'] == 1 and len(first['items']) == 1
    beyond = client.get('/api/data/query?dataset=stocks&limit=100&offset=100').get_json()['data']
    assert beyond['total'] == 1 and beyond['items'] == []


def test_frontend_js_functions_have_chinese_documentation(client):
    """注释规范：模板内每个顶层 JS 函数都有中文功能/参数说明，并保留关键逻辑行注释。"""
    page = client.get('/').get_data(as_text=True)
    lines = page.splitlines()
    missing = []
    for index, line in enumerate(lines):
        match = re.match(r'^(?:async\s+)?function\s+([A-Za-z_$][\w$]*)', line)
        if not match:
            continue
        context = '\n'.join(lines[max(0, index - 4):index])
        if '// 功能：' not in context:
            missing.append(match.group(1))
    assert not missing, f'缺少中文函数说明：{missing}'
    # 模块注释和关键逻辑行注释是 AGENT.md 的硬性要求，不能只靠函数名自解释。
    assert '项目名称：FinRipple' in page
    assert '负责人：TODO（姓名/学号）' in page
    assert '/* 关键逻辑：' in page
