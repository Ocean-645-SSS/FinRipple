"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：指标与统计接口
负责人：TODO（成员C姓名）
学号：TODO（成员C学号）
模块功能：对外提供 /api/indicators 与 /api/statistics，返回前端图表所需的指标与统计结果。
对应实验：实验一

口径说明：
1. 收益类指标使用前复权行情（qfq），响应中的 adjust_type 字段标明所用口径；
2. 现有前端契约（/api/indicators、/api/statistics 的原有字段）保持不变，新增字段同步写入
   docs/contracts/indicators_example.json 并标注「待 A/B/D 确认」；
3. 数据源不具备前复权能力时返回 502 并说明补救办法，禁止用 200 + 空数组掩盖问题。
"""
from datetime import date, timedelta

from flask import Blueprint, current_app, jsonify, request

from analysis.errors import RepositoryDataError
from analysis.features import (financial_profiles, has_insufficient_cross_section,
                               load_prices)
from analysis.indicators import (compute_indicators, correlation_matrix,
                                 return_distribution, scatter_points)
from data_service.cleaner import stock_code as _normalize_code
from data_service.repository import FileRepository

# 路径与开发规范第 6 节一致，url_prefix 固定为 /api。
bp = Blueprint('analysis', __name__, url_prefix='/api')

# 指标预热所需的自然日回溯长度：20 个交易日约 28 个自然日，留足节假日余量。
LOOKBACK_DAYS = 45

# 响应中随附单位说明，前端展示时据此换算，不在后端转百分数。
UNIT = {
    'trade_date': 'YYYY-MM-DD',
    'daily_return': '小数(0.01=1%)',
    'return_5d': '小数(0.01=1%)',
    'volatility_20d': '小数(日收益率样本标准差,ddof=1)',
    'volume_change': '小数(0.01=1%)',
    'ma5': '元(前复权)',
    'ma20': '元(前复权)',
}

# 统计接口使用的补充单位说明，与指标单位合并返回。
STATISTICS_UNIT = dict(UNIT, **{
    'correlation': '皮尔逊相关系数(-1~1)',
    'distributions': '小数(0.01=1%)',
    'scatter': '收益为小数，波动为日收益率样本标准差',
    'profiles': 'z值(基准为全量企业最新一期横截面)',
    'values': '小数(原始财务比率)',
})


def _resp(data=None, message='success', status=200):
    """构造统一响应体；字段与 app.py 的 make_api_response 保持一致，勿单独变更格式。"""
    return jsonify({'code': status, 'message': message, 'data': data}), status


def _get_repository():
    """获取应用装配的数据访问层；单元测试未装配时回退到文件实现。"""
    repository = current_app.config.get('DATA_REPOSITORY')
    if repository is not None:
        return repository
    return FileRepository(current_app.config.get('DATA_DIR', 'data/sample'))


def _parse_date(value, name):
    """校验 ISO 日期参数。

    参数：
        value (str | None): 原始参数值。
        name (str): 参数名，用于错误提示。
    返回值：
        tuple[str | None, str | None]: (规范化日期, 错误信息)，二者互斥。
    """
    if not value:
        return None, None
    try:
        return date.fromisoformat(value).isoformat(), None
    except (TypeError, ValueError):
        return None, f'{name} 不是合法日期，格式应为 YYYY-MM-DD'


def _parse_codes(raw_values):
    """批量规范化股票代码列表。

    参数：
        raw_values (list[str]): 原始代码列表，可包含空值。
    返回值：
        tuple[list[str] | None, str | None]: (代码列表, 错误信息)，二者互斥。
    """
    codes, invalid = [], []
    for raw in raw_values:
        if not raw:
            continue
        try:
            codes.append(_normalize_code(raw))
        except (ValueError, TypeError):
            invalid.append(str(raw))
    if invalid:
        return None, '股票代码不合法: ' + ', '.join(invalid)
    return codes or None, None


def _warm_start(start_date):
    """为指标计算预留预热区间，避免请求窗口首日因样本不足全部为 None。

    参数：
        start_date (str | None): 请求的起始日期，ISO 格式。
    返回值：
        str | None: 提前 LOOKBACK_DAYS 天的日期；未指定起始日期时返回 None。
    """
    if not start_date:
        return None
    return (date.fromisoformat(start_date) - timedelta(days=LOOKBACK_DAYS)).isoformat()


def _clip_items(items, start_date):
    """丢弃预热期计算出的记录，只保留请求区间内的结果。

    参数：
        items (list[dict]): 指标记录，按日期升序。
        start_date (str | None): 请求的起始日期。
    返回值：
        list[dict]: 过滤后的记录。
    """
    if not start_date:
        return items
    return [item for item in items if str(item.get('trade_date', '')) >= start_date]


@bp.get('/indicators')
def api_indicators():
    """GET /api/indicators：按股票代码返回指标时间序列。"""
    raw_code = (request.args.get('stock_code') or '').strip()
    if not raw_code:
        return _resp(None, '缺少参数 stock_code', 400)

    try:
        code = _normalize_code(raw_code)
    except (ValueError, TypeError):
        return _resp(None, '参数 stock_code 不合法', 400)

    start_date, error = _parse_date(request.args.get('start_date'), 'start_date')
    if error:
        return _resp(None, error, 400)
    end_date, error = _parse_date(request.args.get('end_date'), 'end_date')
    if error:
        return _resp(None, error, 400)
    if start_date and end_date and start_date > end_date:
        return _resp(None, 'start_date 不能晚于 end_date', 400)

    try:
        rows = load_prices(_get_repository(), 'qfq', [code],
                           _warm_start(start_date), end_date)
    except RepositoryDataError as error:
        # 数据源不具备前复权能力时必须显式失败，避免前端画出空图却以为没数据。
        return _resp(None, str(error), 502)

    items = _clip_items(compute_indicators(rows), start_date)
    return _resp({
        'items': items,
        'total': len(items),
        'stock_code': code,
        'adjust_type': 'qfq',
        'unit': UNIT,
    })


@bp.get('/statistics')
def api_statistics():
    """GET /api/statistics：返回相关系数、财务画像、收益率分布与散点数据。"""
    raw_codes = [item.strip() for item in (request.args.get('stock_codes') or '').split(',')]
    codes, error = _parse_codes(raw_codes)
    if error:
        return _resp(None, error, 400)

    start_date, error = _parse_date(request.args.get('start_date'), 'start_date')
    if error:
        return _resp(None, error, 400)
    end_date, error = _parse_date(request.args.get('end_date'), 'end_date')
    if error:
        return _resp(None, error, 400)
    if start_date and end_date and start_date > end_date:
        return _resp(None, 'start_date 不能晚于 end_date', 400)

    repository = _get_repository()
    try:
        rows = load_prices(repository, 'qfq', codes, _warm_start(start_date), end_date)
    except RepositoryDataError as error:
        return _resp(None, str(error), 502)

    if not rows:
        # 区间内确实没有记录时返回空数组而不是 null，前端据此展示空态。
        return _resp({'correlation': {'labels': [], 'matrix': []}, 'profiles': [],
                      'distributions': [], 'scatter': [], 'adjust_type': 'qfq',
                      'unit': STATISTICS_UNIT})

    profiles = financial_profiles(repository, codes, as_of_date=end_date)
    return _resp({
        'correlation': correlation_matrix(rows, start_date=start_date, end_date=end_date),
        'profiles': profiles,
        'distributions': return_distribution(rows, start_date, end_date),
        'scatter': scatter_points(rows, start_date, end_date),
        'adjust_type': 'qfq',
        'window': {'start': start_date, 'end': end_date},
        'profile_warning': 'insufficient_cross_section' if has_insufficient_cross_section(profiles) else None,
        'unit': STATISTICS_UNIT,
    })
