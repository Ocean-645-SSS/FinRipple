"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：指标分析模块测试
负责人：TODO（成员C姓名）
学号：TODO（成员C学号）
模块功能：使用明确标注的虚构夹具验证指标计算、复权口径、数据源异常、时点画像与接口契约。
对应实验：实验一

说明：本文件所有行情与财务记录均为虚构测试夹具，不代表任何真实企业数据。
"""
import math

import pytest
from flask import Flask

from analysis.features import (financial_indicators, financial_profiles,
                               load_prices)
from analysis.indicators import compute_indicators, correlation_matrix
from analysis.routes import bp
from data_service.repository import FileRepository

FINANCIAL_HEADER = ('stock_code,period_end,disclosure_date,available_from,'
                    'debt_ratio,gross_margin,net_profit_growth')


class _MySQLStub:
    """模拟 MySQLRepository：没有 root 属性，也没有前复权数据源。"""

    def get_stock_prices(self, stock_codes=None, start_date=None, end_date=None):
        """模拟 MySQL 行情查询。"""
        return []

    def get_financials(self, stock_codes=None, as_of_date=None):
        """模拟 MySQL 财务查询。"""
        return []


def _rows(closes, volumes=None, code='000001.SZ', start_day=1):
    """构造虚构行情记录，日期从 start_day 起逐日递增。"""
    return [{
        'stock_code': code,
        'trade_date': f'2025-01-{start_day + index:02d}',
        'close': close,
        'volume': volumes[index] if volumes else 100 + index,
    } for index, close in enumerate(closes)]


def _write_prices(path, rows, header='stock_code,trade_date,close,volume'):
    """把行情记录写成 CSV，表头固定为公共契约字段。"""
    lines = [header]
    lines += [f"{row['stock_code']},{row['trade_date']},{row['close']},{row['volume']}"
              for row in rows]
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def _write_financials(path, rows):
    """写虚构财务记录，字段与公共契约一致。"""
    lines = [FINANCIAL_HEADER]
    lines += [','.join(str(item) for item in row) for row in rows]
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def _client(tmp_path, repository=None):
    """构造只注册分析蓝图的最小 Flask 应用，使用独立临时目录。"""
    app = Flask(__name__)
    app.config['DATA_DIR'] = str(tmp_path)
    if repository is not None:
        app.config['DATA_REPOSITORY'] = repository
    app.register_blueprint(bp)
    return app.test_client()


def test_daily_return():
    """日收益率应为 close[t]/close[t-1]-1，首日无前一日收盘价为 None。"""
    result = compute_indicators(_rows([10, 11, 12.1]))
    assert result[0]['daily_return'] is None
    assert math.isclose(result[1]['daily_return'], 0.1)
    assert math.isclose(result[2]['daily_return'], 0.1)


def test_window_not_enough():
    """样本不足时均线与波动率必须为 None，不能用前值填充或填零。"""
    result = compute_indicators(_rows([10] * 5))
    assert result[-1]['ma20'] is None
    assert result[-1]['volatility_20d'] is None
    assert result[-1]['ma5'] is not None


def test_zero_close():
    """前一日收盘价为 0 时返回 None，不得抛异常或产生 inf。"""
    result = compute_indicators(_rows([0, 10]))
    assert result[1]['daily_return'] is None
    assert result[1]['volume_change'] is not None


def test_empty_and_nan_are_none():
    """空输入返回空列表；字符串价格按缺失处理而不是报错。"""
    assert compute_indicators([]) == []
    result = compute_indicators([{'stock_code': '000001.SZ', 'trade_date': '2025-01-02',
                                  'close': '', 'volume': '100'}])
    assert result[0]['daily_return'] is None


def test_missing_close_column():
    """行情缺少 close 列时返回全 None 指标，不抛异常。"""
    result = compute_indicators([{'stock_code': '000001.SZ', 'trade_date': '2025-01-02',
                                  'volume': 100}])
    assert result[0]['daily_return'] is None
    assert result[0]['ma5'] is None


def test_multi_stock_ordering():
    """多股票输入应按代码、日期升序输出，不因传入顺序而改变。"""
    rows = (_rows([10, 11], code='300750.SZ') + _rows([20, 21], code='000001.SZ'))
    result = compute_indicators(rows)
    assert [item['stock_code'] for item in result] == ['000001.SZ', '000001.SZ',
                                                       '300750.SZ', '300750.SZ']


def test_qfq_file_preferred_over_unadjusted(tmp_path):
    """收益类计算必须读前复权文件：不复权持平、前复权上涨时应返回上涨的收益率。"""
    _write_prices(tmp_path / 'stock_prices.csv', _rows([10, 10, 10]))
    _write_prices(tmp_path / 'stock_prices_qfq.csv', _rows([10, 11, 12.1]))

    body = _client(tmp_path).get('/api/indicators?stock_code=000001').json
    assert body['code'] == 200
    assert body['data']['total'] == 3
    assert body['data']['adjust_type'] == 'qfq'
    assert math.isclose(body['data']['items'][1]['daily_return'], 0.1)

    repository = FileRepository(tmp_path)
    assert load_prices(repository, 'none')[1]['close'] == 10
    assert load_prices(repository, 'qfq')[1]['close'] == 11


def test_missing_qfq_file_returns_502(tmp_path):
    """只有不复权文件时接口返回 502 并说明补救办法，不返回 200 空数组。"""
    _write_prices(tmp_path / 'stock_prices.csv', _rows([10, 11]))
    response = _client(tmp_path).get('/api/indicators?stock_code=000001')
    assert response.status_code == 502
    assert '前复权' in response.json['message']


def test_mysql_mode_returns_502(tmp_path):
    """MySQL 模式没有前复权数据源时必须显式失败，而不是静默返回空数据。"""
    # 传入 repository 后 DATA_DIR 不会被使用，但仍给一个真实临时目录避免歧义。
    client = _client(tmp_path, repository=_MySQLStub())
    for url in ('/api/indicators?stock_code=300750', '/api/statistics'):
        response = client.get(url)
        assert response.status_code == 502
        assert 'MySQL' in response.json['message']


def test_indicators_api_validation(tmp_path):
    """缺少代码、非法日期、起止颠倒、非法代码均返回 400。"""
    _write_prices(tmp_path / 'stock_prices_qfq.csv', _rows([10, 11]))
    client = _client(tmp_path)
    assert client.get('/api/indicators').status_code == 400
    assert client.get('/api/indicators?stock_code=abc').status_code == 400
    assert client.get('/api/indicators?stock_code=000001&start_date=2025-02-30').status_code == 400
    assert client.get('/api/indicators?stock_code=000001'
                      '&start_date=2025-01-05&end_date=2025-01-01').status_code == 400


def test_warmup_window_keeps_indicators(tmp_path):
    """请求区间之前应自动预热，否则区间首日的均线与波动率会全部为 None。"""
    _write_prices(tmp_path / 'stock_prices_qfq.csv',
                  _rows([10 + index * 0.1 for index in range(30)]))

    body = _client(tmp_path).get('/api/indicators?stock_code=000001'
                                 '&start_date=2025-01-20').json
    items = body['data']['items']
    assert items[0]['trade_date'] == '2025-01-20'
    assert items[0]['daily_return'] is not None
    assert items[0]['ma5'] is not None
    assert items[0]['ma20'] is not None


def test_statistics_window_clipping(tmp_path):
    """统计结果必须只覆盖请求区间，不含预热期数据。"""
    _write_prices(tmp_path / 'stock_prices_qfq.csv',
                  _rows([10 + index * 0.1 for index in range(30)]))

    data = _client(tmp_path).get('/api/statistics?stock_codes=000001'
                                 '&start_date=2025-01-20&end_date=2025-01-30').json['data']
    # 区间 2025-01-20～2025-01-30 共 11 个交易日，收益率应恰好 11 个。
    assert len(data['distributions'][0]['values']) == 11
    assert data['window'] == {'start': '2025-01-20', 'end': '2025-01-30'}


def test_statistics_api(tmp_path):
    """统计接口应返回相关系数、分布、散点与带原始值的财务画像。"""
    prices = (_rows([10, 11, 12, 11.5, 12.5]) + _rows([20, 21, 20.5, 21.5, 22], code='300750.SZ'))
    _write_prices(tmp_path / 'stock_prices_qfq.csv', prices)
    _write_financials(tmp_path / 'financials.csv', [
        ('000001.SZ', '2024-12-31', '2025-04-01', '2025-04-01', 0.55, 0.18, 0.05),
        ('300750.SZ', '2024-12-31', '2025-04-01', '2025-04-01', 0.65, 0.25, 0.30),
    ])

    data = _client(tmp_path).get('/api/statistics').json['data']
    assert data['correlation']['labels'] == ['000001.SZ', '300750.SZ']
    assert len(data['correlation']['matrix']) == 2
    assert len(data['distributions']) == 2
    assert len(data['scatter']) == 2
    profiles = {item['stock_code']: item for item in data['profiles']}
    assert profiles['000001.SZ']['values']['debt_ratio'] == pytest.approx(0.55)
    assert profiles['300750.SZ']['metrics']['debt_ratio'] == pytest.approx(1.0, abs=1e-6)


def test_profile_uses_full_universe(tmp_path):
    """画像基准固定为全量企业：子集请求的 z 值必须与全量一致，单公司横截面退化为 None。"""
    prices = (_rows([10, 11, 12]) + _rows([20, 21, 22], code='300750.SZ')
              + _rows([30, 31, 32], code='002594.SZ'))
    _write_prices(tmp_path / 'stock_prices_qfq.csv', prices)
    _write_financials(tmp_path / 'financials.csv', [
        ('000001.SZ', '2024-12-31', '2025-04-01', '2025-04-01', 0.55, 0.18, 0.05),
        ('002594.SZ', '2024-12-31', '2025-04-01', '2025-04-01', 0.70, 0.20, 0.81),
        ('300750.SZ', '2024-12-31', '2025-04-01', '2025-04-01', 0.65, 0.25, 0.30),
    ])
    client = _client(tmp_path)

    full = {item['stock_code']: item for item in client.get('/api/statistics').json['data']['profiles']}
    subset = client.get('/api/statistics?stock_codes=300750').json['data']
    assert subset['profiles'][0]['metrics']['debt_ratio'] == pytest.approx(
        full['300750.SZ']['metrics']['debt_ratio'])
    assert subset['profile_warning'] is None

    # 只有一家公司时横截面样本不足，必须返回 None 而不是 0.0。
    single = tmp_path / 'single'
    single.mkdir()
    _write_prices(single / 'stock_prices_qfq.csv', _rows([10, 11, 12]))
    _write_financials(single / 'financials.csv', [
        ('000001.SZ', '2024-12-31', '2025-04-01', '2025-04-01', 0.55, 0.18, 0.05),
    ])
    degraded = _client(single).get('/api/statistics').json['data']
    assert degraded['profiles'][0]['metrics']['debt_ratio'] is None
    assert degraded['profile_warning'] == 'insufficient_cross_section'


def test_profile_respects_as_of_date(tmp_path):
    """请求 end_date 时，画像不得使用该日之后才披露的财报。"""
    _write_prices(tmp_path / 'stock_prices_qfq.csv',
                  _rows([10, 11, 12]) + _rows([20, 21, 22], code='300750.SZ'))
    _write_financials(tmp_path / 'financials.csv', [
        ('000001.SZ', '2023-12-31', '2024-04-01', '2024-04-01', 0.45, 0.20, 0.10),
        ('000001.SZ', '2024-12-31', '2025-04-01', '2025-04-01', 0.55, 0.18, 0.05),
        ('300750.SZ', '2023-12-31', '2024-04-01', '2024-04-01', 0.60, 0.22, 0.40),
        ('300750.SZ', '2024-12-31', '2025-04-01', '2025-04-01', 0.65, 0.25, 0.30),
    ])

    # 时点 2025-01-03：2024 年报尚未披露（2025-04-01 才可用），只能用 2023 年报。
    data = _client(tmp_path).get('/api/statistics?end_date=2025-01-03').json['data']
    assert {item['period_end'] for item in data['profiles']} == {'2023-12-31'}

    repository = FileRepository(tmp_path)
    latest = financial_indicators(repository, ['000001.SZ'])
    assert latest[0]['period_end'] == '2024-12-31'
    assert latest[0]['values']['debt_ratio'] == pytest.approx(0.55)
    assert financial_profiles(repository, ['000001.SZ'],
                              as_of_date='2025-01-03')[0][0]['period_end'] == '2023-12-31'


def test_empty_statistics_returns_empty_arrays(tmp_path):
    """前复权文件存在但区间内无数据时，返回空数组而不是 500，且响应形状不变。"""
    _write_prices(tmp_path / 'stock_prices_qfq.csv', _rows([10, 11]))
    data = _client(tmp_path).get('/api/statistics?start_date=2024-01-01&end_date=2024-12-31').json['data']
    assert data['distributions'] == [] and data['scatter'] == []
    assert data['correlation'] == {'labels': [], 'matrix': []}
    # 空结果同样要带 window / profile_warning，否则前端取 data.window.start 会 undefined。
    assert data['window'] == {'start': '2024-01-01', 'end': '2024-12-31'}
    assert data['profile_warning'] == 'no_financials_available_at_as_of'


def test_statistics_response_shape_is_stable(tmp_path):
    """有数据与无数据两种情况下，/api/statistics 的 data 必须具有完全相同的 key 集合。"""
    _write_prices(tmp_path / 'stock_prices_qfq.csv', _rows([10, 11, 12]))
    client = _client(tmp_path)
    filled = client.get('/api/statistics').json['data']
    empty = client.get('/api/statistics?start_date=2024-01-01&end_date=2024-06-30').json['data']
    assert set(filled) == set(empty) == {'correlation', 'profiles', 'distributions',
                                         'scatter', 'adjust_type', 'window',
                                         'profile_warning', 'unit'}


def test_profile_partial_metrics_warning(tmp_path):
    """个别公司缺个别指标时报 partial_metrics，不误报为横截面不足。"""
    prices = (_rows([10, 11, 12]) + _rows([20, 21, 22], code='300750.SZ')
              + _rows([30, 31, 32], code='002594.SZ'))
    _write_prices(tmp_path / 'stock_prices_qfq.csv', prices)
    # 第三家公司的毛利率缺失，其余两家正常：属于 partial_metrics 而不是 insufficient。
    _write_financials(tmp_path / 'financials.csv', [
        ('000001.SZ', '2024-12-31', '2025-04-01', '2025-04-01', 0.55, 0.18, 0.05),
        ('002594.SZ', '2024-12-31', '2025-04-01', '2025-04-01', 0.70, 0.20, 0.81),
        ('300750.SZ', '2024-12-31', '2025-04-01', '2025-04-01', 0.65, '', 0.30),
    ])
    data = _client(tmp_path).get('/api/statistics').json['data']
    assert data['profile_warning'] == 'partial_metrics'
    profiles = {item['stock_code']: item for item in data['profiles']}
    assert profiles['300750.SZ']['metrics']['gross_margin'] is None
    assert profiles['300750.SZ']['values']['gross_margin'] is None
    assert profiles['000001.SZ']['metrics']['gross_margin'] is not None


def test_correlation_insufficient_samples(tmp_path):
    """空输入返回空结构而不是编造数值。"""
    repository = FileRepository(tmp_path)
    assert correlation_matrix([]) == {'labels': [], 'matrix': []}
    assert financial_profiles(repository) == ([], 'no_financials_available_at_as_of')
