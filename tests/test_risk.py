"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：成员 A 单元测试与接口集成测试
负责人：TODO（成员A姓名）
学号：TODO（成员A学号）
模块功能：验证知识图谱校验、风险传导算法、敏感性分析、事件抽取及 Flask 应用工厂与 API 契约。
对应实验：实验一、实验二
"""
import copy
import json
from unittest.mock import MagicMock, patch
import pytest

from app import create_app
from data_service.repository import FileRepository
from risk.event_analyzer import analyze_event, build_event_features
from risk.graph_builder import GraphValidationError, build_full_graph, build_scenario_graph
from risk.risk_engine import run_sensitivity_analysis, simulate_risk


@pytest.fixture()
def sample_graph():
    """加载 data/sample 中的真实图谱数据副本，供各测试用例复用。"""
    repo = FileRepository('data/sample')
    return repo.get_graph()


@pytest.fixture()
def client(tmp_path):
    """创建隔离测试客户端，避免写操作污染 data/sample 原始快照。"""
    app = create_app({
        'TESTING': True,
        'DATA_MODE': 'file',
        'DATA_DIR': 'data/sample',
        'DATA_REPOSITORY': FileRepository('data/sample'),
        'LLM_BASE_URL': '',
        'LLM_API_KEY': '',
    })
    return app.test_client()


def test_sample_graph_validates_all_scenarios(sample_graph):
    """验证真实图谱节点、边及三种独立情景子图均通过无环与入边权重约束校验。"""
    full = build_full_graph(sample_graph['nodes'], sample_graph['edges'])
    assert full.number_of_nodes() == 14
    assert full.number_of_edges() == 22

    for scenario in ('cost_increase', 'supply_shortage', 'demand_drop'):
        dag = build_scenario_graph(sample_graph['nodes'], sample_graph['edges'], scenario=scenario)
        assert dag.number_of_nodes() == 4
        assert dag.number_of_edges() == 4


def test_chain_and_multiparent_math():
    """验证开发规范示例：单链 20*0.6=12、12*0.4=4.8，以及多父节点求和与负向边反转。"""
    nodes = [
        {'node_id': 'stage:a', 'label': 'A', 'node_type': 'stage', 'stage_id': 'a'},
        {'node_id': 'stage:b', 'label': 'B', 'node_type': 'stage', 'stage_id': 'b'},
        {'node_id': 'stage:c', 'label': 'C', 'node_type': 'stage', 'stage_id': 'c'},
    ]
    # 1. 单链验证：20 * 0.6 = 12, 12 * 0.4 = 4.8
    chain_edges = [
        {'edge_id': 'e1', 'source': 'stage:a', 'target': 'stage:b', 'relation_type': 'cost_dependency',
         'weight': 0.6, 'weight_type': 'assumed', 'direction': 1},
        {'edge_id': 'e2', 'source': 'stage:b', 'target': 'stage:c', 'relation_type': 'cost_dependency',
         'weight': 0.4, 'weight_type': 'assumed', 'direction': 1},
    ]
    res = simulate_risk(nodes, chain_edges, 'stage:a', 20, 'cost_increase')
    exp = {n['node_id']: n['exposure'] for n in res['nodes']}
    assert exp == {'stage:a': 20.0, 'stage:b': 12.0, 'stage:c': 4.8}

    # 2. 零冲击全零
    zero_res = simulate_risk(nodes, chain_edges, 'stage:a', 0, 'cost_increase')
    assert all(n['exposure'] == 0.0 for n in zero_res['nodes'])

    # 3. 负向边符号反转 + 多父节点求和：B = 20*0.6 = 12, C = 12*0.4*(-1) + 20*0.2*(+1) = -4.8 + 4.0 = -0.8
    multi_edges = copy.deepcopy(chain_edges)
    multi_edges[1]['direction'] = -1
    multi_edges.append({
        'edge_id': 'e3', 'source': 'stage:a', 'target': 'stage:c', 'relation_type': 'cost_dependency',
        'weight': 0.2, 'weight_type': 'assumed', 'direction': 1,
    })
    multi_res = simulate_risk(nodes, multi_edges, 'stage:a', 20, 'cost_increase')
    multi_exp = {n['node_id']: n['exposure'] for n in multi_res['nodes']}
    assert multi_exp['stage:b'] == 12.0
    assert multi_exp['stage:c'] == -0.8


def test_graph_validation_rejects_cycles_and_bad_weights():
    """验证环路、非法权重、入边权重和超限与不存在节点均返回 GraphValidationError。"""
    nodes = [
        {'node_id': 'stage:a', 'label': 'A', 'node_type': 'stage', 'stage_id': 'a'},
        {'node_id': 'stage:b', 'label': 'B', 'node_type': 'stage', 'stage_id': 'b'},
    ]
    # 环路检测
    cycle_edges = [
        {'edge_id': 'e1', 'source': 'stage:a', 'target': 'stage:b', 'relation_type': 'cost_dependency',
         'weight': 0.5, 'weight_type': 'assumed', 'direction': 1},
        {'edge_id': 'e2', 'source': 'stage:b', 'target': 'stage:a', 'relation_type': 'cost_dependency',
         'weight': 0.5, 'weight_type': 'assumed', 'direction': 1},
    ]
    with pytest.raises(GraphValidationError, match='环路'):
        simulate_risk(nodes, cycle_edges, 'stage:a', 20, 'cost_increase')

    # 权重越界
    bad_weight_edges = [
        {'edge_id': 'e1', 'source': 'stage:a', 'target': 'stage:b', 'relation_type': 'cost_dependency',
         'weight': 1.5, 'weight_type': 'assumed', 'direction': 1},
    ]
    with pytest.raises(GraphValidationError, match='权重'):
        simulate_risk(nodes, bad_weight_edges, 'stage:a', 20, 'cost_increase')

    # 不存在源节点
    valid_edges = [
        {'edge_id': 'e1', 'source': 'stage:a', 'target': 'stage:b', 'relation_type': 'cost_dependency',
         'weight': 0.5, 'weight_type': 'assumed', 'direction': 1},
    ]
    with pytest.raises(GraphValidationError, match='冲击源节点不存在'):
        simulate_risk(nodes, valid_edges, 'stage:nonexistent', 20, 'cost_increase')


def test_real_scenarios_immutability_and_sensitivity(sample_graph):
    """验证真实图谱模拟确定性、默认权重不可变性、逆向需求情景及三档敏感性分析。"""
    original_edges = copy.deepcopy(sample_graph['edges'])

    # 1. 正向成本上升：stage:lithium=20 -> battery_material=12.0, battery=12*0.4+20*0.2=8.8, vehicle=8.8*0.45=3.96
    res1 = simulate_risk(sample_graph['nodes'], sample_graph['edges'], 'stage:lithium', 20, 'cost_increase')
    res2 = simulate_risk(sample_graph['nodes'], sample_graph['edges'], 'stage:lithium', 20, 'cost_increase')
    assert res1 == res2
    exp = {n['node_id']: n['exposure'] for n in res1['nodes']}
    assert exp == {
        'stage:lithium': 20.0,
        'stage:battery_material': 12.0,
        'stage:battery': 8.8,
        'stage:vehicle': 3.96,
    }
    assert len(res1['company_exposures']) == 10

    # 2. 自定义权重覆盖不得修改默认关系表；且入边和 > 1 时拒绝
    override_res = simulate_risk(
        sample_graph['nodes'], sample_graph['edges'], 'stage:lithium', 20, 'cost_increase',
        weights={'e_cost_1': 0.8},
    )
    assert sample_graph['edges'] == original_edges
    assert {n['node_id']: n['exposure'] for n in override_res['nodes']}['stage:battery_material'] == 16.0

    with pytest.raises(GraphValidationError, match='入边权重和'):
        simulate_risk(
            sample_graph['nodes'], sample_graph['edges'], 'stage:lithium', 20, 'cost_increase',
            weights={'e_cost_2': 0.7, 'e_cost_3': 0.5},
        )

    # 3. 独立逆向情景：demand_drop 从整车向锂矿传导
    dem_res = simulate_risk(sample_graph['nodes'], sample_graph['edges'], 'stage:vehicle', -15, 'demand_drop')
    dem_exp = {n['node_id']: n['exposure'] for n in dem_res['nodes']}
    assert dem_exp['stage:vehicle'] == -15.0
    assert dem_exp['stage:battery'] == -9.75
    assert dem_exp['stage:battery_material'] == -5.3625
    assert dem_exp['stage:lithium'] == -4.6312 or dem_exp['stage:lithium'] == -4.6313

    # 4. 低/中/高敏感性分析
    sens = run_sensitivity_analysis(sample_graph['nodes'], sample_graph['edges'], 'stage:lithium', 20, 'cost_increase')
    low_veh = sens['cases']['low']['node_exposures']['stage:vehicle']
    med_veh = sens['cases']['medium']['node_exposures']['stage:vehicle']
    high_veh = sens['cases']['high']['node_exposures']['stage:vehicle']
    assert low_veh < med_veh < high_veh


def test_event_analyzer_rule_and_llm_anti_hallucination():
    """验证离线规则模式与大模型模式防幻觉校验（虚构引文/数值自动标为待审核并置空）。"""
    text = '受上游需求变化影响，近期国内电池级碳酸锂价格下跌20%，动力电池材料成本压力明显缓解。'
    rule_evt = analyze_event(text=text, published_at='2023-03-10T10:00:00+08:00', mode='rule')
    assert rule_evt['analysis_mode'] == 'rule_based'
    assert rule_evt['source_node'] == 'stage:lithium'
    assert rule_evt['event_type'] == 'cost_decrease'
    assert rule_evt['shock_magnitude'] == -20.0
    assert rule_evt['evidence_text'] in text
    assert rule_evt['review_status'] == 'verified'

    # 强制 LLM 但未配置 Key 时必须报错，不能伪装在线推理
    with pytest.raises(RuntimeError, match='未配置'):
        analyze_event(text=text, mode='llm', llm_config={})

    # 模拟大模型幻觉响应：编造原文不存在的引文和 88% 幅度
    fake_resp = MagicMock()
    fake_resp.raise_for_status.return_value = None
    fake_resp.json.return_value = {
        'choices': [{
            'message': {
                'content': json.dumps({
                    'event_type': 'cost_decrease',
                    'source_node': 'stage:lithium',
                    'direction': -1,
                    'shock_magnitude': -88.0,
                    'magnitude_type': 'reported_pct',
                    'evidence_text': '这是一段原文根本不存在的幻觉引文',
                }, ensure_ascii=False)
            }
        }]
    }
    with patch('risk.event_analyzer.requests.post', return_value=fake_resp):
        llm_evt = analyze_event(
            text=text,
            published_at='2023-03-10T10:00:00+08:00',
            mode='llm',
            llm_config={'base_url': 'https://example.invalid/v1', 'api_key': 'test-key', 'model': 'mock-llm'},
        )
    assert llm_evt['analysis_mode'] == 'llm_api'
    assert llm_evt['shock_magnitude'] is None
    assert llm_evt['review_status'] == 'pending_review'
    assert len(llm_evt['validation_notes']) >= 2


def test_event_features_respects_review_status():
    """验证历史事件特征汇总默认排除 pending_review 事件，避免不可信记录进入特征。"""
    sample_events = [
        {'event_id': 'e1', 'published_at': '2023-01-10T12:00:00+08:00', 'source_node': 'stage:lithium',
         'event_type': 'cost_decrease', 'direction': -1, 'shock_magnitude': None, 'review_status': 'verified'},
        {'event_id': 'e2', 'published_at': '2023-01-10T15:00:00+08:00', 'source_node': 'stage:lithium',
         'event_type': 'other', 'direction': 0, 'shock_magnitude': None, 'review_status': 'pending_review'},
    ]
    summary = build_event_features(sample_events, start_date='2023-01-01', end_date='2023-12-31')
    assert summary['coverage']['usable_verified_events'] == 1
    assert summary['coverage']['excluded_unverified_events'] == 1
    assert len(summary['items']) == 1


def test_flask_app_integration_and_api_contracts(client):
    """验证统一应用工厂同时集成 A/B Blueprint，并覆盖正常请求与 400/404/405 响应契约。"""
    # 健康检查
    r_health = client.get('/api/health')
    assert r_health.status_code == 200
    h_data = r_health.get_json()
    assert h_data['code'] == 200
    assert 'data_service' in h_data['data']['blueprints']
    assert 'risk' in h_data['data']['blueprints']

    # 成员 B 接口通过成员 A 的应用工厂正常工作
    r_comp = client.get('/api/companies')
    assert r_comp.status_code == 200
    assert r_comp.get_json()['data']['total'] == 10

    # GET /api/graph
    r_graph = client.get('/api/graph')
    assert r_graph.status_code == 200
    g_data = r_graph.get_json()['data']
    assert len(g_data['nodes']) == 14
    assert len(g_data['edges']) == 22

    # POST /api/simulate
    r_sim = client.post('/api/simulate', json={
        'source_node': 'stage:lithium',
        'shock_pct': 20,
        'scenario': 'cost_increase',
        'weights': {},
    })
    assert r_sim.status_code == 200
    s_data = r_sim.get_json()['data']
    assert s_data['assumptions']['unit'] == 'scenario_index'
    assert s_data['ranking'][0]['node_id'] == 'stage:battery_material'
    assert s_data['ranking'][0]['exposure'] == 12.0

    # 参数错误返回 400
    r_bad = client.post('/api/simulate', json={'source_node': 'stage:unknown', 'shock_pct': 20})
    assert r_bad.status_code == 400
    assert r_bad.get_json()['code'] == 400

    # GET /api/events 与 POST /api/events/analyze
    r_events = client.get('/api/events?start_date=2023-01-01&end_date=2025-12-31')
    assert r_events.status_code == 200
    events_payload = r_events.get_json()['data']
    assert events_payload['total'] == 58
    first_news_id = events_payload['items'][0]['news_id']

    r_ana_cached = client.post('/api/events/analyze', json={'news_id': first_news_id})
    assert r_ana_cached.status_code == 200
    assert r_ana_cached.get_json()['data']['cached'] is True

    r_ana_text = client.post('/api/events/analyze', json={
        'text': '近期动力电池产能供应紧张，多家车企交付周期延长。',
        'mode': 'rule',
    })
    assert r_ana_text.status_code == 200
    assert r_ana_text.get_json()['data']['event']['event_type'] == 'supply_shortage'

    # 不存在新闻 ID 返回 404
    r_404_news = client.post('/api/events/analyze', json={'news_id': 'nonexistent_id_000'})
    assert r_404_news.status_code == 404
    assert r_404_news.get_json()['code'] == 404

    # 未知路由 404 与方法不允许 405
    assert client.get('/api/not_a_real_route').status_code == 404
    assert client.get('/api/simulate').status_code == 405

    # GET /api/events/features
    r_feat = client.get('/api/events/features?start_date=2023-01-01&end_date=2025-12-31')
    assert r_feat.status_code == 200
    assert r_feat.get_json()['data']['coverage']['total_input_events'] == 58
