"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：风险传导与事件分析 Flask 路由模块
负责人：TODO（成员A姓名）
学号：TODO（成员A学号）
模块功能：提供知识图谱查询、情景风险模拟、金融事件抽取及历史事件特征接口。
对应实验：实验一、实验二
"""
import json
from pathlib import Path
from flask import Blueprint, current_app, jsonify, request
import requests

from data_service.cleaner import iso_date
from data_service.repository import FileRepository
from .event_analyzer import analyze_event, build_event_features
from .graph_builder import (
    GraphValidationError,
    SCENARIO_RELATION_MAP,
    load_graph_from_repository,
    validate_graph_data,
)
from .risk_engine import SCENARIO_CONFIG, simulate_risk

bp = Blueprint('risk', __name__, url_prefix='/api')


def _api_response(data=None, message='success', status=200):
    """构造符合公共契约的 JSON 响应。

    参数：
        data: 业务数据。
        message (str): 提示消息。
        status (int): HTTP 状态码与 code 字段值。
    返回值：
        tuple: (Flask Response, int 状态码)。
    """
    return jsonify({'code': status, 'message': message, 'data': data}), status


def _get_repository():
    """从当前 Flask 应用获取统一的数据访问层 Repository。

    参数：
        无。
    返回值：
        FileRepository | MySQLRepository: 数据访问层实例。
    """
    repo = current_app.config.get('DATA_REPOSITORY')
    if repo is not None:
        return repo
    return FileRepository(current_app.config.get('DATA_DIR', 'data/sample'))


def _get_llm_config():
    """从 Flask 配置中读取大模型 API 参数（不向客户端泄露密钥）。

    参数：
        无。
    返回值：
        dict: 包含 base_url、api_key、model、timeout 的字典。
    """
    return {
        'base_url': current_app.config.get('LLM_BASE_URL', ''),
        'api_key': current_app.config.get('LLM_API_KEY', ''),
        'model': current_app.config.get('LLM_MODEL', 'gpt-4o-mini'),
        'timeout': current_app.config.get('LLM_TIMEOUT', 25),
    }


def _persist_event(repo, event):
    """将新抽取的事件幂等写入本地 JSON 或 MySQL events 表。

    参数：
        repo: 当前 Repository 实例。
        event (dict): 待保存事件字典。
    返回值：
        None。
    """
    if repo.__class__.__name__ == 'MySQLRepository':
        from data_service.database import connect, upsert_payloads
        connection = connect()
        try:
            upsert_payloads(connection, 'events', [event])
        finally:
            connection.close()
        return

    root = Path(getattr(repo, 'root', current_app.config.get('DATA_DIR', 'data/sample')))
    root.mkdir(parents=True, exist_ok=True)
    existing = {e['event_id']: e for e in repo.get_events() if e.get('event_id')}
    existing[event['event_id']] = event
    ordered = sorted(existing.values(), key=lambda e: (e.get('published_at') or '', e.get('event_id') or ''))
    (root / 'events.json').write_text(
        json.dumps(ordered, ensure_ascii=False, indent=2, allow_nan=False),
        encoding='utf-8',
    )


@bp.errorhandler(GraphValidationError)
def handle_graph_validation_error(error):
    """处理图谱与情景参数校验错误，返回 400 JSON。"""
    return _api_response(None, str(error), 400)


@bp.errorhandler(ValueError)
def handle_value_error(error):
    """处理请求参数格式错误，返回 400 JSON。"""
    return _api_response(None, str(error), 400)


@bp.get('/graph')
def get_graph():
    """获取产业链知识图谱节点、关系边与可选情景元数据（支持可选 scenario 过滤）。"""
    repo = _get_repository()
    graph_data = load_graph_from_repository(repo)
    nodes, edges = graph_data['nodes'], graph_data['edges']
    validate_graph_data(nodes, edges)

    scenario = request.args.get('scenario')
    if scenario:
        if scenario not in SCENARIO_RELATION_MAP:
            raise ValueError(f'未知 scenario: {scenario}，可选: {", ".join(sorted(SCENARIO_RELATION_MAP))}')
        target_rel = SCENARIO_RELATION_MAP[scenario]
        edges = [e for e in edges if e.get('relation_type') in (target_rel, 'belongs_to')]

    return _api_response({
        'nodes': nodes,
        'edges': edges,
        'scenarios': list(SCENARIO_CONFIG.values()),
    })


@bp.post('/simulate')
def simulate():
    """执行风险传导情景模拟：接收冲击源、冲击幅度、情景类型及可选临时权重，返回传播结果。"""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ValueError('请求体必须为合法 JSON 对象')

    source_node = body.get('source_node')
    if not source_node or not isinstance(source_node, str):
        raise ValueError('缺少必需参数 source_node')

    if 'shock_pct' not in body or body['shock_pct'] is None:
        raise ValueError('缺少必需参数 shock_pct')
    shock_pct = body['shock_pct']

    scenario = body.get('scenario', 'cost_increase')
    weights = body.get('weights')
    if weights == {}:
        weights = None

    repo = _get_repository()
    graph_data = load_graph_from_repository(repo)
    result = simulate_risk(
        nodes=graph_data['nodes'],
        edges=graph_data['edges'],
        source_node=source_node,
        shock_pct=shock_pct,
        scenario=scenario,
        weights=weights,
    )
    return _api_response(result)


@bp.post('/events/analyze')
def analyze_news_event():
    """对指定新闻 ID 或自定义财经文本执行事件抽取，返回结构化事件、原文证据及核验状态。"""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ValueError('请求体必须为合法 JSON 对象')

    news_id = body.get('news_id')
    text = body.get('text')
    mode = body.get('mode', 'auto')
    refresh = bool(body.get('refresh', False))
    save_result = bool(body.get('save', False))

    if not news_id and not text:
        raise ValueError('必须提供 news_id 或 text 参数之一')

    repo = _get_repository()
    graph_data = load_graph_from_repository(repo)
    valid_nodes = {n['node_id'] for n in graph_data['nodes'] if n.get('node_type') == 'stage'}

    title = body.get('title') or ''
    published_at = body.get('published_at')
    source_url = body.get('source_url')

    if news_id:
        # 非强制刷新且非显式要求在线 LLM 时，优先复用已保存的事件缓存结果。
        if not refresh and mode != 'llm':
            for cached in repo.get_events():
                if cached.get('news_id') == news_id:
                    return _api_response({
                        'event': cached,
                        'evidence': {
                            'text': cached.get('evidence_text'),
                            'url': cached.get('evidence_url'),
                        },
                        'review_status': cached.get('review_status'),
                        'cached': True,
                    })

        matched_news = next((n for n in repo.get_news() if n.get('news_id') == news_id), None)
        if matched_news is None:
            return _api_response(None, f'未找到 news_id={news_id} 对应的新闻记录', 404)
        title = matched_news.get('title') or ''
        text = matched_news.get('content') or title
        published_at = matched_news.get('published_at')
        source_url = matched_news.get('source_url')

    try:
        event = analyze_event(
            text=text,
            title=title,
            news_id=news_id,
            published_at=published_at,
            source_url=source_url,
            valid_nodes=valid_nodes,
            mode=mode,
            llm_config=_get_llm_config(),
        )
    except RuntimeError as exc:
        return _api_response(None, str(exc), 400)
    except (requests.RequestException, KeyError, json.JSONDecodeError) as exc:
        current_app.logger.warning('大模型事件抽取请求失败: %s', exc)
        return _api_response(None, f'大模型 API 调用失败或响应解析异常: {exc}', 502)

    if save_result:
        _persist_event(repo, event)

    return _api_response({
        'event': event,
        'evidence': {
            'text': event.get('evidence_text'),
            'url': event.get('evidence_url'),
        },
        'review_status': event.get('review_status'),
        'cached': False,
    })


@bp.get('/events')
def list_events():
    """查询已保存的历史金融事件，支持日期区间、核验状态、来源节点与分页筛选。"""
    start = request.args.get('start_date')
    end = request.args.get('end_date')
    start = iso_date(start) if start else None
    end = iso_date(end) if end else None
    if start and end and start > end:
        raise ValueError('start_date 不能晚于 end_date')

    limit = int(request.args.get('limit', 100))
    offset = int(request.args.get('offset', 0))
    if not 1 <= limit <= 1000 or offset < 0:
        raise ValueError('limit 应为 1 至 1000，offset 不能为负')

    review_status = request.args.get('review_status')
    source_node = request.args.get('source_node')
    event_type = request.args.get('event_type')

    rows = _get_repository().get_events(start_date=start, end_date=end)
    if review_status:
        rows = [r for r in rows if r.get('review_status') == review_status]
    if source_node:
        rows = [r for r in rows if r.get('source_node') == source_node]
    if event_type:
        rows = [r for r in rows if r.get('event_type') == event_type]

    return _api_response({'items': rows[offset:offset + limit], 'total': len(rows)})


@bp.get('/events/features')
def event_features():
    """按日期和产业环节汇总已核验历史事件特征（供成员 C 特征工程与对照实验使用）。"""
    start = request.args.get('start_date')
    end = request.args.get('end_date')
    start = iso_date(start) if start else None
    end = iso_date(end) if end else None
    if start and end and start > end:
        raise ValueError('start_date 不能晚于 end_date')

    include_pending = request.args.get('include_pending', '0').lower() in ('1', 'true', 'yes')
    events = _get_repository().get_events(start_date=start, end_date=end)
    summary = build_event_features(
        events,
        start_date=start,
        end_date=end,
        include_pending=include_pending,
    )
    return _api_response(summary)
