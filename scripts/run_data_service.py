"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：独立调试入口
负责人：待填写
学号：待填写
模块功能：独立启动成员 B Blueprint，不替代成员 A 的应用工厂。
对应实验：实验一、实验二
"""
import os
import sys
from flask import Flask
from data_service.routes import bp


def main():
    """按环境变量选择数据源并启动本地调试服务；不接收参数。"""
    app = Flask(__name__)
    app.config['DATA_DIR'] = os.environ.get('DATA_DIR', 'data/sample')
    if os.environ.get('DATA_MODE') == 'mysql':
        if '--prompt-mysql-password' in sys.argv:
            import getpass
            os.environ['MYSQL_USER'] = input('MySQL 用户名 [root]: ').strip() or 'root'
            os.environ['MYSQL_PASSWORD'] = getpass.getpass('MySQL 密码（输入时不显示）: ')
        from data_service.database import MySQLRepository
        app.config['DATA_REPOSITORY'] = MySQLRepository()
    app.register_blueprint(bp)
    app.run(host='127.0.0.1', port=5000)


if __name__ == '__main__':
    main()
