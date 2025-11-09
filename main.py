# -*- coding: utf-8 -*-
"""
抖音视频批量自动化上传工具 - 主程序
功能：使用Playwright自动化浏览器，批量上传视频到抖音创作者平台
支持：多账号并发上传、自动填写标题和标签、自动发布
"""

import asyncio
import os
import traceback
import json
import requests
import re
from urllib.parse import urlparse
from utils.logger import logger
from playwright.async_api import Playwright, async_playwright
from utils.config import config
import time

class DouyinUploader:
    """
    抖音视频上传器类
    负责自动化上传视频到抖音创作者平台的核心功能
    """
    def __init__(self, timeout: int, cookie_file: str, video_data: object):
        """
        初始化上传器
        :param timeout: 超时时间（秒），用于等待页面加载和操作完成
        :param cookie_file: Cookie文件路径，用于登录认证
        :param video_data: 视频数据字典，包含title(标题)、desc(描述文本)、path(视频文件名)
        """
        self.timeout = timeout * 1000  # 将超时时间转换为毫秒（Playwright使用毫秒）
        self.cookie_file = cookie_file  # Cookie文件路径
        # 用户代理字符串，模拟真实浏览器
        self.ua = {
            "web": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/123.0.0.0 Safari/537.36",
            "app": "com.ss.android.ugc.aweme/110101 Android 5.1.1",
        }
        self.video_path = config.video_path  # 从配置文件获取视频存储路径
        self.video_data = video_data  # 视频信息：标题、描述、文件名
        self.ensure_video_path_exists()  # 确保视频目录存在

    def ensure_video_path_exists(self):
        """
        确保视频存储路径存在
        如果目录不存在，则自动创建
        """
        if not os.path.exists(self.video_path):
            os.makedirs(self.video_path)

    async def init_playwright(self, p: Playwright, headless=False):
        """
        初始化Playwright浏览器实例
        :param p: Playwright实例
        :param headless: 是否无头模式（False表示显示浏览器窗口）
        :return: 浏览器实例
        """
        browser = await p.chromium.launch(
            headless=headless,  # 显示浏览器窗口，方便调试
            chromium_sandbox=False,  # 关闭沙箱模式，避免某些系统权限问题
            ignore_default_args=["--enable-automation"],  # 隐藏自动化标识，避免被检测
            channel="chrome",  # 使用系统安装的Chrome浏览器
        )
        return browser

    async def upload_video(self, p: Playwright) -> bool:
        """
        上传视频的主要流程
        1. 初始化浏览器并加载Cookie
        2. 访问上传页面
        3. 检查登录状态
        4. 上传视频文件
        5. 填写标题和标签并发布
        :param p: Playwright实例
        :return: 上传是否成功
        """
        video_title = self.video_data.get("title", "未知标题")
        # 初始化浏览器
        browser = await self.init_playwright(p)
        # 创建浏览器上下文，加载保存的Cookie以实现自动登录
        context = await browser.new_context(
            storage_state=self.cookie_file,  # 从文件加载Cookie
            user_agent=self.ua["web"]  # 设置用户代理，模拟真实浏览器
        )
        page = await context.new_page()  # 创建新页面
        # 注入反检测脚本，隐藏自动化特征
        await page.add_init_script(path="stealth.min.js")
        # 访问抖音创作者中心的上传页面
        await page.goto("https://creator.douyin.com/creator-micro/content/upload")

        # 检查登录状态：如果URL中包含creator-micro，说明已登录
        logger.info(f"正在判断账号是否登录 - 视频标题: {video_title}")
        if "/creator-micro/" not in page.url:
            logger.error(f"账号未登录，Cookie可能已过期 - 视频标题: {video_title}")
            await browser.close()
            return False

        logger.info(f"账号已登录，开始上传流程 - 视频标题: {video_title}")

        try:
            time.sleep(10)

            # 构建视频文件的完整路径
            file_path = os.path.join(self.video_path, self.video_data["path"])
            # 检查文件是否存在
            if not os.path.exists(file_path):
                logger.error(f"视频文件不存在: {file_path} - 视频标题: {video_title}")
                await browser.close()
                return False
            
            # 通过文件输入框上传视频文件
            await page.set_input_files("input[type='file']", file_path)
            logger.info(f"文件已成功上传 - 视频标题: {video_title}")

            # 进入发布流程：填写标题、标签并发布
            logger.info(f"确认发布 - 视频标题: {video_title}")
            success = await self.confirm_and_publish(page)
            if success:
                logger.info(f"✅ 上传成功 - 视频标题: {video_title}")
            else:
                logger.error(f"❌ 上传失败 - 视频标题: {video_title}")
            return success

        except Exception as e:
            logger.error(f"❌ 发布视频失败，可能网页加载失败了 - 视频标题: {video_title}, 错误: {e}")
            traceback.print_exc()  # 打印详细错误堆栈
            return False

        finally:
            # 无论成功或失败，都要关闭浏览器释放资源
            await browser.close()

    async def confirm_and_publish(self, page) -> bool:
        """
        确认并发布视频
        等待页面跳转到发布页面，然后填写信息并发布
        :param page: 页面对象
        :return: 发布是否成功
        """
        try:
            # 等待页面跳转到发布页面（上传文件后会自动跳转）
            await page.wait_for_url(
                "https://creator.douyin.com/creator-micro/content/post/video?enter_from=publish_page"
                # "https://creator.douyin.com/creator-micro/content/publish?enter_from=publish_page"
            )
            logger.info("页面跳转成功，准备输入标题和标签")
            # 填写视频标题和话题标签
            await self.input_video_title_and_tags(page)
            await page.wait_for_timeout(5000)
            # 点击发布按钮并等待发布完成
            return await self.publish_video(page)

        except Exception as e:
            logger.error(f"发布视频过程中出错: {e}")
            traceback.print_exc()
            return False

    async def input_video_title_and_tags(self, page):
        """
        输入视频标题和描述
        :param page: 页面对象
        """
        # 输入视频标题
        title_css_class = ".container-sGoJ9f"  # 标题输入框的CSS选择器
        await page.locator(f"{title_css_class} > div").click()  # 点击标题输入框
        await page.type(title_css_class, self.video_data["title"])  # 输入标题文本

        # 输入视频描述
        css_selector = ".zone-container"  # 描述输入区域的CSS选择器
        await page.locator(".ace-line > div").click()  # 点击描述输入框
        video_desc = self.video_data.get("desc", "")  # 获取描述文本
        if video_desc:
            # 直接输入完整的描述文本
            await page.type(css_selector, video_desc)
            logger.info(f"正在输入视频描述: {video_desc[:50]}...")  # 只记录前50字符

        logger.info("视频标题和描述输入完毕，准备发布")

    async def publish_video(self, page) -> bool:
        """
        点击发布按钮并检查发布结果
        通过等待页面URL跳转来判断发布是否成功
        :param page: 页面对象
        :return: 发布是否成功
        """
        try:
            # 创建一个异步任务，用于监听页面跳转（发布成功后会跳转到管理页面）
            url_wait_task = asyncio.create_task(
                page.wait_for_url(
                    "https://creator.douyin.com/creator-micro/content/manage?enter_from=publish",
                    timeout=self.timeout,  # 设置超时时间
                )
            )

            # 循环点击发布按钮，直到发布成功或超时
            max_retries = 10  # 最大重试次数
            retry_count = 0
            while retry_count < max_retries:
                try:
                    # 通过按钮角色和文本定位并点击"发布"按钮
                    await page.get_by_role("button", name="发布", exact=True).click()
                    logger.info("发布按钮点击成功，继续等待页面跳转")
                except Exception as click_error:
                    logger.warning(f"点击发布按钮失败: {click_error}")

                # 每次点击后等待2秒，避免点击过于频繁
                await page.wait_for_timeout(2000)

                # 检查页面跳转任务是否完成
                if url_wait_task.done():
                    try:
                        # 获取任务结果，如果没有异常说明跳转成功
                        url_wait_task.result()  # 检查是否有异常
                        logger.info("页面跳转成功，视频发布成功")
                        await page.wait_for_timeout(10000)
                        return True  # 发布成功
                    except Exception as url_error:
                        # 如果页面跳转失败，记录警告日志
                        logger.warning(f"页面跳转失败或未发布成功: {url_error}")
                        return False  # 发布失败
                
                retry_count += 1

            # 超过最大重试次数，返回失败
            logger.error("发布超时，超过最大重试次数")
            return False

        except Exception as e:
            logger.error(f"发布视频失败: {e}")
            return False

    async def main(self) -> bool:
        """
        上传器的主入口函数
        创建Playwright上下文并执行上传流程
        :return: 上传是否成功
        """
        async with async_playwright() as playwright:
            return await self.upload_video(playwright)


