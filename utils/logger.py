# -*- coding: utf-8 -*-
"""
日志管理模块
配置日志系统，支持同时输出到控制台和文件
文件日志按天轮转，自动保留30天的历史记录
"""

import os
import logging
from logging import handlers
import logging.config
from utils.path_manager import PathManager

# 日志文件头部信息
MSG = """
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""


# 构建日志文件路径：logs目录 + 项目名 + .log
logs_path = PathManager.LOG_PATH + PathManager.PROJECT_NAME + ".log"

# 如果logs目录不存在，则创建
if os.path.exists(PathManager.LOG_PATH) is False:
    os.mkdir(PathManager.LOG_PATH)

# 如果日志文件不存在，则创建并写入头部信息
if os.path.exists(logs_path) is False:
    file = open(logs_path, "w")
    file.write(MSG)

# 获取根日志记录器
logger = logging.getLogger()
# 设置日志级别为INFO（记录INFO及以上级别的日志）
logger.setLevel(logging.INFO)

# 创建按时间轮转的文件处理器
# when="MIDNIGHT"：每天午夜轮转
# backupCount=30：保留30天的历史日志文件
# encoding="utf-8"：使用UTF-8编码，支持中文
th = handlers.TimedRotatingFileHandler(
    filename=logs_path, when="MIDNIGHT", backupCount=30, encoding="utf-8"
)

# 创建控制台处理器（输出到终端）
ch = logging.StreamHandler()

# 设置控制台处理器的日志级别
ch.setLevel(logging.INFO)

# 定义日志格式
# %(asctime)s：时间戳
# %(levelname)s：日志级别
# %(filename)s：文件名
# %(funcName)s：函数名
# [line:%(lineno)d]：行号
# %(message)s：日志消息
formatter_fh = logging.Formatter(
    "%(asctime)s - %(levelname)s - %(filename)s - %(funcName)s[line:%(lineno)d] - %(message)s"
)

# 为两个处理器设置格式
ch.setFormatter(formatter_fh)
th.setFormatter(formatter_fh)

# 将处理器添加到日志记录器
logger.addHandler(ch)  # 控制台输出
logger.addHandler(th)  # 文件输出


# 测试代码：如果直接运行此模块，输出测试日志
if __name__ == "__main__":
    logger.info("hello logger")
