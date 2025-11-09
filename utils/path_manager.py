# -*- coding: utf-8 -*-
"""
路径管理模块
统一管理项目中的各种路径，避免硬编码路径
"""

import os


class PathManager:
    """
    路径管理类
    提供项目相关的各种路径常量
    """
    # 获取项目根目录的绝对路径
    # os.path.dirname(__file__) 获取当前文件所在目录（utils目录）
    # 再执行一次dirname获取上一级目录（项目根目录）
    # replace("\\", "/") 将Windows路径分隔符统一为"/"
    ROOT_OATH = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace(
        "\\", "/"
    )

    # 项目名称（从根路径中提取最后一个目录名）
    PROJECT_NAME = ROOT_OATH.split("/")[-1]

    # 日志文件存储路径
    LOG_PATH = ROOT_OATH + "/logs/"

    # 模型文件存储路径（预留，当前项目未使用）
    MODEL_PATH = ROOT_OATH + "/model/"
