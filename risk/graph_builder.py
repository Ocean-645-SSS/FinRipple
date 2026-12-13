"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：产业链知识图谱构建与校验模块
负责人：TODO（成员A姓名）
学号：TODO（成员A学号）
模块功能：基于 NetworkX 构建新能源汽车产业链有向图，完成节点、边、权重、入边和及无环性校验。
对应实验：实验一、实验二
"""
import copy
import math
import networkx as nx

REQUIRED_NODE_FIELDS = ('node_id', 'label', 'node_type', 'stage_id')
REQUIRED_EDGE_FIELDS = ('edge_id', 'source', 'target', 'relation_type', 'weight', 'weight_type', 'direction')
VALID_NODE_TYPES = {'stage', 'company'}
VALID_WEIGHT_TYPES = {'assumed', 'estimated'}
VALID_DIRECTIONS = {-1, 1}
MEMBERSHIP_RELATION_TYPE = 'belongs_to'

# 情景名称到传播边类型的映射，确保正向传导与逆向需求传导子图相互独立不成环。
SCENARIO_RELATION_MAP = {
    'cost_increase': 'cost_dependency',
    'supply_shortage': 'supply_dependency',
    'demand_drop': 'demand_dependency',
}


class GraphValidationError(ValueError):
    """图谱结构、权重或拓扑约束校验失败时抛出的业务异常。"""


def _is_valid_number(value):
    """判断数值是否为有限实数（排除 bool、NaN 与 Infinity）。

    参数：
        value: 待检测的值。
    返回值：
        bool: 合法有限数值返回 True，否则返回 False。
    """
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def validate_graph_data(nodes, edges):
    """校验图谱节点列表与关系边列表是否符合公共数据契约。

    参数：
        nodes (list[dict]): 节点字典列表。
        edges (list[dict]): 关系边字典列表。
    返回值：
        tuple[dict, list[dict]]: (按 node_id 索引的节点字典副本, 校验后的边字典副本列表)。
    """
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise GraphValidationError('图谱 nodes 与 edges 必须为列表')

    node_map = {}
    for item in nodes:
        if not isinstance(item, dict):
            raise GraphValidationError('节点记录必须为字典')
        for field in REQUIRED_NODE_FIELDS:
            if not item.get(field):
                raise GraphValidationError(f'节点缺少必需字段: {field}')
        node_id = str(item['node_id'])
        if node_id in node_map:
            raise GraphValidationError(f'存在重复节点 ID: {node_id}')
        if item['node_type'] not in VALID_NODE_TYPES:
            raise GraphValidationError(f'节点 {node_id} 的 node_type 非法: {item["node_type"]}')
        node_map[node_id] = copy.deepcopy(item)

    edge_ids = set()
    validated_edges = []
    for item in edges:
        if not isinstance(item, dict):
            raise GraphValidationError('关系边记录必须为字典')
        for field in REQUIRED_EDGE_FIELDS:
            if field not in item or item[field] is None or item[field] == '':
                raise GraphValidationError(f'关系边缺少必需字段: {field}')
        edge_id = str(item['edge_id'])
        if edge_id in edge_ids:
            raise GraphValidationError(f'存在重复边 ID: {edge_id}')
        edge_ids.add(edge_id)

        source, target = str(item['source']), str(item['target'])
        if source not in node_map or target not in node_map:
            raise GraphValidationError(f'关系边 {edge_id} 引用了不存在的节点: {source} -> {target}')
        if source == target:
            raise GraphValidationError(f'关系边 {edge_id} 存在自环: {source}')

        weight = item['weight']
        if not _is_valid_number(weight) or not (0.0 <= float(weight) <= 1.0):
            raise GraphValidationError(f'关系边 {edge_id} 权重必须在 [0, 1] 范围内，当前为: {weight}')
        if item['weight_type'] not in VALID_WEIGHT_TYPES:
            raise GraphValidationError(f'关系边 {edge_id} 的 weight_type 非法: {item["weight_type"]}')
        direction = item['direction']
        if isinstance(direction, bool) or direction not in VALID_DIRECTIONS:
            raise GraphValidationError(f'关系边 {edge_id} 的 direction 必须为 +1 或 -1，当前为: {direction}')

        edge_copy = copy.deepcopy(item)
        edge_copy['weight'] = float(weight)
        edge_copy['direction'] = int(direction)
        validated_edges.append(edge_copy)

    return node_map, validated_edges


def build_full_graph(nodes, edges):
    """构建包含所有环节节点、企业节点与关系边的 NetworkX MultiDiGraph（用于展示与查询）。

    参数：
        nodes (list[dict]): 节点列表。
        edges (list[dict]): 边列表。
    返回值：
        nx.MultiDiGraph: 校验通过的完整产业链知识图谱对象。
    """
    node_map, validated_edges = validate_graph_data(nodes, edges)
    graph = nx.MultiDiGraph()
    for node_id, attrs in node_map.items():
        graph.add_node(node_id, **attrs)
    for edge in validated_edges:
        graph.add_edge(edge['source'], edge['target'], key=edge['edge_id'], **edge)
    return graph


def build_scenario_graph(nodes, edges, scenario, weight_overrides=None):
    """按指定风险情景抽取无环有向传播子图（DiGraph），并校验无环与入边权重和 <= 1。

    参数：
        nodes (list[dict]): 节点列表。
        edges (list[dict]): 边列表。
        scenario (str): 情景标识（cost_increase / supply_shortage / demand_drop）。
        weight_overrides (dict | None): 可选的边权重临时覆盖映射（键为 edge_id 或 "source->target"）。
    返回值：
        nx.DiGraph: 仅包含该情景传播边的无环有向图（不修改原始输入数据）。
    """
    if scenario not in SCENARIO_RELATION_MAP:
        raise GraphValidationError(
            f'不支持的情景类型: {scenario}，可选: {", ".join(sorted(SCENARIO_RELATION_MAP))}'
        )
    target_relation = SCENARIO_RELATION_MAP[scenario]
    node_map, validated_edges = validate_graph_data(nodes, edges)

    overrides = {}
    if weight_overrides is not None:
        if not isinstance(weight_overrides, dict):
            raise GraphValidationError('weights 参数必须为字典对象')
        for key, value in weight_overrides.items():
            if not _is_valid_number(value) or not (0.0 <= float(value) <= 1.0):
                raise GraphValidationError(f'自定义权重 {key} 必须在 [0, 1] 范围内，当前为: {value}')
            overrides[str(key)] = float(value)

    dag = nx.DiGraph()
    for node_id, attrs in node_map.items():
        # 传播计算仅在环节节点之间进行，企业节点通过归属关系映射，不直接参与传播边计算。
        if attrs['node_type'] == 'stage':
            dag.add_node(node_id, **attrs)

    scenario_edges = []
    used_override_keys = set()
    for edge in validated_edges:
        if edge['relation_type'] == MEMBERSHIP_RELATION_TYPE:
            continue
        if edge['relation_type'] != target_relation:
            continue
        source, target = edge['source'], edge['target']
        if source not in dag or target not in dag:
            raise GraphValidationError(f'传播边 {edge["edge_id"]} 的端点必须为产业环节节点')
        if dag.has_edge(source, target):
            raise GraphValidationError(f'情景 {scenario} 中存在重复平行边: {source} -> {target}')

        edge_attrs = copy.deepcopy(edge)
        pair_key = f'{source}->{target}'
        if edge['edge_id'] in overrides:
            edge_attrs['weight'] = overrides[edge['edge_id']]
            edge_attrs['weight_overridden'] = True
            used_override_keys.add(edge['edge_id'])
        elif pair_key in overrides:
            edge_attrs['weight'] = overrides[pair_key]
            edge_attrs['weight_overridden'] = True
            used_override_keys.add(pair_key)
        else:
            edge_attrs['weight_overridden'] = False

        dag.add_edge(source, target, **edge_attrs)
        scenario_edges.append(edge_attrs)

    # 校验用户传入的自定义权重键是否均对应当前情景的有效传播边，避免静默忽略拼写错误。
    unknown_keys = set(overrides.keys()) - used_override_keys
    if unknown_keys:
        raise GraphValidationError(f'自定义权重包含当前情景不存在的边标识: {", ".join(sorted(unknown_keys))}')

    # 强制无环检查：防止双向边混入导致无限循环传播。
    if not nx.is_directed_acyclic_graph(dag):
        raise GraphValidationError(f'情景 {scenario} 的传播子图存在环路，拒绝执行传播计算')

    # 强制入边权重和 <= 1 约束（允许浮点舍入误差 1e-9）。
    for node_id in dag.nodes:
        in_weight_sum = sum(dag[u][node_id]['weight'] for u in dag.predecessors(node_id))
        if in_weight_sum > 1.0 + 1e-9:
            raise GraphValidationError(
                f'节点 {node_id} 在情景 {scenario} 下的入边权重和为 {in_weight_sum:.4f}，超过上限 1.0'
            )

    return dag


def get_stage_companies(nodes):
    """提取每个产业环节下已确认归属的上市企业列表。

    参数：
        nodes (list[dict]): 图谱节点列表。
    返回值：
        dict[str, list[dict]]: 以 "stage:<stage_id>" 为键、企业节点字典列表为值的映射。
    """
    mapping = {}
    for node in nodes:
        if node.get('node_type') == 'company':
            stage_node_id = f'stage:{node["stage_id"]}'
            mapping.setdefault(stage_node_id, []).append(copy.deepcopy(node))
    return mapping


def load_graph_from_repository(repo):
    """通过成员 B 提供的 Repository 统一读取图谱节点与关系。

    参数：
        repo: 实现 get_graph() 方法的 FileRepository 或 MySQLRepository 实例。
    返回值：
        dict: 包含 'nodes' 与 'edges' 的字典。
    """
    graph_data = repo.get_graph()
    return {
        'nodes': graph_data.get('nodes', []),
        'edges': graph_data.get('edges', []),
    }
