"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：文件导入 MySQL
负责人：待填写
学号：待填写
模块功能：按外键顺序导入本地标准文件。
对应实验：实验二
"""
import sys
from data_service.repository import FileRepository
from data_service.database import connect, batch_upsert, upsert_payloads


def main():
    """从命令行读取样本目录，按表顺序批量写入；无返回值。"""
    repo = FileRepository(sys.argv[1] if len(sys.argv) > 1 else 'data/sample')
    connection = connect()
    try:
        for table in ('companies', 'stock_prices', 'financials', 'news', 'news_companies', 'documents'):
            rows = repo._load(table)
            if table == 'financials':
                rows += [r for r in repo._load('financials_quarterly') if r.get('disclosure_date')]
            print(table, batch_upsert(connection, table, rows))
        for table in ('graph_nodes', 'relations', 'events'):
            print(table, upsert_payloads(connection, table, repo._load(table)))
    finally:
        connection.close()


if __name__ == '__main__':
    main()