def find_files(directory, extension):
    """
    在指定目录中递归查找指定扩展名的所有文件
    :param directory: 要搜索的目录路径
    :param extension: 文件扩展名（如".json"）
    :return: 匹配的文件路径列表
    """
    path = os.path.abspath(directory)  # 获取绝对路径
    # 如果目录不存在，则创建
    if not os.path.exists(path):
        os.makedirs(path)

    # 使用列表推导式递归查找所有匹配的文件
    return [
        os.path.join(root, file)  # 构建完整文件路径
        for root, _, files in os.walk(path)  # 递归遍历目录
        for file in files  # 遍历每个文件
        if file.endswith(extension)  # 筛选指定扩展名的文件
    ]


def load_json_data(data_dir="data"):
    """
    从data目录读取JSON文件，解析视频数据
    :param data_dir: JSON文件所在目录
    :return: 视频数据列表
    """
    data_path = os.path.abspath(data_dir)
    # 如果目录不存在，则创建
    if not os.path.exists(data_path):
        os.makedirs(data_path)
        logger.warning(f"数据目录不存在，已创建: {data_path}")
        return []

    # 查找所有JSON文件
    json_files = find_files(data_dir, ".json")
    
    if not json_files:
        logger.warning(f"在 {data_dir} 目录下未找到JSON文件")
        return []

    all_video_data = []
    
    # 遍历所有JSON文件
    for json_file in json_files:
        try:
            with open(json_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                
            # 检查数据格式：支持两种格式
            # 格式1: { "output": [...] } - 新格式
            # 格式2: [ { "res": {...} } ] - 旧格式（向后兼容）
            output_list = []
            is_new_format = False
            
            if isinstance(data, dict) and "output" in data:
                # 新格式：对象中包含output字段
                output_list = data.get("output", [])
                if not isinstance(output_list, list):
                    logger.error(f"JSON文件格式错误，output字段应该是数组: {json_file}")
                    continue
                is_new_format = True
            elif isinstance(data, list):
                # 旧格式：直接是数组，需要从res中提取
                output_list = data
                is_new_format = False
            else:
                logger.error(f"JSON文件格式错误，应该是包含output字段的对象或数组格式: {json_file}")
                continue
            
            # 解析每个视频数据
            video_count = 0
            for item in output_list:
                if not isinstance(item, dict):
                    logger.warning(f"视频数据格式不正确，跳过: {json_file}")
                    continue
                
                # 根据格式类型解析数据
                if is_new_format:
                    # 新格式：直接包含des、title、url
                    title = item.get("title", "")
                    desc = item.get("des", "")
                    url = item.get("url", "")
                else:
                    # 旧格式：从res中提取
                    if "res" in item and isinstance(item["res"], dict):
                        res = item["res"]
                        title = res.get("title", "")
                        desc = res.get("des", "")
                        url = res.get("url", "")
                    else:
                        logger.warning(f"视频数据格式不正确，跳过: {json_file}")
                        continue
                
                # 检查必要字段
                if not title or not url:
                    logger.warning(f"视频数据不完整，跳过: {json_file}, title={title}, url={url}")
                    continue
                
                # 直接保存desc为字符串，不需要处理成标签
                all_video_data.append({
                    "title": title,
                    "desc": desc if desc else "",  # 直接使用des字段的原始内容
                    "url": url,
                    "source_file": json_file  # 记录来源文件，便于调试
                })
                video_count += 1
                    
            logger.info(f"从 {json_file} 读取了 {video_count} 个视频数据")
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON文件解析失败: {json_file}, 错误: {e}")
        except Exception as e:
            logger.error(f"读取JSON文件失败: {json_file}, 错误: {e}")
            traceback.print_exc()
    
    logger.info(f"总共读取了 {len(all_video_data)} 个视频数据")
    return all_video_data


def download_video(url, video_path, title):
    """
    从URL下载视频到指定目录
    :param url: 视频URL
    :param video_path: 视频存储目录
    :param title: 视频标题（用于生成文件名）
    :return: 下载后的视频文件路径，如果下载失败返回None
    """
    try:
        # 确保视频目录存在
        if not os.path.exists(video_path):
            os.makedirs(video_path)
        
        # 从URL获取文件扩展名
        parsed_url = urlparse(url)
        url_path = parsed_url.path
        # 尝试从URL中获取文件扩展名
        if "." in url_path:
            ext = os.path.splitext(url_path)[1]
            # 如果扩展名不是常见的视频格式，默认使用.mp4
            if ext not in [".mp4", ".avi", ".mov", ".mkv", ".flv", ".webm"]:
                ext = ".mp4"
        else:
            ext = ".mp4"
        
        # 生成安全的文件名（移除特殊字符）
        safe_title = re.sub(r'[<>:"/\\|?*]', '_', title)
        # 限制文件名长度
        if len(safe_title) > 100:
            safe_title = safe_title[:100]
        
        filename = f"{safe_title}{ext}"
        file_path = os.path.join(video_path, filename)
        
        # 如果文件已存在，跳过下载
        if os.path.exists(file_path):
            logger.info(f"视频文件已存在，跳过下载: {filename} - 标题: {title}")
            return file_path
        
        logger.info(f"开始下载视频: {url} - 标题: {title}")
        
        # 下载视频
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
        }
        response = requests.get(url, headers=headers, stream=True, timeout=300)
        response.raise_for_status()
        
        # 保存视频文件
        with open(file_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
        
        logger.info(f"视频下载成功: {filename} - 标题: {title}")
        return file_path
        
    except Exception as e:
        logger.error(f"下载视频失败: {url} - 标题: {title}, 错误: {e}")
        traceback.print_exc()
        return None


async def run(video_data):
    """
    运行上传任务
    为每个Cookie文件（账号）创建一个上传任务
    :param video_data: 视频数据字典，包含title、desc、path
    :return: 上传是否成功
    """
    video_title = video_data.get("title", "未知标题")
    # 查找cookie目录下所有的JSON文件（每个文件代表一个账号）
    cookie_files = find_files("cookie", ".json")

    if not cookie_files:
        logger.error(f"未找到Cookie文件 - 视频标题: {video_title}")
        return False

    # 遍历所有Cookie文件，为每个账号执行上传
    for index, cookie_file in enumerate(cookie_files, start=1):
        logger.info(f"正在使用账号[{index}]发布作品 - 视频标题: {video_title}")
        # 创建上传器实例，超时时间60秒
        uploader = DouyinUploader(60, cookie_file, video_data)
        # 执行上传流程
        success = await uploader.main()
        if success:
            logger.info(f"✅ 账号[{index}]上传成功 - 视频标题: {video_title}")
            return True
        else:
            logger.error(f"❌ 账号[{index}]上传失败 - 视频标题: {video_title}")
    
    return False


async def main():
    """
    主函数
    从data目录读取JSON文件，下载视频，然后上传到抖音
    """
    # 从data目录读取JSON文件
    video_data_list = load_json_data("data")
    
    if not video_data_list:
        logger.error("未读取到任何视频数据，请检查data目录下的JSON文件")
        return
    
    logger.info(f"开始处理 {len(video_data_list)} 个视频")
    
    # 记录上传结果
    success_list = []
    failed_list = []
    
    # 处理每个视频
    for video_data in video_data_list:
        title = video_data.get("title", "未知标题")
        url = video_data.get("url", "")
        
        logger.info(f"开始处理视频: {title}")
        
        # 下载视频
        video_path_dir = config.video_path
        downloaded_path = download_video(url, video_path_dir, title)
        
        if not downloaded_path:
            logger.error(f"❌ 视频下载失败，跳过上传 - 标题: {title}")
            failed_list.append(title)
            continue
        
        # 获取文件名（不包含路径）
        filename = os.path.basename(downloaded_path)
        
        # 准备上传数据
        upload_data = {
            "title": title,
            "desc": video_data.get("desc", ""),  # desc现在是字符串，不是列表
            "path": filename
        }
        
        # 执行上传
        logger.info(f"开始上传视频: {title}")
        success = await run(upload_data)
        
        if success:
            logger.info(f"✅ 视频上传成功 - 标题: {title}")
            success_list.append(title)
        else:
            logger.error(f"❌ 视频上传失败 - 标题: {title}")
            failed_list.append(title)
    
    # 输出最终统计结果
    logger.info("=" * 50)
    logger.info("上传任务完成统计")
    logger.info("=" * 50)
    logger.info(f"总共处理视频数: {len(video_data_list)}")
    logger.info(f"✅ 上传成功: {len(success_list)} 个")
    if success_list:
        logger.info("成功列表:")
        for title in success_list:
            logger.info(f"  - {title}")
    
    logger.info(f"❌ 上传失败: {len(failed_list)} 个")
    if failed_list:
        logger.error("失败列表:")
        for title in failed_list:
            logger.error(f"  - {title}")
    logger.info("=" * 50)


if __name__ == "__main__":
    """
    程序入口
    当直接运行此脚本时，执行主函数
    """
    # 运行主异步函数
    asyncio.run(main())
