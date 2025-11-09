# -*- coding: utf-8 -*-
"""
抖音Cookie获取工具
功能：自动化登录抖音创作者中心并保存Cookie，供后续上传视频使用
使用方法：运行脚本后输入手机号，手动完成登录验证，程序会自动保存Cookie
@Time    : 2024/1/10 22:11
@Author  : superhero
@Email   : 838210720@qq.com
@File    : get_cookie.py
@IDE: PyCharm
"""

import asyncio
import os
import time
from playwright.async_api import Playwright, async_playwright


class creator_douyin():
    """
    抖音创作者中心Cookie获取类
    通过自动化浏览器登录抖音，并保存登录凭证（Cookie）
    """
    def __init__(self, phone, timeout: int):
        """
        初始化Cookie获取器
        :param phone: 手机号码（11位数字）
        :param timeout: 等待登录的超时时间，单位：秒
        """
        self.timeout = timeout * 1000  # 转换为毫秒（Playwright使用毫秒）
        self.phone = phone  # 手机号
        self.path = os.path.abspath('')  # 获取当前脚本所在目录的绝对路径
        # Cookie文件名格式：cookie_手机号.json
        self.desc = "cookie_%s.json" % phone

        # 如果cookie目录不存在，则创建
        if not os.path.exists(os.path.join(self.path, "cookie")):
            os.makedirs(os.path.join(self.path, "cookie"))

    async def __cookie(self, playwright: Playwright) -> None:
        """
        获取Cookie的核心方法（私有方法）
        自动化打开浏览器，访问登录页面，等待用户手动完成登录验证，然后保存Cookie
        :param playwright: Playwright实例
        """
        # 启动Chrome浏览器（非无头模式，显示窗口）
        browser = await playwright.chromium.launch(channel="chrome", headless=False)

        # 创建浏览器上下文
        context = await browser.new_context()

        # 创建新页面
        page = await context.new_page()

        # 注入JavaScript代码，隐藏webdriver特征，避免被网站检测为自动化工具
        await page.add_init_script("Object.defineProperties(navigator, {webdriver:{get:()=>false}});")

        # 访问抖音创作者中心首页
        await page.goto("https://creator.douyin.com/", wait_until="networkidle")
        
        # 等待页面加载完成
        await page.wait_for_timeout(2000)

        # 尝试点击同意协议按钮（通过CSS选择器定位）
        # 如果协议按钮不存在，可能是已经同意过或者页面结构变化
        agreement_clicked = False
        # 尝试多种选择器定位协议按钮
        agreement_selectors = [
            ".agreement-FCwv7r > img:nth-child(1)",  # 原始选择器
            ".agreement-FCwv7r",  # 备用选择器1
            "text=同意",  # 通过文本定位
            "text=接受",  # 通过文本定位
        ]
        
        for selector in agreement_selectors:
            try:
                # 等待协议按钮出现并可见，最多等待5秒
                agreement_button = page.locator(selector).first
                await agreement_button.wait_for(state="visible", timeout=5000)
                await agreement_button.click()
                print(f"已点击同意协议按钮（使用选择器: {selector}）")
                agreement_clicked = True
                await page.wait_for_timeout(1000)  # 等待页面响应
                break  # 成功点击后退出循环
            except Exception as e:
                # 继续尝试下一个选择器
                continue
        
        if not agreement_clicked:
            # 如果所有选择器都失败，可能是已经同意过，继续执行
            print("未找到协议按钮（可能已同意或页面已变化），继续执行登录流程...")

        # 等待手机号输入框出现并填入手机号
        # 睡眠60秒，等待页面完全加载或用户手动操作
        print("等待60秒，确保页面完全加载...")
        time.sleep(60)  # 睡眠60秒
        


        try:
            # 等待页面跳转到首页（登录成功后会跳转到home页面）
            # 这里会等待用户手动完成验证码等登录步骤
            await page.wait_for_url("https://creator.douyin.com/creator-micro/home", timeout=self.timeout)
            
            # 获取所有Cookie
            cookies = await context.cookies()
            # 将Cookie转换为字符串格式（用于检查）
            cookie_txt = ''
            for i in cookies:
                cookie_txt += i.get('name') + '=' + i.get('value') + '; '
            
            try:
                # 检查Cookie中是否包含sessionid（登录成功的标志）
                cookie_txt.index("sessionid")
                print(self.phone + " ——> 登录成功")
                
                # 保存Cookie到JSON文件（Playwright的storage_state格式）
                # 这种方式保存的Cookie可以在后续使用时直接加载
                await context.storage_state(path=os.path.join(self.path, "cookie", self.desc))
                
                # 以下代码是保存为TXT格式的示例（已注释）
                # with open(os.path.join(self.path, "cookie", self.phone + ".txt"), mode="w") as f:
                #     f.write(cookie_txt)
            except ValueError:
                # 如果Cookie中没有sessionid，说明登录失败
                print(self.phone + " ——> 登录失败，本次操作不保存cookie")
        except Exception as e:
            # 如果等待超时或其他异常，说明登录失败
            print(self.phone + " ——> 登录失败，本次操作不保存cookie", e)
        finally:
            # 无论成功或失败，都要关闭页面、上下文和浏览器，释放资源
            await page.close()
            await context.close()
            await browser.close()

    async def main(self):
        """
        主入口方法
        创建Playwright上下文并执行Cookie获取流程
        """
        async with async_playwright() as playwright:
            await self.__cookie(playwright)


def main():
    """
    主函数
    循环接收用户输入的手机号，为每个手机号获取Cookie
    输入"exit"可退出程序
    """
    while True:
        # 提示用户输入手机号
        phone = input('请输入手机号码\n输入"exit"将退出服务\n')
        
        # 如果输入"exit"，退出循环
        if phone == "exit":
            break
        # 验证手机号格式：必须是11位数字
        elif phone.isnumeric() and len(phone) == 11:
            # 创建Cookie获取器实例，超时时间60秒
            app = creator_douyin(phone, 120)
            # 执行Cookie获取流程
            asyncio.run(app.main())
        else:
            # 手机号格式不正确，提示用户重新输入
            print('请输入正确的手机号码\n')


# 程序入口：直接运行此脚本时执行main函数
main()
