# -*- coding: utf-8 -*-
"""
配置管理模块
使用Pydantic进行配置管理，提供类型验证和默认值
"""

from pydantic import BaseModel
import os


class Config(BaseModel):
    """
    项目配置类
    使用Pydantic BaseModel提供配置管理和类型验证
    """
    # 项目根目录的绝对路径
    _path: str = os.path.abspath("")

    # 视频文件存储路径（默认在项目根目录下的video文件夹）
    video_path: str = os.path.join(_path, "video")


# 创建全局配置实例，供其他模块导入使用
config = Config()
