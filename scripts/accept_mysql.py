"""
项目名称：FinRipple——产业链金融风险传导分析及预测系统
模块名称：最终数据库验收
负责人：待填写
学号：待填写
模块功能：一次提示并执行初始化、重复导入与查询验证。
对应实验：实验二
"""
import os
from scripts import setup_mysql, validate_mysql


def main():
    """复用当前进程凭据执行验收，通过后清理进程内密码副本。"""
    try:
        setup_mysql.main()
        validate_mysql.main()
    finally:
        # 当前进程持有凭据，子脚本之间复用，不输出明文。
        os.environ.pop('MYSQL_PASSWORD', None)


if __name__ == '__main__':
    main()
