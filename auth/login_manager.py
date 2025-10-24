"""
登录管理器 - 简化版
"""
import asyncio
import json
from pathlib import Path
from playwright.async_api import Page
from loguru import logger


class LoginManager:
    """登录管理器"""

    def __init__(self, config_file: str):
        self.config_file = Path(config_file)
        self.configs = {}
        self.logged_in = {}
        self.load_configs()

    def load_configs(self):
        """加载登录配置"""
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                self.configs = json.load(f)
            logger.info(f"✓ 加载了 {len(self.configs)} 个登录配置")
        except Exception as e:
            logger.error(f"加载登录配置失败: {e}")

    def get_config(self, platform: str) -> dict:
        """获取平台配置"""
        return self.configs.get(platform)

    async def login(self, page: Page, platform_or_url: str, wait_for_manual: bool = True) -> bool:
        """
        执行登录

        Args:
            page: Playwright页面对象
            platform_or_url: 平台名称或URL
            wait_for_manual: 是否先等待用户手动登录 (默认True, 等待60秒)

        Returns:
            bool: 登录是否成功
        """
        # 根据URL或platform名称获取配置
        config = self.configs.get(platform_or_url)
        if not config:
            # 尝试根据URL匹配
            for platform, cfg in self.configs.items():
                if cfg['login_url'] in platform_or_url:
                    config = cfg
                    platform_or_url = platform
                    break

        if not config:
            logger.info("无需登录")
            return True

        if self.logged_in.get(platform_or_url):
            logger.info(f"✓ {config['platform_name']} 已登录,跳过登录流程")
            return True

        logger.info(f"🔐 开始登录流程: {config['platform_name']}")

        try:
            # 导航到登录页 (只在未登录时才goto)
            # 使用load代替networkidle,适配内网环境
            current_url = page.url
            if not current_url or config['login_url'] not in current_url:
                logger.info(f"📍 导航到登录页: {config['login_url']}")
                await page.goto(config['login_url'], wait_until='load')
                await asyncio.sleep(2)

                # 检测并处理SSL证书警告页面
                if await self._handle_ssl_warning(page):
                    logger.info("✓ 已处理SSL证书警告页面")
                    await asyncio.sleep(2)
            else:
                logger.info(f"✓ 已在登录页,无需跳转")

            # 方案1: 先等待用户手动登录 (60秒超时)
            if wait_for_manual:
                logger.info("⏳ 等待用户手动登录 (60秒超时)...")
                logger.info("   提示: 如果您想手动登录，请在接下来60秒内完成操作")

                manual_success = await self._wait_for_manual_login(page, config, timeout=60)
                if manual_success:
                    logger.info(f"✅ {config['platform_name']} 手动登录成功")
                    self.logged_in[platform_or_url] = True
                    return True
                else:
                    logger.info("⏰ 手动登录超时，切换到自动登录...")

            # 方案2: 自动登录
            return await self._auto_login(page, config, platform_or_url)

        except Exception as e:
            logger.error(f"登录异常: {e}")
            import traceback
            traceback.print_exc()
            return False

    async def _wait_for_manual_login(self, page: Page, config: dict, timeout: int = 60) -> bool:
        """
        等待用户手动登录

        Args:
            page: Playwright页面对象
            config: 登录配置
            timeout: 超时时间(秒)

        Returns:
            bool: 是否手动登录成功
        """
        success_check = config['success_check']
        start_time = asyncio.get_event_loop().time()

        while (asyncio.get_event_loop().time() - start_time) < timeout:
            # 检查是否已登录成功
            if success_check['type'] == 'url':
                if success_check['indicator'] in page.url:
                    return True
            elif success_check['type'] == 'element':
                try:
                    element = await page.query_selector(success_check['selector'])
                    if element:
                        return True
                except:
                    pass

            await asyncio.sleep(1)

        return False

    async def _auto_login(self, page: Page, config: dict, platform_key: str) -> bool:
        """
        自动登录流程

        支持两种登录场景:
        1. 简单登录: 用户名 + 密码 + 提交
        2. 复杂登录: 用户名 + 密码 + 第一次提交 -> 获取验证码 -> 输入验证码 -> 第二次提交
        """
        logger.info(f"🤖 执行自动登录: {config['platform_name']}")

        try:
            selectors = config['selectors']
            credentials = config['credentials']

            # 第一步: 填写用户名和密码
            logger.info("  📝 填写用户名和密码...")
            await page.fill(selectors['username'], credentials['username'])
            await asyncio.sleep(1)  # 增加到1秒,等待输入验证
            await page.fill(selectors['password'], credentials['password'])
            await asyncio.sleep(1)  # 增加到1秒,等待输入验证

            # 第二步: 检查是否需要二次验证码 (如MSSP平台)
            captcha_config = config.get('captcha', {})

            if captcha_config.get('enabled') and captcha_config.get('two_step_login'):
                # 复杂登录流程 (需要二次验证码)
                logger.info("  🔄 检测到二次验证码登录流程...")

                # 2.1: 点击"立即登录"按钮 (第一次)
                await page.click(selectors['submit'])
                await asyncio.sleep(3)  # 增加到3秒,等待页面响应
                logger.info("  ✓ 已点击第一次登录")

                # 2.2: 点击"获取验证码"按钮
                if captcha_config.get('get_code_button'):
                    await page.click(captcha_config['get_code_button'])
                    await asyncio.sleep(2)  # 增加到2秒,等待验证码生成
                    logger.info("  ✓ 已点击获取验证码")

                # 2.3: 填写验证码
                if captcha_config.get('input_selector'):
                    await page.fill(
                        captcha_config['input_selector'],
                        captcha_config['fixed_value']
                    )
                    logger.info(f"  ✓ 填写验证码: {captcha_config['fixed_value']}")
                    await asyncio.sleep(1)  # 增加到1秒,等待输入完成

                # 2.4: 点击"登录"按钮 (第二次)
                if captcha_config.get('final_submit_button'):
                    await page.click(captcha_config['final_submit_button'])
                    logger.info("  ✓ 已点击第二次登录")
                else:
                    # 如果没有指定final_submit_button，使用相同的submit按钮
                    await page.click(selectors['submit'])
                    logger.info("  ✓ 已点击第二次登录")

            else:
                # 简单登录流程 (如SauceDemo)
                logger.info("  ✓ 使用简单登录流程...")

                # 处理普通验证码 (登录前输入)
                if captcha_config.get('enabled') and not captcha_config.get('two_step_login'):
                    await self._handle_captcha_before_login(page, captcha_config)

                # 点击登录
                await page.click(selectors['submit'])
                logger.info("  ✓ 已点击登录")

            # 第三步: 等待登录结果 (页面跳转/加载)
            wait_time = config.get('wait_after_login', 5)  # 默认增加到5秒
            await asyncio.sleep(wait_time)

            # 第四步: 检查登录是否成功
            success_check = config['success_check']
            if success_check['type'] == 'url':
                if success_check['indicator'] in page.url:
                    logger.info(f"✅ {config['platform_name']} 自动登录成功")
                    self.logged_in[platform_key] = True
                    return True
            elif success_check['type'] == 'element':
                element = await page.query_selector(success_check['selector'])
                if element:
                    logger.info(f"✅ {config['platform_name']} 自动登录成功")
                    self.logged_in[platform_key] = True
                    return True

            logger.error("❌ 自动登录失败: 未检测到成功标识")
            return False

        except Exception as e:
            logger.error(f"❌ 自动登录异常: {e}")
            import traceback
            traceback.print_exc()
            return False

    async def _handle_captcha_before_login(self, page: Page, captcha_config: dict):
        """处理登录前的验证码 (非二次验证码)"""
        try:
            # 点击获取验证码按钮
            if captcha_config.get('get_code_button'):
                try:
                    await page.click(captcha_config['get_code_button'], timeout=5000)
                    await asyncio.sleep(2)  # 增加到2秒,等待验证码生成
                    logger.info("  ✓ 点击获取验证码")
                except:
                    pass

            # 填写验证码
            if captcha_config.get('input_selector'):
                await page.fill(
                    captcha_config['input_selector'],
                    captcha_config['fixed_value']
                )
                logger.info(f"  ✓ 填写验证码: {captcha_config['fixed_value']}")

        except Exception as e:
            logger.warning(f"处理验证码失败: {e}")

    async def _handle_ssl_warning(self, page: Page) -> bool:
        """处理SSL证书警告页面"""
        try:
            # 检测是否在证书警告页面
            page_text = await page.content()

            # 检测常见的SSL警告关键词
            ssl_keywords = ['您的连接不是私密连接', 'NET::ERR_CERT_', '不安全', '继续前往', '高级', '继续安全访问']
            is_ssl_warning = any(keyword in page_text for keyword in ssl_keywords)

            if not is_ssl_warning:
                return False

            logger.info("⚠️  检测到SSL证书警告页面")

            # 尝试多种点击方式
            click_strategies = [
                # 策略1: 点击"高级"展开详情
                lambda: page.click('button:has-text("高级")', timeout=2000),
                lambda: page.click('#details-button', timeout=2000),

                # 策略2: 直接点击继续按钮
                lambda: page.click('#proceed-link', timeout=3000),
                lambda: page.click('a:has-text("继续安全访问")', timeout=3000),
                lambda: page.click('button:has-text("继续安全访问")', timeout=3000),
                lambda: page.click('button:has-text("继续前往")', timeout=3000),

                # 策略3: 使用JavaScript直接导航
                lambda: page.evaluate("""
                    const btn = document.querySelector('a[href*="proceed"]') ||
                                document.querySelector('button:contains("继续")') ||
                                Array.from(document.querySelectorAll('button')).find(b => b.innerText.includes('继续'));
                    if (btn) btn.click();
                """, timeout=2000),
            ]

            for strategy in click_strategies:
                try:
                    await strategy()
                    logger.info("  ✓ 已点击继续按钮")
                    await asyncio.sleep(2)
                    return True
                except:
                    continue

            logger.warning("⚠️  未找到继续访问按钮,可能需要手动处理")
            return False

        except Exception as e:
            logger.warning(f"处理SSL警告失败: {e}")
            return False
