"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：数据库初始化
负责人：待填写
学号：待填写
模块功能：在已有数据库中执行成员 B 表初始化 SQL。
对应实验：实验二
"""
from pathlib import Path
from data_service.database import connect


def main():
    """读取 schema 并执行；无需参数，失败时回滚并抛出异常。"""
    sql = (Path(__file__).resolve().parents[1] / 'data_service' / 'schema.sql').read_text(encoding='utf-8-sig')
    connection = connect()
    try:
        with connection.cursor() as cursor:
            for statement in sql.split(';'):
                if statement.strip():
                    cursor.execute(statement)
            # 旧版本已有表时只补充成员 B 字段，不删除或改写已有数据。
            cursor.execute('SHOW COLUMNS FROM financials')
            existing = {row['Field'] for row in cursor.fetchall()}
            for name, kind in {'available_from': 'DATE', 'debt_ratio': 'DECIMAL(16,8)', 'gross_margin': 'DECIMAL(16,8)', 'net_profit_growth': 'DECIMAL(16,8)'}.items():
                if name not in existing:
                    cursor.execute(f'ALTER TABLE financials ADD COLUMN `{name}` {kind}')
        connection.commit()
        print('数据库表初始化完成')
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == '__main__':
    main()
