"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：本机 MySQL 一键初始化与验证
负责人：待填写
学号：待填写
模块功能：交互式读取密码，在进程内初始化数据库、导入快照并验证幂等性。
对应实验：实验二
"""
import getpass
import json
import os
from pathlib import Path
import pymysql
from data_service.repository import FileRepository
from data_service.database import connect, batch_upsert, MySQLRepository


def main():
    """交互式输入本机账号密码；创建数据库及表，导入样本并输出真实计数。"""
    user = os.environ.get('MYSQL_USER') or input('MySQL 用户名 [root]: ').strip() or 'root'
    password = os.environ.get('MYSQL_PASSWORD') or getpass.getpass('MySQL 密码（输入时不显示）: ')
    os.environ['MYSQL_USER'] = user
    os.environ['MYSQL_PASSWORD'] = password
    os.environ.setdefault('MYSQL_DATABASE', 'finripple')
    dbname = os.environ['MYSQL_DATABASE']
    if not dbname.replace('_', '').isalnum() or not dbname.isascii():
        raise ValueError('数据库名只能使用 ASCII 字母、数字和下划线')
    # 仅在服务器上创建指定数据库，不修改其他数据库或账号。
    connection = pymysql.connect(host=os.environ.get('MYSQL_HOST', '127.0.0.1'), port=int(os.environ.get('MYSQL_PORT', '3306')), user=user, password=password, connect_timeout=5, charset='utf8mb4')
    try:
        with connection.cursor() as cursor:
            cursor.execute(f'CREATE DATABASE IF NOT EXISTS `{dbname}` CHARACTER SET utf8mb4')
        connection.commit()
    finally:
        connection.close()
    from scripts.init_db import main as init_db
    init_db()
    repository = FileRepository('data/sample')
    connection = connect()
    counts = {}
    try:
        for table in ('companies', 'stock_prices', 'financials', 'news', 'news_companies', 'documents'):
            rows = repository._load(table)
            if table == 'financials':
                rows = [r for r in rows + repository._load('financials_quarterly') if r.get('disclosure_date')]
            batch_upsert(connection, table, rows)
            with connection.cursor() as cursor:
                cursor.execute(f'SELECT COUNT(*) AS n FROM `{table}`')
                before = cursor.fetchone()['n']
            batch_upsert(connection, table, rows)
            with connection.cursor() as cursor:
                cursor.execute(f'SELECT COUNT(*) AS n FROM `{table}`')
                after = cursor.fetchone()['n']
            counts[table] = {'input_rows': len(rows), 'count_after_first': before, 'count_after_second': after}
            if before != after:
                raise AssertionError(table + ' 重复写入后数量变化')
    finally:
        connection.close()
    sample = MySQLRepository().get_stock_prices(['300750.SZ'], '2025-01-02', '2025-01-10')
    result = {'tables': counts, 'sample_query_rows': len(sample)}
    Path('data/runtime').mkdir(parents=True, exist_ok=True)
    Path('data/runtime/mysql_validation.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
