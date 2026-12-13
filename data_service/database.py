"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：MySQL 存取
负责人：待填写
学号：待填写
模块功能：使用环境变量连接 MySQL，参数化批量写入及条件查询。
对应实验：实验二
"""
import os
import json
from datetime import date, datetime
from decimal import Decimal
import pymysql

TABLES = {
    'companies': ('stock_code', 'company_name', 'stage_id', 'source_url'),
    'stock_prices': ('stock_code', 'trade_date', 'adjust_type', 'open', 'high', 'low', 'close', 'volume', 'amount', 'turnover', 'change_pct', 'source_url'),
    'financials': ('stock_code', 'period_end', 'disclosure_date', 'available_from', 'revenue', 'net_profit', 'assets', 'liabilities', 'operating_cash_flow', 'debt_ratio', 'gross_margin', 'net_profit_growth', 'source_url'),
    'news': ('news_id', 'title', 'content', 'published_at', 'source_url', 'fetched_at', 'content_hash', 'source'),
    'news_companies': ('news_id', 'stock_code'),
    'documents': ('doc_id', 'stock_code', 'title', 'published_at', 'source_url', 'local_path', 'extracted_text', 'pages'),
}


def connect():
    """按环境变量连接 MySQL；无参数，返回连接；错误由调用者处理。"""
    return pymysql.connect(host=os.environ.get('MYSQL_HOST', '127.0.0.1'), port=int(os.environ.get('MYSQL_PORT', '3306')),
                           user=os.environ.get('MYSQL_USER', 'root'), password=os.environ.get('MYSQL_PASSWORD', ''),
                           database=os.environ.get('MYSQL_DATABASE', 'finripple'), charset='utf8mb4',
                           connect_timeout=5, cursorclass=pymysql.cursors.DictCursor)


def batch_upsert(connection, table, records):
    """批量幂等写入白名单表；参数为连接、表名及记录，返回提交条数，失败回滚并抛异常。"""
    columns = TABLES[table]
    if not records:
        return 0
    names = ','.join('`' + c + '`' for c in columns)
    placeholders = ','.join(['%s'] * len(columns))
    updates = ','.join('`{0}`=VALUES(`{0}`)'.format(c) for c in columns)
    values = [tuple(json.dumps(row.get(c), ensure_ascii=False) if c == 'pages' and row.get(c) is not None else row.get(c) for c in columns) for row in records]
    try:
        with connection.cursor() as cursor:
            # 表名与列名来自固定白名单，所有数据均使用参数绑定。
            cursor.executemany(f'INSERT INTO `{table}` ({names}) VALUES ({placeholders}) ON DUPLICATE KEY UPDATE {updates}', values)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return len(records)


class MySQLRepository:
    """按公共契约读取 MySQL；每次查询独立连接，避免跨线程共享连接。"""
    def _query(self, sql, params=()):
        """执行参数化 SELECT；输入 SQL 和参数，返回 JSON 可序列化字典列表。"""
        connection = connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute(sql, params)
                rows = cursor.fetchall()
            for row in rows:
                for k, v in row.items():
                    if isinstance(v, (date, datetime)):
                        row[k] = v.isoformat()
                    elif isinstance(v, Decimal):
                        row[k] = float(v)
                    elif k == 'pages' and isinstance(v, str):
                        row[k] = json.loads(v)
            return rows
        finally:
            connection.close()

    def _filter(self, table, stock_codes=None, field=None, start=None, end=None):
        """按股票和时间筛选白名单表；返回字典列表。"""
        if table not in TABLES:
            raise ValueError('未知数据集')
        clauses, params = [], []
        if stock_codes:
            clauses.append('stock_code IN (' + ','.join(['%s'] * len(stock_codes)) + ')')
            params.extend(stock_codes)
        if field and start:
            clauses.append(f'`{field}` >= %s')
            params.append(start)
        if field and end:
            clauses.append(f'`{field}` <= %s')
            params.append(end)
        sql = f'SELECT * FROM `{table}`' + (' WHERE ' + ' AND '.join(clauses) if clauses else '')
        return self._query(sql, params)

    def get_companies(self):
        """返回企业列表；不接受参数。"""
        return self._filter('companies')

    def get_stock_prices(self, stock_codes=None, start_date=None, end_date=None):
        """返回指定股票及日期范围的行情列表。"""
        return self._filter('stock_prices', stock_codes, 'trade_date', start_date, end_date)

    def get_financials(self, stock_codes=None, as_of_date=None):
        """返回已在截止日披露的财务记录；缺失披露日期不入库。"""
        rows = self._filter('financials', stock_codes, 'disclosure_date', None, as_of_date)
        return [r for r in rows if not as_of_date or (r.get('available_from') and r['available_from'] <= as_of_date)]

    def get_news(self, stock_codes=None, start_date=None, end_date=None):
        """返回新闻；按关联表和包含端点的日期过滤。"""
        clauses, params = [], []
        if stock_codes:
            clauses.append('EXISTS (SELECT 1 FROM news_companies c WHERE c.news_id=n.news_id AND c.stock_code IN (' + ','.join(['%s'] * len(stock_codes)) + '))')
            params.extend(stock_codes)
        if start_date:
            clauses.append('LEFT(n.published_at,10) >= %s')
            params.append(start_date)
        if end_date:
            clauses.append('LEFT(n.published_at,10) <= %s')
            params.append(end_date)
        return self._query('SELECT n.* FROM news n' + (' WHERE ' + ' AND '.join(clauses) if clauses else ''), params)

    def get_documents(self, stock_codes=None):
        """返回企业公告和文献列表。"""
        return self._filter('documents', stock_codes)

    def get_graph(self):
        """查询 A 维护的图谱节点及关系，返回 nodes 和 edges。"""
        def decode(rows):
            """解码图谱 JSON 数据，输入查询结果并返回原始对象列表。"""
            return [json.loads(r['payload']) if isinstance(r['payload'], str) else r['payload'] for r in rows]
        return {'nodes': decode(self._query('SELECT payload FROM graph_nodes')),
                'edges': decode(self._query('SELECT payload FROM relations'))}

    def get_events(self, start_date=None, end_date=None):
        """按可选日期范围查询事件，返回 A 的原始事件字典列表。"""
        conditions, params = [], []
        if start_date:
            conditions.append('LEFT(published_at,10) >= %s')
            params.append(start_date)
        if end_date:
            conditions.append('LEFT(published_at,10) <= %s')
            params.append(end_date)
        rows = self._query('SELECT payload FROM events' + (' WHERE ' + ' AND '.join(conditions) if conditions else ''), params)
        return [json.loads(r['payload']) if isinstance(r['payload'], str) else r['payload'] for r in rows]

    def save_predictions(self, records):
        """按公共主键批量保存预测；输入预测字典列表，返回提交数，失败回滚。"""
        if not records:
            return 0
        values = [(r['run_id'], r['stock_code'], r['as_of_date'], r['model_type'], json.dumps(r, ensure_ascii=False, allow_nan=False)) for r in records]
        connection = connect()
        try:
            with connection.cursor() as cursor:
                cursor.executemany('INSERT INTO predictions (run_id,stock_code,as_of_date,model_type,payload) VALUES (%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE payload=VALUES(payload)', values)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        return len(values)


def upsert_payloads(connection, dataset, records):
    """按公共主键批量保存图谱或事件；输入连接、数据集和记录，失败回滚。"""
    definitions = {'graph_nodes': ('node_id',), 'relations': ('edge_id',), 'events': ('event_id', 'published_at')}
    columns = definitions[dataset]
    if not records:
        return 0
    fields = ','.join('`' + name + '`' for name in columns) + ',payload'
    placeholders = ','.join(['%s'] * (len(columns) + 1))
    updates = ','.join('`{0}`=VALUES(`{0}`)'.format(name) for name in columns[1:])
    updates = (updates + ',' if updates else '') + 'payload=VALUES(payload)'
    values = [tuple(row.get(name) for name in columns) + (json.dumps(row, ensure_ascii=False, allow_nan=False),) for row in records]
    try:
        with connection.cursor() as cursor:
            # 数据集名称从白名单获得，其余内容使用绑定参数。
            cursor.executemany(f'INSERT INTO `{dataset}` ({fields}) VALUES ({placeholders}) ON DUPLICATE KEY UPDATE {updates}', values)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return len(records)
