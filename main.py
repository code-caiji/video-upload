# -*- coding: utf-8 -*-
"""
抖音视频批量自动化上传工具 - 主程序
功能：使用Playwright自动化浏览器，批量上传视频到抖音创作者平台
支持：多账号并发上传、自动填写标题和标签、自动发布
"""

import asyncio
import os
import traceback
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
        :param video_data: 视频数据字典，包含title(标题)、desc(标签列表)、path(视频文件名)
        """
        self.timeout = timeout * 1000  # 将超时时间转换为毫秒（Playwright使用毫秒）
        self.cookie_file = cookie_file  # Cookie文件路径
        # 用户代理字符串，模拟真实浏览器
        self.ua = {
            "web": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/123.0.0.0 Safari/537.36",
            "app": "com.ss.android.ugc.aweme/110101 Android 5.1.1",
        }
        self.video_path = config.video_path  # 从配置文件获取视频存储路径
        self.video_data = video_data  # 视频信息：标题、标签、文件名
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

    async def upload_video(self, p: Playwright) -> None:
        """
        上传视频的主要流程
        1. 初始化浏览器并加载Cookie
        2. 访问上传页面
        3. 检查登录状态
        4. 上传视频文件
        5. 填写标题和标签并发布
        :param p: Playwright实例
        """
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
        logger.info("正在判断账号是否登录")
        if "/creator-micro/" not in page.url:
            logger.info("账号未登录，Cookie可能已过期")
            return

        logger.info("账号已登录，开始上传流程")

        try:
            time.sleep(10)

            # 构建视频文件的完整路径
            file_path = os.path.join(self.video_path, self.video_data["path"])
            # 通过文件输入框上传视频文件
            await page.set_input_files("input[type='file']", file_path)
            logger.info("文件已成功上传")

            # 进入发布流程：填写标题、标签并发布
            logger.info("确认发布")
            await self.confirm_and_publish(page)

        except Exception as e:
            logger.error(f"发布视频失败，可能网页加载失败了: {e}")
            traceback.print_exc()  # 打印详细错误堆栈

        finally:
            # 无论成功或失败，都要关闭浏览器释放资源
            await browser.close()

    async def confirm_and_publish(self, page):
        """
        确认并发布视频
        等待页面跳转到发布页面，然后填写信息并发布
        :param page: 页面对象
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
            await self.publish_video(page)

        except Exception as e:
            logger.error(f"发布视频过程中出错: {e}")
            traceback.print_exc()

    async def input_video_title_and_tags(self, page):
        """
        输入视频标题和话题标签
        :param page: 页面对象
        """
        # 输入视频标题
        title_css_class = ".container-sGoJ9f"  # 标题输入框的CSS选择器
        await page.locator(f"{title_css_class} > div").click()  # 点击标题输入框
        await page.type(title_css_class, self.video_data["title"])  # 输入标题文本

        # 输入话题标签
        css_selector = ".zone-container"  # 标签输入区域的CSS选择器
        await page.locator(".ace-line > div").click()  # 点击标签输入框
        video_desc_tag = self.video_data["desc"]  # 获取标签列表
        # 逐个输入标签，每个标签后按空格键确认
        for tag in video_desc_tag:
            await page.type(css_selector, tag)  # 输入标签文本
            await page.press(css_selector, "Space")  # 按空格键确认标签
            logger.info(f"正在添加话题: {tag}")

        logger.info("视频标题和标签输入完毕，准备发布")

    async def publish_video(self, page):
        """
        点击发布按钮并检查发布结果
        通过等待页面URL跳转来判断发布是否成功
        :param page: 页面对象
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
            while True:
                # 通过按钮角色和文本定位并点击"发布"按钮
                await page.get_by_role("button", name="发布", exact=True).click()
                logger.info("发布按钮点击成功，继续等待页面跳转")

                # 每次点击后等待2秒，避免点击过于频繁
                await page.wait_for_timeout(2000)

                # 检查页面跳转任务是否完成
                if url_wait_task.done():
                    try:
                        # 获取任务结果，如果没有异常说明跳转成功
                        url_wait_task.result()  # 检查是否有异常
                        logger.info("页面跳转成功，视频发布成功")
                        await page.wait_for_timeout(10000)
                        break  # 发布成功，退出循环
                    except Exception as url_error:
                        # 如果页面跳转失败，记录警告日志
                        logger.warning(f"页面跳转失败或未发布成功: {url_error}")
                        break  # 退出循环，不再重试

        except Exception as e:
            logger.error(f"发布视频失败: {e}")

    async def main(self):
        """
        上传器的主入口函数
        创建Playwright上下文并执行上传流程
        """
        async with async_playwright() as playwright:
            await self.upload_video(playwright)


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


async def run(video_data):
    """
    运行上传任务
    为每个Cookie文件（账号）创建一个上传任务
    :param video_data: 视频数据字典，包含title、desc、path
    """
    # 查找cookie目录下所有的JSON文件（每个文件代表一个账号）
    cookie_files = find_files("cookie", ".json")

    # 遍历所有Cookie文件，为每个账号执行上传
    for index, cookie_file in enumerate(cookie_files, start=1):
        logger.info(f"正在使用账号[{index}]发布作品")
        # 创建上传器实例，超时时间60秒
        uploader = DouyinUploader(60, cookie_file, video_data)
        # 执行上传流程
        await uploader.main()


async def main():
    """
    主函数
    配置要上传的视频列表，并发执行所有上传任务
    """
    # 配置要上传的视频列表
    # 每个视频包含：title(标题)、desc(话题标签列表)、path(视频文件名，需放在video目录下)
    video_data_list = [
        {
            "title": "程序员的rap",  # 视频标题
            "desc": ["程序员rap", "#程序员"],  # 话题标签列表
            "path": "程序员的rap.mp4",  # 视频文件名（需放在video目录下）
        },
    ]

    # 为每个视频创建上传任务，使用列表推导式
    tasks = [run(video_data) for video_data in video_data_list]

    # 使用asyncio.gather并发执行所有任务，提高上传效率
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    """
    程序入口
    当直接运行此脚本时，执行主函数
    """
    # 运行主异步函数
    asyncio.run(main())
