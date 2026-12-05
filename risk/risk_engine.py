"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：风险传导算法与情景模拟引擎
负责人：TODO（成员A姓名）
学号：TODO（成员A学号）
模块功能：在无环有向传播子图上按拓扑序计算冲击敞口、边贡献、传播路径、企业环节映射与权重敏感性分析。
对应实验：实验一、实验二
"""
import math
import networkx as nx

from .graph_builder import (
    GraphValidationError,
    SCENARIO_RELATION_MAP,
    build_scenario_graph,
    get_stage_companies,
)

# 三种独立情景的元信息配置（不含真实经济弹性断言，全部明确标注为假设情景）。
SCENARIO_CONFIG = {
    'cost_increase': {
        'scenario': 'cost_increase',
        'name': '原材料成本上升',
        'relation_type': SCENARIO_RELATION_MAP['cost_increase'],
        'direction_desc': '上游 -> 中游 -> 下游（正向成本传导）',
        'default_source': 'stage:lithium',
        'description': '模拟上游锂矿/锂盐或中游材料价格上涨沿成本链向下游传导的假设敞口。',
    },
    'supply_shortage': {
        'scenario': 'supply_shortage',
        'name': '供应收缩',
        'relation_type': SCENARIO_RELATION_MAP['supply_shortage'],
        'direction_desc': '上游 -> 中游 -> 下游（正向供应约束传导）',
        'default_source': 'stage:lithium',
        'description': '模拟上游或中游产能收缩、交付受阻对下游制造环节产生的假设供应敞口。',
    },
    'demand_drop': {
        'scenario': 'demand_drop',
        'name': '下游需求下降',
        'relation_type': SCENARIO_RELATION_MAP['demand_drop'],
        'direction_desc': '下游 -> 中游 -> 上游（独立逆向需求传导）',
        'default_source': 'stage:vehicle',
        'description': '在独立逆向传播子图上模拟整车终端需求收缩向电池、材料与锂盐环节传导的假设敞口。',
    },
}


def _round_val(value, digits=4):
    """将浮点数四舍五入并规避 -0.0 显示问题。

    参数：
        value (float): 待舍入数值。
        digits (int): 保留小数位数，默认 4。
    返回值：
        float: 规整后的有限浮点数。
    """
    rounded = round(float(value), digits)
    return 0.0 if rounded == 0.0 else rounded


def simulate_risk(nodes, edges, source_node, shock_pct, scenario='cost_increase', weights=None):
    """在指定情景的无环有向子图上执行风险传导模拟计算。

    算法规则（第一版）：
        1. 源节点敞口固定为 R[source] = shock_pct（有符号情景指数，百分数单位）；
        2. 仅沿从源节点可达的传播边按拓扑序逐层计算：R[v] = sum(R[u] * weight[u,v] * direction[u,v])；
        3. 不可达环节敞口为 0；企业节点按已确认的产业环节映射得到行业情景敞口；
        4. 用户临时传入的 weights 仅作用于本次模拟副本，不修改原始关系表。

    参数：
        nodes (list[dict]): 图谱节点列表。
        edges (list[dict]): 图谱关系边列表。
        source_node (str): 冲击源产业环节节点 ID（如 "stage:lithium"）。
        shock_pct (int | float): 冲击幅度（百分数单位，20 表示 20%）。
        scenario (str): 情景类型（cost_increase / supply_shortage / demand_drop）。
        weights (dict | None): 可选临时边权重覆盖字典。
    返回值：
        dict: 包含 nodes、edges、ranking、paths、company_exposures、assumptions 的模拟结果字典。
    """
    if isinstance(shock_pct, bool) or not isinstance(shock_pct, (int, float)) or not math.isfinite(shock_pct):
        raise GraphValidationError('shock_pct 必须为有限数值（百分数单位，如 20 表示 20%）')

    dag = build_scenario_graph(nodes, edges, scenario=scenario, weight_overrides=weights)

    if source_node not in dag:
        raise GraphValidationError(
            f'冲击源节点不存在或不是有效产业环节节点: {source_node}，可选: {", ".join(sorted(dag.nodes))}'
        )

    # 仅截取从源节点可达的传播子图，避免无关分支干扰拓扑传播。
    reachable = {source_node} | nx.descendants(dag, source_node)
    subdag = dag.subgraph(reachable)

    exposures = {node_id: 0.0 for node_id in dag.nodes}
    exposures[source_node] = float(shock_pct)

    # 拓扑排序保证每个节点在其全部前驱节点计算完成后才汇总入边贡献。
    for node_id in nx.topological_sort(subdag):
        if node_id == source_node:
            continue
        total = 0.0
        for pred in subdag.predecessors(node_id):
            edge_data = subdag[pred][node_id]
            total += exposures[pred] * edge_data['weight'] * edge_data['direction']
        exposures[node_id] = total

    # 整理环节节点结果（固定按 tier 与 node_id 排序，确保同一输入输出完全确定）。
    ordered_stage_ids = sorted(
        dag.nodes,
        key=lambda nid: (dag.nodes[nid].get('tier', 99), nid),
    )
    node_results = []
    for node_id in ordered_stage_ids:
        attrs = dag.nodes[node_id]
        exp_val = _round_val(exposures[node_id])
        node_results.append({
            'node_id': node_id,
            'label': attrs['label'],
            'node_type': attrs['node_type'],
            'stage_id': attrs['stage_id'],
            'is_source': node_id == source_node,
            'reachable': node_id in reachable,
            'exposure': exp_val,
        })

    # 整理可达边贡献结果；额外提供 abs_contribution 和 sign 供前端桑基图绘制。
    edge_results = []
    for u, v, edge_data in sorted(subdag.edges(data=True), key=lambda item: item[2]['edge_id']):
        contribution = exposures[u] * edge_data['weight'] * edge_data['direction']
        contrib_rounded = _round_val(contribution)
        edge_results.append({
            'edge_id': edge_data['edge_id'],
            'from': u,
            'to': v,
            'from_label': dag.nodes[u]['label'],
            'to_label': dag.nodes[v]['label'],
            'relation_type': edge_data['relation_type'],
            'weight': _round_val(edge_data['weight']),
            'weight_type': edge_data['weight_type'],
            'weight_overridden': bool(edge_data.get('weight_overridden', False)),
            'direction': edge_data['direction'],
            'contribution': contrib_rounded,
            'abs_contribution': _round_val(abs(contrib_rounded)),
            'sign': 1 if contrib_rounded > 0 else (-1 if contrib_rounded < 0 else 0),
        })

    # 敞口排名：列出除冲击源之外的受影响产业环节，按敞口绝对值降序排列。
    ranking = []
    non_source = [item for item in node_results if not item['is_source']]
    non_source.sort(key=lambda item: (-abs(item['exposure']), item['node_id']))
    for idx, item in enumerate(non_source, start=1):
        ranking.append({
            'rank': idx,
            'node_id': item['node_id'],
            'label': item['label'],
            'exposure': item['exposure'],
            'abs_exposure': _round_val(abs(item['exposure'])),
        })

    # 枚举所有简单传播路径，便于用户与报告追溯每条传导链路贡献。
    paths = []
    for target_id in ordered_stage_ids:
        if target_id == source_node or target_id not in reachable:
            continue
        for simple_path in nx.all_simple_paths(subdag, source=source_node, target=target_id):
            path_factor = 1.0
            path_edge_ids = []
            for idx in range(len(simple_path) - 1):
                u, v = simple_path[idx], simple_path[idx + 1]
                edge_data = subdag[u][v]
                path_factor *= edge_data['weight'] * edge_data['direction']
                path_edge_ids.append(edge_data['edge_id'])
            paths.append({
                'target_node': target_id,
                'target_label': dag.nodes[target_id]['label'],
                'node_path': simple_path,
                'label_path': [dag.nodes[nid]['label'] for nid in simple_path],
                'edge_ids': path_edge_ids,
                'effective_factor': _round_val(path_factor),
                'path_contribution': _round_val(float(shock_pct) * path_factor),
            })

    # 将产业环节情景敞口映射到已确认归属的上市企业，明确标注并非企业独立实测风险。
    stage_companies = get_stage_companies(nodes)
    company_exposures = []
    for stage_node_id in ordered_stage_ids:
        stage_exp = _round_val(exposures[stage_node_id])
        for comp in sorted(stage_companies.get(stage_node_id, []), key=lambda c: c['node_id']):
            company_exposures.append({
                'node_id': comp['node_id'],
                'stock_code': comp.get('stock_code', comp['node_id'].replace('company:', '')),
                'company_name': comp['label'],
                'stage_id': comp['stage_id'],
                'stage_node_id': stage_node_id,
                'stage_label': dag.nodes[stage_node_id]['label'],
                'exposure': stage_exp,
                'mapping_type': 'stage_mapped',
                'disclaimer': '按所属产业环节映射的行业情景敞口，非企业独立实测风险，不代表直接供应合同。',
            })

    has_override = bool(weights)
    weight_types = {e['weight_type'] for e in edge_results}
    overall_weight_type = 'assumed' if ('assumed' in weight_types or has_override or not weight_types) else 'estimated'

    return {
        'scenario': scenario,
        'scenario_name': SCENARIO_CONFIG[scenario]['name'],
        'source_node': source_node,
        'shock_pct': _round_val(shock_pct),
        'nodes': node_results,
        'edges': edge_results,
        'ranking': ranking,
        'paths': paths,
        'company_exposures': company_exposures,
        'assumptions': {
            'weight_type': overall_weight_type,
            'unit': 'scenario_index',
            'shock_unit': 'percent',
            'custom_weights_applied': has_override,
            'disclaimer': (
                '本结果为基于假设传导系数的情景敞口指数，用于分析潜在传导路径与相对影响排序，'
                '不代表实际成本变动幅度、真实股票收益率或违约概率。'
            ),
        },
    }


def run_sensitivity_analysis(
    nodes,
    edges,
    source_node='stage:lithium',
    shock_pct=20.0,
    scenario='cost_increase',
    scales=None,
):
    """对低/中/高三档假设传导权重执行敏感性分析，比较各环节敞口变化。

    参数：
        nodes (list[dict]): 图谱节点列表。
        edges (list[dict]): 图谱关系边列表。
        source_node (str): 冲击源环节节点 ID。
        shock_pct (float): 冲击幅度（百分数单位）。
        scenario (str): 情景标识。
        scales (dict[str, float] | None): 档位缩放系数映射，默认 low=0.7、medium=1.0、high=1.2。
    返回值：
        dict: 包含各档位权重缩放、入边缩放明细与环节敞口对比的字典。
    """
    scale_map = scales or {'low': 0.7, 'medium': 1.0, 'high': 1.2}
    base_dag = build_scenario_graph(nodes, edges, scenario=scenario)

    cases = {}
    for level_name, scale in scale_map.items():
        custom_weights = {}
        # 按目标节点分组缩放，确保高档缩放后每个节点的入边权重和依然严格 <= 1.0。
        for target_id in base_dag.nodes:
            preds = list(base_dag.predecessors(target_id))
            if not preds:
                continue
            raw_scaled = {base_dag[u][target_id]['edge_id']: base_dag[u][target_id]['weight'] * scale for u in preds}
            total_in = sum(raw_scaled.values())
            cap_ratio = (1.0 / total_in) if total_in > 1.0 else 1.0
            for eid, val in raw_scaled.items():
                custom_weights[eid] = _round_val(min(1.0, val * cap_ratio), 6)

        result = simulate_risk(
            nodes=nodes,
            edges=edges,
            source_node=source_node,
            shock_pct=shock_pct,
            scenario=scenario,
            weights=custom_weights,
        )
        cases[level_name] = {
            'scale': scale,
            'weights': custom_weights,
            'node_exposures': {n['node_id']: n['exposure'] for n in result['nodes']},
            'ranking': result['ranking'],
        }

    return {
        'scenario': scenario,
        'source_node': source_node,
        'shock_pct': _round_val(shock_pct),
        'cases': cases,
    }
