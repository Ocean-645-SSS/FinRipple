"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：金融新闻与公告事件抽取模块
负责人：TODO（成员A姓名）
学号：TODO（成员A学号）
模块功能：支持大模型 API 与离线规则双模式抽取结构化金融事件，严格执行字段、节点与原文证据核验，并为成员 C 提供历史事件特征汇总。
对应实验：实验二
"""
import hashlib
import json
import math
import re
import requests

VALID_EVENT_TYPES = {
    'cost_increase',
    'cost_decrease',
    'supply_shortage',
    'supply_expansion',
    'demand_drop',
    'demand_increase',
    'policy_change',
    'market_competition',
    'other',
}
VALID_DIRECTIONS = {-1, 0, 1}
VALID_MAGNITUDE_TYPES = {'reported_pct', 'reported_value', 'none'}
VALID_REVIEW_STATUS = {'verified', 'pending_review', 'rejected'}

DEFAULT_STAGE_NODES = {
    'stage:lithium',
    'stage:battery_material',
    'stage:battery',
    'stage:vehicle',
}

# 环节关键词词典：用于离线规则模式定位受影响产业环节。
STAGE_KEYWORDS = {
    'stage:lithium': ('碳酸锂', '氢氧化锂', '锂矿', '锂盐', '锂价', '锂资源', '锂辉石', '赣锋锂业', '天齐锂业'),
    'stage:battery_material': ('电池材料', '正极材料', '负极材料', '电解液', '隔膜', '三元材料', '磷酸铁锂材料', '前驱体', '容百科技', '当升科技'),
    'stage:battery': ('动力电池', '锂电池', '电池厂', '电芯', '装车量', '宁德时代', '亿纬锂能', '锂矿返利'),
    'stage:vehicle': ('新能源汽车', '新能源车', '整车', '车企', '乘用车', '汽车销量', '比亚迪', '长安汽车', '上汽集团', '广汽集团'),
}

# 事件类型规则表：(event_type, direction, 关键词元组)
EVENT_RULES = [
    ('cost_increase', 1, ('锂价上涨', '价格上涨', '成本上升', '成本上涨', '涨价', '原材料上涨', '价格飙升', '高位运行')),
    ('cost_decrease', -1, ('跌破', '价格下跌', '锂价下跌', '持续下跌', '降价', '成本下降', '价格回落', '价格腰斩', '看空锂价')),
    ('supply_shortage', 1, ('供应收缩', '供应紧张', '减产', '停产', '产能受限', '缺芯', '短缺', '供应中断')),
    ('supply_expansion', -1, ('产能过剩', '扩产', '供给过剩', '产能扩张', '库存高企', '产能利用率低')),
    ('demand_drop', -1, ('需求下降', '需求放缓', '销量下滑', '增速放缓', '去库存', '猛踩刹车', '洗牌加剧')),
    ('market_competition', -1, ('价格战', '淘汰赛', '内卷', '竞争加剧', '竞争愈加激烈', '变相促销')),
    ('demand_increase', 1, ('销量增长', '需求旺盛', '创历史新高', '交付增长', '产销两旺', '出口增长', '渗透率提升')),
    ('policy_change', 0, ('管理办法', '政策', '补贴', '准入', '关税', '工信部', '工业和信息化部', '发改委', '标准')),
]

# 仅匹配带有明确变动动词的百分比数值，避免把市场份额、渗透率等误判为冲击幅度。
CHANGE_PCT_PATTERN = re.compile(
    r'(?:上涨|上升|增长|增加|提高|飙升|下跌|下降|下滑|降幅|跌幅|回调|回落|收缩|减少|降价)'
    r'[^。！？；\n]{0,8}?(\d+(?:\.\d+)?)\s*%'
)


def _split_sentences(text):
    """将中文新闻或公告切分为自然句列表，便于抽取原文证据。

    参数：
        text (str): 原始文本。
    返回值：
        list[str]: 去除首尾空白后的非空句子列表。
    """
    parts = re.split(r'[。！？；\n]+', text or '')
    return [p.strip() for p in parts if p.strip()]


def _make_event_id(news_id, text, analysis_mode):
    """基于新闻 ID 或文本摘要生成确定性事件 ID。

    参数：
        news_id (str | None): 关联新闻 ID。
        text (str): 原文文本。
        analysis_mode (str): 分析模式（rule_based / llm_api）。
    返回值：
        str: 格式为 evt_<16位十六进制> 的事件唯一标识。
    """
    seed = f'{news_id or ""}|{analysis_mode}|{(text or "")[:300]}'
    digest = hashlib.sha256(seed.encode('utf-8')).hexdigest()[:16]
    return f'evt_{digest}'


def _detect_source_node(title, content, valid_nodes):
    """根据标题（加权）与正文关键词频次判断主要受影响的产业环节节点。

    参数：
        title (str): 新闻标题（可为空）。
        content (str): 新闻正文。
        valid_nodes (set[str]): 当前图谱允许的合法节点集合。
    返回值：
        tuple[str, int]: (最匹配的环节节点 ID, 命中得分)。
    """
    scores = {}
    for node_id, keywords in STAGE_KEYWORDS.items():
        if node_id not in valid_nodes:
            continue
        score = 0
        for kw in keywords:
            # 标题命中权重高于正文，更能反映新闻的核心冲击对象。
            score += (title or '').count(kw) * 3
            score += (content or '').count(kw)
        scores[node_id] = score

    if not scores:
        return 'stage:vehicle', 0
    best_node = max(scores.keys(), key=lambda nid: (scores[nid], nid))
    return best_node, scores[best_node]


def _extract_reported_pct(sentence, direction):
    """从原文证据句中提取明确报道的变动百分比（未明确报道时返回 None，不虚构数值）。

    参数：
        sentence (str): 原文证据句。
        direction (int): 事件方向（+1 / -1 / 0）。
    返回值：
        tuple[float | None, str]: (冲击幅度百分比数值或 None, magnitude_type)。
    """
    match = CHANGE_PCT_PATTERN.search(sentence or '')
    if not match:
        return None, 'none'
    raw_val = float(match.group(1))
    if not math.isfinite(raw_val) or raw_val > 500.0:
        return None, 'none'
    signed = -raw_val if direction == -1 and raw_val > 0 else raw_val
    return round(signed, 4), 'reported_pct'


def _analyze_with_rules(text, title='', news_id=None, published_at=None, source_url=None, valid_nodes=None):
    """离线规则模式事件抽取：纯本地运行，保证原文证据精确可追溯，不伪装在线大模型推理。

    参数：
        text (str): 待分析文本（正文或合并文本）。
        title (str): 可选标题。
        news_id (str | None): 可选新闻 ID。
        published_at (str | None): 可选发布时间（ISO 8601），不凭空捏造。
        source_url (str | None): 可选原文链接。
        valid_nodes (set[str] | None): 图谱合法节点集合。
    返回值：
        dict: 符合公共契约的事件记录字典。
    """
    allowed_nodes = set(valid_nodes) if valid_nodes else set(DEFAULT_STAGE_NODES)
    full_text = f'{title}\n{text}'.strip() if title else (text or '').strip()
    sentences = _split_sentences(full_text)

    source_node, stage_score = _detect_source_node(title, text, allowed_nodes)

    best_event_type = 'other'
    best_direction = 0
    best_hits = 0
    matched_keywords = []

    for event_type, direction, keywords in EVENT_RULES:
        hits = []
        for kw in keywords:
            count = (title or '').count(kw) * 2 + (text or '').count(kw)
            if count > 0:
                hits.extend([kw] * count)
        if len(hits) > best_hits:
            best_hits = len(hits)
            best_event_type = event_type
            best_direction = direction
            matched_keywords = list(dict.fromkeys(hits))

    # 选取包含最多命中关键词的原句作为证据，保证 100% 来源于原文。
    evidence_text = ''
    if sentences:
        if matched_keywords:
            evidence_text = max(
                sentences,
                key=lambda s: (sum(1 for kw in matched_keywords if kw in s), 1 if s in (title or '') else 0),
            )
        else:
            evidence_text = sentences[0]
    evidence_text = evidence_text[:200]

    shock_magnitude, magnitude_type = _extract_reported_pct(evidence_text, best_direction)
    validation_notes = []
    if best_event_type == 'other' or stage_score == 0:
        review_status = 'pending_review'
        validation_notes.append('规则模式未命中高置信度产业链风险事件关键词，标记为待审核。')
    else:
        review_status = 'verified'
        if shock_magnitude is None:
            validation_notes.append('原文未给出可直接核验的变动百分比，shock_magnitude 按契约置为 null。')

    return {
        'event_id': _make_event_id(news_id, full_text, 'rule_based'),
        'news_id': news_id,
        'published_at': published_at,
        'event_type': best_event_type,
        'source_node': source_node,
        'direction': best_direction,
        'shock_magnitude': shock_magnitude,
        'magnitude_type': magnitude_type,
        'evidence_text': evidence_text or None,
        'evidence_url': source_url,
        'review_status': review_status,
        'analysis_mode': 'rule_based',
        'model_version': 'rule_v1.0',
        'matched_keywords': matched_keywords,
        'validation_notes': validation_notes,
    }


def _extract_json_object(raw_content):
    """从大模型返回文本中解析 JSON 对象（兼容 Markdown 代码块包裹）。

    参数：
        raw_content (str): 大模型回复正文。
    返回值：
        dict: 解析出的 JSON 字典。
    """
    cleaned = (raw_content or '').strip()
    fence = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', cleaned, flags=re.S)
    if fence:
        cleaned = fence.group(1)
    else:
        start = cleaned.find('{')
        end = cleaned.rfind('}')
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start:end + 1]
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError('大模型输出不是 JSON 对象')
    return parsed


def _validate_and_normalize_llm_event(raw_event, full_text, news_id, published_at, source_url, valid_nodes, model_name):
    """对大模型抽取的事件执行字段、枚举、节点与原文证据防幻觉校验。

    参数：
        raw_event (dict): 大模型返回的原始 JSON 字段。
        full_text (str): 原始新闻/公告完整文本。
        news_id (str | None): 新闻 ID。
        published_at (str | None): 真实发布时间（不采信模型编造时间）。
        source_url (str | None): 原文链接。
        valid_nodes (set[str]): 合法图谱节点集合。
        model_name (str): 大模型名称。
    返回值：
        dict: 经过核验与规范化的事件字典，不可信字段自动标为 pending_review。
    """
    notes = []
    review_status = 'verified'

    event_type = str(raw_event.get('event_type', 'other')).strip()
    if event_type not in VALID_EVENT_TYPES:
        notes.append(f'非法 event_type ({event_type})，已降级为 other 并标为待审核。')
        event_type = 'other'
        review_status = 'pending_review'

    source_node = str(raw_event.get('source_node', '')).strip()
    if source_node not in valid_nodes:
        notes.append(f'模型返回节点 {source_node} 不在图谱中，已回退为规则定位并标为待审核。')
        source_node, _ = _detect_source_node('', full_text, valid_nodes)
        review_status = 'pending_review'

    direction = raw_event.get('direction', 0)
    if isinstance(direction, bool) or direction not in VALID_DIRECTIONS:
        notes.append(f'非法 direction ({direction})，已置为 0 并标为待审核。')
        direction = 0
        review_status = 'pending_review'
    else:
        direction = int(direction)

    # 原文证据必须真实出现在输入文本中，防止大模型编造引文。
    evidence_text = raw_event.get('evidence_text')
    if not isinstance(evidence_text, str) or not evidence_text.strip() or evidence_text.strip() not in full_text:
        notes.append('模型返回的 evidence_text 未在原文中精确出现，已标为待审核。')
        sentences = _split_sentences(full_text)
        evidence_text = sentences[0][:200] if sentences else None
        review_status = 'pending_review'
    else:
        evidence_text = evidence_text.strip()[:200]

    # 冲击幅度核验：若原文不存在该数值则置空，严禁 AI 虚构数值。
    shock_magnitude = raw_event.get('shock_magnitude')
    magnitude_type = str(raw_event.get('magnitude_type', 'none')).strip()
    if magnitude_type not in VALID_MAGNITUDE_TYPES:
        magnitude_type = 'none'
    if shock_magnitude is not None:
        if isinstance(shock_magnitude, bool) or not isinstance(shock_magnitude, (int, float)) or not math.isfinite(shock_magnitude):
            notes.append('模型返回非法的 shock_magnitude，已置空并标为待审核。')
            shock_magnitude = None
            magnitude_type = 'none'
            review_status = 'pending_review'
        else:
            abs_str = f'{abs(float(shock_magnitude)):g}'
            if abs_str not in full_text:
                notes.append(f'模型返回的 shock_magnitude ({shock_magnitude}) 未在原文中出现，已置空并标为待审核。')
                shock_magnitude = None
                magnitude_type = 'none'
                review_status = 'pending_review'
            else:
                shock_magnitude = round(float(shock_magnitude), 4)
                if magnitude_type == 'none':
                    magnitude_type = 'reported_pct'
    else:
        magnitude_type = 'none'

    if event_type == 'other':
        review_status = 'pending_review'

    return {
        'event_id': _make_event_id(news_id, full_text, f'llm:{model_name}'),
        'news_id': news_id,
        'published_at': published_at,
        'event_type': event_type,
        'source_node': source_node,
        'direction': direction,
        'shock_magnitude': shock_magnitude,
        'magnitude_type': magnitude_type,
        'evidence_text': evidence_text,
        'evidence_url': source_url,
        'review_status': review_status,
        'analysis_mode': 'llm_api',
        'model_version': model_name,
        'validation_notes': notes,
    }


def _analyze_with_llm(
    text,
    llm_config,
    title='',
    news_id=None,
    published_at=None,
    source_url=None,
    valid_nodes=None,
):
    """调用 OpenAI 兼容大模型 API 抽取结构化金融事件，并执行严格防幻觉校验。

    参数：
        text (str): 待分析新闻或公告正文。
        llm_config (dict): 包含 base_url、api_key、model、timeout 的配置字典。
        title (str): 可选标题。
        news_id (str | None): 可选新闻 ID。
        published_at (str | None): 可选发布时间。
        source_url (str | None): 可选原文链接。
        valid_nodes (set[str] | None): 图谱合法节点集合。
    返回值：
        dict: 校验后的事件记录字典。
    """
    base_url = (llm_config.get('base_url') or '').rstrip('/')
    api_key = llm_config.get('api_key') or ''
    model_name = llm_config.get('model') or 'gpt-4o-mini'
    timeout = float(llm_config.get('timeout', 25))

    if not base_url or not api_key:
        raise RuntimeError('未配置 LLM_BASE_URL 或 LLM_API_KEY，无法调用在线大模型 API')

    allowed_nodes = set(valid_nodes) if valid_nodes else set(DEFAULT_STAGE_NODES)
    full_text = f'{title}\n{text}'.strip() if title else (text or '').strip()

    system_prompt = (
        '你是新能源汽车产业链金融风险事件抽取助手。请仅基于输入原文抽取结构化 JSON，'
        '严禁虚构数值、日期或供应关系。返回单个 JSON 对象，包含字段：'
        'event_type（可选 cost_increase/cost_decrease/supply_shortage/supply_expansion/'
        'demand_drop/demand_increase/policy_change/market_competition/other）、'
        f'source_node（必须属于 {sorted(allowed_nodes)}）、'
        'direction（+1、-1 或 0）、shock_magnitude（若原文无明确变动数值必须为 null）、'
        'magnitude_type（reported_pct/reported_value/none）、'
        'evidence_text（必须逐字摘自原文的连续片段）。'
    )

    endpoint = base_url if base_url.endswith('/chat/completions') else f'{base_url}/chat/completions'
    resp = requests.post(
        endpoint,
        headers={
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
        },
        json={
            'model': model_name,
            'temperature': 0,
            'messages': [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': full_text[:3000]},
            ],
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    payload = resp.json()
    content = payload['choices'][0]['message']['content']
    raw_event = _extract_json_object(content)
    return _validate_and_normalize_llm_event(
        raw_event=raw_event,
        full_text=full_text,
        news_id=news_id,
        published_at=published_at,
        source_url=source_url,
        valid_nodes=allowed_nodes,
        model_name=model_name,
    )


def analyze_event(
    text,
    title='',
    news_id=None,
    published_at=None,
    source_url=None,
    valid_nodes=None,
    mode='auto',
    llm_config=None,
):
    """统一金融事件分析入口：根据配置选择大模型 API 或离线规则，返回结构化事件与证据。

    参数：
        text (str): 待分析新闻或公告文本。
        title (str): 可选标题。
        news_id (str | None): 可选关联新闻 ID。
        published_at (str | None): 可选发布时间（ISO 8601）。
        source_url (str | None): 可选原文 URL。
        valid_nodes (set[str] | None): 图谱允许的节点集合。
        mode (str): 分析模式，'auto'（有 Key 走 LLM，无 Key 走规则）、'rule' 或 'llm'。
        llm_config (dict | None): LLM 配置字典（base_url / api_key / model / timeout）。
    返回值：
        dict: 符合第 5 节公共数据契约的事件字典。
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError('待分析文本 text 不能为空')
    if mode not in ('auto', 'rule', 'llm'):
        raise ValueError('mode 必须为 auto、rule 或 llm')

    cfg = llm_config or {}
    has_llm = bool(cfg.get('base_url') and cfg.get('api_key'))

    if mode == 'llm' or (mode == 'auto' and has_llm):
        return _analyze_with_llm(
            text=text,
            llm_config=cfg,
            title=title,
            news_id=news_id,
            published_at=published_at,
            source_url=source_url,
            valid_nodes=valid_nodes,
        )

    return _analyze_with_rules(
        text=text,
        title=title,
        news_id=news_id,
        published_at=published_at,
        source_url=source_url,
        valid_nodes=valid_nodes,
    )


