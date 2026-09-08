#!/usr/bin/env python3  # 指定使用 python3 解释器执行此脚本
from app.cli import main  # 从 app.cli 模块导入 main 入口函数

if __name__ == "__main__":  # 仅在被直接运行（非被导入）时执行
    main()  # 调用 CLI 主函数启动应用
