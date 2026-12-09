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
from datetime import date, timedelta

import numpy as np
import pytest
from flask import Flask

from analysis import models
from analysis.features import (BASELINE_FEATURES, build_dataset,
                               financial_indicators, financial_profiles,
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


def _client(tmp_path, repository=None, **extra_config):
    """构造只注册分析蓝图的最小 Flask 应用，使用独立临时目录。"""
    app = Flask(__name__)
    app.config['DATA_DIR'] = str(tmp_path)
    if repository is not None:
        app.config['DATA_REPOSITORY'] = repository
    app.config.update(extra_config)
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


# ===== V2：特征、标签与机器学习接口 =====

TRAIN_END = '2024-05-31'
TEST_START = '2024-06-01'
TEST_END = '2024-07-18'


def _ml_rows(days=200, codes=('000001.SZ', '300750.SZ', '002594.SZ'), seed=2026):
    """构造确定性虚构行情：固定随机种子生成收益率，非任何真实数据。"""
    generator = np.random.default_rng(seed)
    start = date(2024, 1, 1)
    rows = []
    for code in codes:
        price = 100.0
        for offset in range(days):
            price *= 1 + float(generator.normal(0, 0.022))
            rows.append({'stock_code': code,
                         'trade_date': (start + timedelta(days=offset)).isoformat(),
                         'close': round(price, 4),
                         'volume': 1000 + offset})
    return rows


def _write_ml_data(tmp_path):
    """写入虚构行情，供特征与模型测试使用。"""
    _write_prices(tmp_path / 'stock_prices_qfq.csv', _ml_rows())


def _train_payload(model_type, **extra):
    """构造训练请求体。"""
    payload = {'model_type': model_type, 'train_end': TRAIN_END,
               'test_start': TEST_START, 'test_end': TEST_END}
    payload.update(extra)
    return payload


def test_build_dataset_labels_and_tail(tmp_path):
    """样本表应含基线特征、0/1 标签、非负回归目标，并剔除标签未知的尾部样本。"""
    _write_ml_data(tmp_path)
    repository = FileRepository(tmp_path)

    x, y_cls, y_reg, meta = build_dataset(repository)
    assert list(x.columns) == list(BASELINE_FEATURES)
    assert len(x) == len(y_cls) == len(y_reg) == len(meta)
    assert set(np.unique(y_cls)) <= {0, 1}
    assert (y_reg >= 0).all()

    # 每只股票最后 5 个交易日的标签未知，必须被剔除。
    last_dates = meta.groupby('stock_code')['trade_date'].max()
    assert (last_dates < '2024-07-14').all()

    # 标签自洽：用原始行情重算第一行的 5 日累计收益。
    first = meta.iloc[0]
    prices = {(row['stock_code'], str(row['trade_date'])): row['close']
              for row in load_prices(repository, 'qfq')}
    expected = prices[(first['stock_code'], first['label_end_date'])] / first['close'] - 1
    assert int(y_cls.iloc[0]) == int(expected <= -0.05)


def test_build_dataset_rejects_enhanced(tmp_path):
    """enhanced 特征未实现时必须明确拒绝，而不是悄悄退回 baseline。"""
    _write_ml_data(tmp_path)
    with pytest.raises(ValueError):
        build_dataset(FileRepository(tmp_path), feature_set='enhanced')
    with pytest.raises(ValueError):
        build_dataset(FileRepository(tmp_path), feature_set='unknown')


def test_training_split_drops_crossing_labels(tmp_path):
    """训练集不得包含标签窗口跨入测试期的样本。"""
    from analysis.pipeline import _split_masks

    _write_ml_data(tmp_path)
    meta = build_dataset(FileRepository(tmp_path))[3]
    train_mask, test_mask = _split_masks(meta, TRAIN_END, TEST_START, TEST_END)
    assert int(train_mask.sum()) > 0 and int(test_mask.sum()) > 0
    assert (meta.loc[train_mask, 'label_end_date'] <= TRAIN_END).all()
    naive = meta['trade_date'] <= TRAIN_END
    assert int(naive.sum()) > int(train_mask.sum())


def test_ml_classification_flow(tmp_path, monkeypatch):
    """分类训练、预测、评估三接口联通，并覆盖 400/404 分支。"""
    monkeypatch.setattr(models, 'MODEL_DIR', tmp_path / 'models')
    _write_ml_data(tmp_path)
    client = _client(tmp_path, RUNTIME_DIR=str(tmp_path / 'runtime'))

    response = client.post('/api/ml/train', json=_train_payload('classification'))
    assert response.status_code == 200, response.get_json()
    data = response.get_json()['data']
    assert data['run_id'].startswith('classification-')
    assert data['model_version'] == 'classification-1.0.0'
    assert data['metrics']['n_samples'] > 0
    assert len(data['metrics']['confusion_matrix']) == 2
    assert data['metrics']['baseline']['name'] == 'majority_class'
    assert data['metrics']['probability_calibrated'] is False

    prediction = client.post('/api/ml/predict', json={
        'model_type': 'classification', 'stock_code': '300750', 'as_of_date': '2024-07-10'})
    assert prediction.status_code == 200, prediction.get_json()
    result = prediction.get_json()['data']['prediction']
    assert result['label'] in (0, 1)
    assert 0.0 <= result['probability'] <= 1.0
    assert result['probability_calibrated'] is False
    # 预测结果必须落到运行时目录，而不是污染 data/sample 快照。
    assert (tmp_path / 'runtime' / 'predictions.json').exists()

    evaluation = client.get('/api/ml/evaluation?run_id=' + data['run_id'])
    assert evaluation.status_code == 200
    evaluation_data = evaluation.get_json()['data']
    assert evaluation_data['confusion_matrix'] is not None
    # 序列必须带股票代码，否则前端无法按公司筛选。
    assert len(evaluation_data['series']['stock_code']) == len(evaluation_data['series']['trade_date'])

    assert client.get('/api/ml/evaluation').status_code == 400
    assert client.get('/api/ml/evaluation?run_id=../escape').status_code == 400
    assert client.get('/api/ml/evaluation?run_id=classification-20260101000000-abcdef').status_code == 404
    assert client.post('/api/ml/train', json={'model_type': 'unknown'}).status_code == 400
    assert client.post('/api/ml/train',
                       json=_train_payload('classification', feature_set='enhanced')).status_code == 400
    assert client.post('/api/ml/predict', json={
        'model_type': 'classification', 'stock_code': '300750',
        'as_of_date': '2025-12-31'}).status_code == 400
    assert client.post('/api/ml/predict', json={
        'model_type': 'classification', 'stock_code': '300750'}).status_code == 400


def test_ml_regression_and_clustering_flow(tmp_path, monkeypatch):
    """回归与聚类同样能训练、预测，并返回各自指标。"""
    monkeypatch.setattr(models, 'MODEL_DIR', tmp_path / 'models')
    _write_ml_data(tmp_path)
    client = _client(tmp_path, RUNTIME_DIR=str(tmp_path / 'runtime'))

    regression = client.post('/api/ml/train', json=_train_payload('regression'))
    assert regression.status_code == 200, regression.get_json()
    metrics = regression.get_json()['data']['metrics']
    for key in ('mae', 'rmse', 'r2'):
        assert key in metrics
    assert metrics['baseline']['name'] == 'historical_volatility_20d'
    predicted = client.post('/api/ml/predict', json={
        'model_type': 'regression', 'stock_code': '000001', 'as_of_date': '2024-07-10'})
    assert predicted.get_json()['data']['prediction']['volatility'] >= 0

    clustering = client.post('/api/ml/train', json=_train_payload('clustering'))
    assert clustering.status_code == 200, clustering.get_json()
    cluster_metrics = clustering.get_json()['data']['metrics']
    assert cluster_metrics['k'] >= 2
    assert cluster_metrics['silhouette'] is not None
    assigned = client.post('/api/ml/predict', json={
        'model_type': 'clustering', 'stock_code': '000001', 'as_of_date': '2024-07-10'})
    assert 'cluster_id' in assigned.get_json()['data']['prediction']


def test_ml_endpoints_return_503_without_dependencies(tmp_path, monkeypatch):
    """缺少 sklearn/joblib 时三个 ML 接口返回 503，且不影响应用启动。"""
    from analysis import routes as routes_module

    monkeypatch.setattr(routes_module, '_load_ml_modules',
                        lambda: (None, None, '缺少机器学习依赖（scikit-learn / joblib）'))
    client = _client(tmp_path)

    assert client.post('/api/ml/train',
                       json={'model_type': 'classification'}).status_code == 503
    assert client.post('/api/ml/predict',
                       json={'model_type': 'classification', 'stock_code': '000001',
                             'as_of_date': '2024-07-10'}).status_code == 503
    assert client.get('/api/ml/evaluation?run_id=classification-20260101000000-abcdef'
                      ).status_code == 503
    # 依赖缺失不得影响其它接口。
    assert client.get('/api/indicators?stock_code=000001').status_code in (200, 502)


def test_predict_before_training_returns_404(tmp_path, monkeypatch):
    """没有任何训练产物时预测返回 404，而不是 500 或空结果。"""
    monkeypatch.setattr(models, 'MODEL_DIR', tmp_path / 'empty-models')
    _write_ml_data(tmp_path)
    client = _client(tmp_path, RUNTIME_DIR=str(tmp_path / 'runtime'))
    response = client.post('/api/ml/predict', json={
        'model_type': 'regression', 'stock_code': '300750', 'as_of_date': '2024-07-10'})
    assert response.status_code == 404
    assert '尚未训练' in response.get_json()['message']