def batch_analyze_news(news_items, valid_nodes=None, mode='rule', llm_config=None):
    """批量对真实新闻列表执行事件抽取，生成可持久化的 events 列表。

    参数：
        news_items (list[dict]): 来自 Repository.get_news() 的新闻字典列表。
        valid_nodes (set[str] | None): 图谱合法节点集合。
        mode (str): 抽取模式，默认 'rule'（可离线复现）。
        llm_config (dict | None): 可选 LLM 配置。
    返回值：
        list[dict]: 按发布时间升序排列的事件字典列表。
    """
    events = []
    for item in news_items:
        content = item.get('content') or item.get('title') or ''
        if not content.strip():
            continue
        event = analyze_event(
            text=content,
            title=item.get('title') or '',
            news_id=item.get('news_id'),
            published_at=item.get('published_at'),
            source_url=item.get('source_url'),
            valid_nodes=valid_nodes,
            mode=mode,
            llm_config=llm_config,
        )
        events.append(event)
    events.sort(key=lambda e: (e.get('published_at') or '', e.get('event_id') or ''))
    return events


def build_event_features(events, start_date=None, end_date=None, include_pending=False):
    """按交易日与环节汇总已核验历史事件特征，供成员 C 做对照实验评估（严格不引入未来信息）。

    参数：
        events (list[dict]): 事件字典列表。
        start_date (str | None): 起始日期（YYYY-MM-DD，包含端点）。
        end_date (str | None): 结束日期（YYYY-MM-DD，包含端点）。
        include_pending (bool): 是否包含待审核事件，默认 False（遵循规范，待审核不用于历史特征）。
    返回值：
        dict: 包含 items（按日期和环节汇总的特征列表）与 coverage（覆盖度与可用性说明）。
    """
    eligible = []
    excluded_pending = 0
    missing_date = 0

    for evt in events:
        status = evt.get('review_status')
        if not include_pending and status != 'verified':
            excluded_pending += 1
            continue
        pub = evt.get('published_at')
        if not pub or len(str(pub)) < 10:
            missing_date += 1
            continue
        event_date = str(pub)[:10]
        if start_date and event_date < start_date:
            continue
        if end_date and event_date > end_date:
            continue
        eligible.append((event_date, evt))

    grouped = {}
    with_magnitude = 0
    for event_date, evt in eligible:
        key = (event_date, evt['source_node'])
        bucket = grouped.setdefault(key, {
            'event_date': event_date,
            'source_node': evt['source_node'],
            'event_count': 0,
            'direction_sum': 0,
            'reported_magnitude_count': 0,
            'reported_magnitude_sum': 0.0,
            'event_types': [],
            'event_ids': [],
        })
        bucket['event_count'] += 1
        bucket['direction_sum'] += int(evt.get('direction') or 0)
        bucket['event_types'].append(evt.get('event_type', 'other'))
        bucket['event_ids'].append(evt.get('event_id'))
        if evt.get('shock_magnitude') is not None:
            with_magnitude += 1
            bucket['reported_magnitude_count'] += 1
            bucket['reported_magnitude_sum'] = round(
                bucket['reported_magnitude_sum'] + float(evt['shock_magnitude']),
                4,
            )

    items = sorted(grouped.values(), key=lambda r: (r['event_date'], r['source_node']))
    for row in items:
        row['event_types'] = sorted(set(row['event_types']))
        if row['reported_magnitude_count'] > 0:
            row['avg_reported_magnitude'] = round(
                row['reported_magnitude_sum'] / row['reported_magnitude_count'],
                4,
            )
        else:
            row['avg_reported_magnitude'] = None

    return {
        'items': items,
        'coverage': {
            'total_input_events': len(events),
            'usable_verified_events': len(eligible),
            'excluded_unverified_events': excluded_pending,
            'missing_published_at': missing_date,
            'events_with_reported_magnitude': with_magnitude,
            'unique_dates': len({r['event_date'] for r in items}),
            'note': (
                '仅汇总具备真实 published_at 且通过核验的历史事件；未覆盖日期代表无已采集新闻记录，'
                '不代表已确认无事件。若有效样本或数值幅度覆盖不足，建议成员 C 仅做基线对照并在报告中说明。'
            ),
        },
    }
