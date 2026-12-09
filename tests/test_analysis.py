"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：指标分析模块测试
负责人：TODO（成员C姓名）
学号：TODO（成员C学号）
模块功能：使用明确的虚构夹具验证指标计算、复权口径选择和接口参数校验。
对应实验：实验一
"""
import math

import pytest
from flask import Flask

from analysis.features import financial_profiles, load_prices
from analysis.indicators import compute_indicators, correlation_matrix
from analysis.routes import bp
from data_service.repository import FileRepository


def _rows(closes, volumes=None, code='000001.SZ'):
    """构造测试用行情记录，字段与公共契约一致，数值均为虚构。"""
    return [{
        'stock_code': code,
        'trade_date': f'2025-01-{index + 1:02d}',
        'close': close,
        'volume': volumes[index] if volumes else 100 + index,
    } for index, close in enumerate(closes)]


def _client(tmp_path):
    """构造只注册分析蓝图的最小 Flask 应用，使用独立临时目录。"""
    app = Flask(__name__)
    app.config['DATA_DIR'] = str(tmp_path)
    app.register_blueprint(bp)
    return app.test_client()


def _write_prices(path, rows):
    """把行情记录写成 CSV，表头固定为公共契约字段。"""
    lines = ['stock_code,trade_date,close,volume']
    lines += [f"{row['stock_code']},{row['trade_date']},{row['close']},{row['volume']}"
              for row in rows]
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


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


def test_qfq_file_preferred_over_unadjusted(tmp_path):
    """收益类计算必须读前复权文件：不复权持平、前复权上涨时，接口应返回上涨的收益率。"""
    unadjusted = _rows([10, 10, 10])
    adjusted = _rows([10, 11, 12.1])
    _write_prices(tmp_path / 'stock_prices.csv', unadjusted)
    _write_prices(tmp_path / 'stock_prices_qfq.csv', adjusted)

    body = _client(tmp_path).get('/api/indicators?stock_code=000001').json
    assert body['code'] == 200
    assert body['data']['total'] == 3
    assert body['data']['adjust_type'] == 'qfq'
    assert math.isclose(body['data']['items'][1]['daily_return'], 0.1)

    repository = FileRepository(tmp_path)
    assert load_prices(repository, 'none')[1]['close'] == 10
    assert load_prices(repository, 'qfq')[1]['close'] == 11


def test_indicators_api_validation(tmp_path):
    """缺少代码、非法日期、起止颠倒、非法代码均返回 400。"""
    _write_prices(tmp_path / 'stock_prices_qfq.csv', _rows([10, 11]))
    client = _client(tmp_path)
    assert client.get('/api/indicators').status_code == 400
    assert client.get('/api/indicators?stock_code=abc').status_code == 400
    assert client.get('/api/indicators?stock_code=000001&start_date=2025-02-30').status_code == 400
    assert client.get('/api/indicators?stock_code=000001'
                      '&start_date=2025-01-05&end_date=2025-01-01').status_code == 400


def test_statistics_api(tmp_path):
    """统计接口应返回相关系数矩阵、分布、散点与标准化财务画像。"""
    _write_prices(tmp_path / 'stock_prices_qfq.csv',
                  _rows([10, 11, 12, 11.5, 12.5]) + _rows([20, 21, 20.5, 21.5, 22], code='300750.SZ'))
    _write_prices(tmp_path / 'stock_prices.csv',
                  _rows([10, 11, 12, 11.5, 12.5]) + _rows([20, 21, 20.5, 21.5, 22], code='300750.SZ'))
    (tmp_path / 'financials.csv').write_text(
        'stock_code,period_end,disclosure_date,debt_ratio,gross_margin,net_profit_growth\n'
        '000001.SZ,2023-12-31,2024-04-01,0.5,0.2,0.1\n'
        '000001.SZ,2024-12-31,2025-04-01,0.55,0.18,0.05\n'
        '300750.SZ,2024-12-31,2025-04-01,0.65,0.25,0.3\n',
        encoding='utf-8')

    body = _client(tmp_path).get('/api/statistics').json
    data = body['data']
    assert data['correlation']['labels'] == ['000001.SZ', '300750.SZ']
    assert len(data['correlation']['matrix']) == 2
    assert len(data['distributions']) == 2
    assert len(data['scatter']) == 2
    assert len(data['profiles']) == 2
    # 画像取每家公司最新一期，且经过标准化，指标应在合理范围内。
    profiles = {item['stock_code']: item for item in data['profiles']}
    assert profiles['000001.SZ']['period_end'] == '2024-12-31'
    assert profiles['300750.SZ']['metrics']['debt_ratio'] == pytest.approx(1.0, abs=1e-6)


def test_warmup_window_keeps_indicators(tmp_path):
    """请求区间之前应自动预热，否则区间首日的均线与波动率会全部为 None。"""
    rows = _rows([10 + index * 0.1 for index in range(30)])
    _write_prices(tmp_path / 'stock_prices_qfq.csv', rows)

    body = _client(tmp_path).get('/api/indicators?stock_code=000001'
                                 '&start_date=2025-01-20').json
    items = body['data']['items']
    assert items[0]['trade_date'] == '2025-01-20'
    assert items[0]['daily_return'] is not None
    assert items[0]['ma5'] is not None
    assert items[0]['ma20'] is not None


def test_correlation_insufficient_samples(tmp_path):
    """只有一天数据时无法计算相关系数，应返回空结构而不是编造数值。"""
    repository = FileRepository(tmp_path)
    assert correlation_matrix([]) == {'labels': [], 'matrix': []}
    assert financial_profiles(repository) == []
