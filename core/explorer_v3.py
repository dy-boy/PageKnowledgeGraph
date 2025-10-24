import asyncio
import hashlib
from typing import Dict, List, Set, Optional
from dataclasses import dataclass, field
from playwright.async_api import Page
from loguru import logger
@dataclass
class ExplorationState:
    """探索状态"""
    visited_urls: Set[str] = field(default_factory=set)
    url_visit_count: Dict[str, int] = field(default_factory=dict)
    url_fingerprints: Dict[str, str] = field(default_factory=dict)  # URL -> 页面指纹映射
    depth: int = 0
    sequence_counter: int = 0  # 全局操作序号
    parent_url: Optional[str] = None
class InteractionExplorer:
    """交互探索引擎 V3 - 记录操作序列"""
    def __init__(
        self,
        neo4j_client,
        login_manager,
        llm_vision_analyzer=None,
        input_value_matcher=None,
        max_links_per_page: int = 100,
        loop_threshold: int = 2,
        enable_llm_vision: bool = True,
        min_element_priority: int = 5,
        modal_wait_timeout: int = 60,
        platform: str = None,
        page_zoom: float = 1.0
    ):
        self.neo4j = neo4j_client
        self.login_manager = login_manager
        self.llm_vision = llm_vision_analyzer
        self.input_matcher = input_value_matcher
        self.max_links = max_links_per_page
        self.loop_threshold = loop_threshold
        self.enable_llm_vision = enable_llm_vision and llm_vision_analyzer is not None
        self.min_priority = min_element_priority
        self.modal_wait_timeout = modal_wait_timeout
        self.platform = platform
        self.page_zoom = page_zoom
        # 方案A+B: 链接目标缓存和页面指纹缓存
        self.link_target_cache: Dict[str, str] = {}  # selector -> target_url 映射
        self.page_fingerprints: Dict[str, str] = {}  # url -> content_hash 映射
    async def explore(self, start_url: str, page: Page, platform: str = None):
        """开始探索"""
        logger.info(f"\n{'=' * 70}")
        logger.info(f"🚀 开始探索 (V3操作序列模型): {start_url}")
        logger.info(f"{'=' * 70}\n")
        # 登录 (只有配置了具体platform才登录,generic跳过)
        if platform and platform != "generic" and self.login_manager:
            # 检查是否有对应的登录配置
            login_config = self.login_manager.get_config(platform)
            if login_config:
                success = await self.login_manager.login(page, platform, wait_for_manual=True)
                if not success:
                    logger.error("登录失败,终止探索")
                    return
            else:
                logger.info(f"ℹ️  平台 '{platform}' 无登录配置,直接访问目标URL")
        else:
            logger.info("无需登录")
        # 导航到起始页面
        # 使用load代替networkidle,适配内网环境(避免永远等不到idle)
        await page.goto(start_url, wait_until='load', timeout=30000)
        # 设置页面缩放比例(从配置读取)
        if self.page_zoom != 1.0:
            await page.evaluate(f"document.body.style.zoom = '{self.page_zoom}'")
            logger.info(f"📐 已设置页面缩放比例: {int(self.page_zoom * 100)}%")
        else:
            logger.info("📐 使用默认页面缩放比例: 100%")
        await asyncio.sleep(2)
        # 初始化探索状态
        state = ExplorationState()
        # 开始DFS探索
        await self._explore_page(page, state)
        logger.info(f"\n{'=' * 70}")
        logger.info("✅ 探索完成")
        logger.info(f"{'=' * 70}\n")
    async def _explore_page(self, page: Page, state: ExplorationState):
        """探索单个页面 (DFS)"""
        try:
            current_url = page.url
            page_title = await page.title()
            # 循环检测
            state.url_visit_count[current_url] = state.url_visit_count.get(current_url, 0) + 1
            if state.url_visit_count[current_url] > self.loop_threshold:
                logger.warning(f"🔄 检测到循环: {current_url}")
                return
            # 标记已访问
            if current_url in state.visited_urls:
                logger.info(f"⏭️  页面已访问: {page_title}")
                return
            state.visited_urls.add(current_url)
            logger.info(f"\n📄 探索页面 [深度{state.depth}]: {page_title}")
            logger.info(f"   URL: {current_url}")

            # === 方案B: 计算并保存页面指纹 ===
            page_fingerprint = await self._compute_page_fingerprint(page)
            state.url_fingerprints[current_url] = page_fingerprint
            logger.debug(f"   指纹: {page_fingerprint[:8]}...")

            # 1. 创建页面节点
            self.neo4j.create_page(url=current_url, title=page_title, page_type="normal")
            # 2. 使用LLM视觉分析获取页面元素
            if self.enable_llm_vision:
                elements_data = await self._analyze_page_with_llm(page, current_url)
            else:
                elements_data = await self._analyze_page_traditional(page, current_url)
            # 3. 记录页面内容 (文本和图片)
            await self._record_page_content(
                current_url,
                elements_data['text_content'],
                elements_data['images']
            )
            # 4. 探索可交互元素 (记录操作序列)
            await self._explore_interactive_elements(
                page,
                current_url,
                elements_data['clickable_elements'],
                state
            )
        except Exception as e:
            logger.error(f"探索页面失败: {e}")
            import traceback
            traceback.print_exc()
    async def _analyze_page_with_llm(self, page: Page, page_url: str) -> Dict:
        """使用LLM视觉模型分析页面"""
        try:
            logger.info("🤖 使用LLM视觉分析页面...")
            result = await self.llm_vision.analyze_page(page, page_url)
            # 过滤低优先级元素
            result['clickable_elements'] = [
                elem for elem in result['clickable_elements']
                if elem.get('priority', 0) >= self.min_priority
            ]
            logger.info(f"   识别到 {len(result['clickable_elements'])} 个可交互元素")
            return result
        except Exception as e:
            logger.error(f"LLM分析失败,回退到传统方法: {e}")
            return await self._analyze_page_traditional(page, page_url)
    async def _analyze_page_traditional(self, page: Page, page_url: str) -> Dict:
        """传统方法分析页面"""
        try:
            logger.info("🔍 使用传统方法分析页面...")
            clickable_elements = []
            # 查找链接
            links = await page.query_selector_all('a[href]')
            for link in links[:self.max_links]:
                try:
                    text = await link.inner_text()
                    if text and text.strip():
                        clickable_elements.append({
                            'type': 'link',
                            'text': text.strip(),
                            'priority': 5,
                            'element': link
                        })
                except:
                    continue
            # 查找按钮
            buttons = await page.query_selector_all('button, input[type="button"]')
            for button in buttons:
                try:
                    text = await button.inner_text()
                    if text and text.strip():
                        clickable_elements.append({
                            'type': 'button',
                            'text': text.strip(),
                            'priority': 7,
                            'element': button
                        })
                except:
                    continue
            logger.info(f"   找到 {len(clickable_elements)} 个可交互元素")
            return {
                'clickable_elements': clickable_elements,
                'text_content': [],
                'images': []
            }
        except Exception as e:
            logger.error(f"传统分析失败: {e}")
            return {'clickable_elements': [], 'text_content': [], 'images': []}
    async def _record_page_content(
        self,
        page_url: str,
        text_content: List[str],
        images: List[str]
    ):
        """记录页面的静态内容"""
        for idx, text in enumerate(text_content):
            if text and len(text.strip()) > 0:
                self.neo4j.add_text_content(
                    page_url=page_url,
                    content=text.strip(),
                    selector="",
                    order=idx
                )
        for idx, image_desc in enumerate(images):
            if image_desc:
                self.neo4j.add_image_content(
                    page_url=page_url,
                    image_url=image_desc,
                    alt=image_desc,
                    order=idx
                )
    async def _explore_interactive_elements(
        self,
        page: Page,
        current_url: str,
        elements: List[Dict],
        state: ExplorationState
    ):
        """
        探索可交互元素 - V3操作序列模型
        核心改变: 记录 Page -> UIElement -> Page 的完整序列
        """
        logger.info(f"\n🎯 开始探索 {len(elements)} 个交互元素...")
        for idx, element_info in enumerate(elements):
            try:
                element_text = element_info['text']
                element_type = element_info['type']
                priority = element_info.get('priority', 5)
                selector_hint = element_info.get('selector_hint')
                # 显示元素信息
                display_text = element_text if element_text != "ICON_ONLY" else f"[图标-{element_info.get('description', '')}]"
                requires_expansion = element_info.get('requires_expansion', False)
                logger.info(f"\n  [{idx+1}/{len(elements)}] {element_type}: {display_text} (优先级:{priority})")
                # 查找元素选择器
                if self.enable_llm_vision and 'element' not in element_info:
                    selector = await self.llm_vision.find_element_selector(
                        page,
                        element_text,
                        element_type,
                        selector_hint
                    )
                elif 'element' in element_info:
                    selector = f":has-text('{element_text}')"
                else:
                    selector = f":has-text('{element_text}')"
                # === V3核心: 记录操作序列 ===
                # 步骤1: 创建UIElement节点
                state.sequence_counter += 1
                element_id = self._generate_element_id(current_url, element_type, element_text)
                self.neo4j.create_ui_element(
                    element_id=element_id,
                    element_type=element_type,
                    text=element_text,
                    selector=selector,
                    page_url=current_url
                )
                # 判断是否需要等待用户选择
                requires_user_choice = element_info.get('requires_user_choice', False)
                if requires_user_choice and element_type in ['checkbox', 'radio']:
                    # 等待用户操作checkbox/radio
                    await self._handle_user_choice_element(
                        page,
                        current_url,
                        element_id,
                        element_info,
                        selector,
                        state
                    )
                    continue  # 处理完成,跳过后续流程
                # 判断需要的操作类型和输入值
                input_value = None
                if element_type == 'input_field':
                    primary_action = 'fill'
                    # 获取输入值
                    if self.input_matcher:
                        placeholder = element_info.get('placeholder', '')
                        input_type = element_info.get('input_type', 'text')
                        input_value = self.input_matcher.get_input_value(
                            element_text,
                            placeholder,
                            input_type,
                            self.platform
                        )
                    if not input_value:
                        logger.warning(f"    ⚠️  未找到输入值配置,跳过输入框")
                        continue
                elif element_type in ['hover_menu']:
                    primary_action = 'hover'
                else:
                    primary_action = 'click'

                # === 方案A: 点击前预测链接目标，避免重复访问 ===
                if element_type == 'link' and primary_action == 'click':
                    predicted_target = await self._predict_link_target(page, selector, element_text)
                    if predicted_target:
                        # 规范化URL进行比较（去掉参数，只比较基础路由）
                        normalized_target = predicted_target.split('?')[0]
                        should_skip = False

                        # 检查是否已访问过该URL
                        for visited_url in state.visited_urls:
                            normalized_visited = visited_url.split('?')[0]
                            if normalized_target == normalized_visited:
                                logger.info(f"    🔍 方案A检测: 链接 '{element_text}' 指向已访问页面 {normalized_target}")
                                should_skip = True
                                break

                        if should_skip:
                            continue  # 跳过该链接，不点击

                # 步骤2: 创建 Page -[HAS_ACTION]-> UIElement 关系
                action_props = {'action': primary_action, 'sequence': state.sequence_counter}
                if input_value:
                    action_props['input_value'] = input_value
                self.neo4j.link_with_action(
                    from_type="Page",
                    from_id=current_url,
                    to_type="UIElement",
                    to_id=element_id,
                    **action_props
                )
                # 步骤3: 执行操作
                action_result = await self._perform_action(
                    page,
                    selector,
                    element_text,
                    element_type,
                    primary_action,
                    input_value=input_value
                )
                if not action_result['success']:
                    logger.warning(f"    ⚠️  操作失败: {action_result.get('error', 'unknown')}")
                    continue
                # === 二次识别机制: 如果需要展开内容 ===
                if requires_expansion:
                    logger.info(f"    🔄 检测到需要展开的元素,进行二次识别...")
                    expanded_elements = await self._analyze_expanded_content(
                        page,
                        current_url,
                        element_id,
                        element_type
                    )
                    if expanded_elements:
                        logger.info(f"    ✓ 识别到 {len(expanded_elements)} 个展开元素")
                        # 递归处理展开的元素
                        await self._explore_expanded_elements(
                            page,
                            current_url,
                            element_id,
                            expanded_elements,
                            state
                        )
                    # 恢复到原始状态(关闭悬浮框/下拉框)
                    logger.info(f"    ↩️  关闭展开的内容")
                    if primary_action == 'hover':
                        # 移开鼠标
                        await page.mouse.move(0, 0)
                        await asyncio.sleep(0.5)
                    continue  # 跳过后续页面跳转检测
                # 步骤4: 检查页面是否变化
                new_url = page.url
                url_changed = new_url != current_url
                # 检测DOM内容是否变化 (支持SPA)
                dom_changed = False
                if not url_changed:
                    dom_changed = await self._detect_dom_change(page, current_url)

                # === 方案B: 基于内容指纹检查页面是否已访问 (点击后二次验证) ===
                if url_changed or dom_changed:
                    is_duplicate_by_content = await self._is_page_already_visited_by_content(page, state)
                    if is_duplicate_by_content:
                        logger.info(f"    ↩️  页面内容重复,回退")
                        # 回退到原页面
                        try:
                            await page.go_back()
                        except:
                            await page.goto(current_url)
                        await asyncio.sleep(1)
                        continue

                    # 检查新页面URL是否已被访问过
                    if new_url in state.visited_urls:
                        logger.info(f"    ⏭️  页面已访问: {new_url}")
                        # 回退到原页面
                        try:
                            await page.go_back()
                        except:
                            await page.goto(current_url)
                        await asyncio.sleep(1)
                        continue

                if url_changed or dom_changed:
                    if url_changed:
                        logger.info(f"    ✓ 页面跳转: {new_url}")
                    else:
                        logger.info(f"    ✓ DOM内容变化 (SPA导航): {new_url}")
                    # 创建目标页面节点 (SPA用URL+hash作为唯一标识)
                    page_url_key = new_url  # 包含hash的完整URL
                    new_title = await page.title()
                    self.neo4j.create_page(url=page_url_key, title=new_title, page_type="spa" if not url_changed else "normal")
                    # 步骤5: 创建 UIElement -[ENTER]-> Page 关系
                    state.sequence_counter += 1
                    self.neo4j.link_element_to_page(
                        element_id=element_id,
                        page_url=page_url_key,
                        sequence=state.sequence_counter
                    )
                    # 检测是否是模态框
                    is_modal = await self._is_modal_page(page)
                    if is_modal:
                        logger.info("    🔔 检测到模态框")
                        # 等待用户操作弹窗,超时后自动采集并关闭
                        await self._handle_modal_with_user_wait(page, page_url_key, state, self.modal_wait_timeout)
                    else:
                        # 递归探索新页面/新内容
                        new_state = ExplorationState(
                            visited_urls=state.visited_urls.copy(),
                            url_visit_count=state.url_visit_count.copy(),
                            depth=state.depth + 1,
                            sequence_counter=state.sequence_counter,
                            parent_url=current_url
                        )
                        await self._explore_page(page, new_state)
                        # 更新全局序号
                        state.sequence_counter = new_state.sequence_counter
                        # 回退到上一页
                        logger.info(f"    ⬅️  回退到上一页")
                        if url_changed:
                            await page.go_back()
                        else:
                            # SPA: 点击返回原链接
                            try:
                                # 尝试通过浏览器history返回
                                await page.go_back()
                            except:
                                # 如果失败,刷新页面
                                await page.goto(current_url)
                        await asyncio.sleep(2)
                else:
                    logger.info("    ✓ 页面无变化 (锚点链接或无效操作)")
            except Exception as e:
                logger.error(f"    ❌ 探索元素失败: {e}")
                continue
    def _generate_element_id(self, page_url: str, element_type: str, text: str) -> str:
        """生成UI元素的唯一ID"""
        text_hash = hash(text) % 10000 if text else 0
        return f"{page_url}#{element_type}#{text_hash}"
    async def _detect_dom_change(self, page: Page, original_url: str) -> bool:
        """
        检测DOM内容是否发生变化 (用于SPA页面)
        检测策略:
        1. 检查主内容区域的文本内容是否变化
        2. 检查页面标题是否变化
        3. 检查URL hash是否变化
        Returns:
            True: DOM有显著变化
            False: DOM无变化或变化很小
        """
        try:
            # 等待可能的动画/加载
            await asyncio.sleep(0.5)
            # 策略1: 检查URL hash变化
            current_url = page.url
            if '#' in current_url and current_url != original_url:
                logger.debug(f"检测到Hash变化: {original_url} -> {current_url}")
                return True
            # 策略2: 检查主内容区域变化
            # 常见的内容容器选择器
            content_selectors = [
                'main',
                '[role="main"]',
                '.content',
                '#content',
                'article',
                '.markdown-body',  # GitHub风格文档
                '.vp-doc',         # VitePress文档
                '.doc-content'     # 通用文档容器
            ]
            for selector in content_selectors:
                try:
                    element = await page.query_selector(selector)
                    if element:
                        # 获取内容的文本hash作为指纹
                        content_text = await element.inner_text()
                        if content_text and len(content_text) > 100:
                            logger.debug(f"使用内容选择器检测: {selector}, 内容长度: {len(content_text)}")
                            # 如果内容区域存在且有实质内容,认为发生了变化
                            return True
                except:
                    continue
            # 策略3: 检查标题变化 (不可靠,SPA可能不改标题)
            # current_title = await page.title()
            # if current_title != original_title:
            #     return True
            return False
        except Exception as e:
            logger.error(f"DOM变化检测失败: {e}")
            return False
    async def _perform_action(
        self,
        page: Page,
        selector: str,
        element_text: str,
        element_type: str,
        action: str,
        input_value: str = None
    ) -> Dict:
        """执行操作"""
        try:
            await page.wait_for_selector(selector, state='visible', timeout=5000)
            if action == 'click':
                await page.click(selector, timeout=5000)
                # SPA页面需要更长的等待时间以完成路由转换
                await asyncio.sleep(2)  # 增加到2秒,等待SPA路由变化和页面加载
                # 等待页面网络空闲 (最多3秒)
                try:
                    await page.wait_for_load_state('networkidle', timeout=3000)
                except:
                    # 内网环境可能无法达到networkidle,继续执行
                    pass
                return {'success': True}
            elif action == 'hover':
                await page.hover(selector, timeout=5000)
                await asyncio.sleep(1)  # 等待悬浮效果出现
                return {'success': True}
            elif action == 'fill':
                if input_value is None:
                    return {'success': False, 'error': 'fill action requires input_value'}
                await page.fill(selector, input_value, timeout=5000)
                await asyncio.sleep(0.5)
                logger.info(f"    ✍️  输入内容: {input_value}")
                return {'success': True, 'input_value': input_value}
            else:
                return {'success': False, 'error': f'Unsupported action: {action}'}
        except Exception as e:
            return {'success': False, 'error': str(e)}
    async def _is_modal_page(self, page: Page) -> bool:
        """检测是否是模态框"""
        try:
            modal_selectors = [
                '[role="dialog"]',
                '.modal',
                '.popup',
                '[class*="modal"]'
            ]
            for selector in modal_selectors:
                element = await page.query_selector(selector)
                if element:
                    is_visible = await element.is_visible()
                    if is_visible:
                        return True
            return False
        except:
            return False
    async def _handle_modal_with_user_wait(
        self,
        page: Page,
        modal_url: str,
        state: ExplorationState,
        wait_timeout: int = 60
    ):
        """
        处理模态框 - 等待用户操作
        Args:
            page: 页面对象
            modal_url: 模态框URL
            state: 探索状态
            wait_timeout: 等待超时时间(秒), 默认60秒
        """
        try:
            logger.info(f"    ⏳ 等待用户操作弹窗 (超时时间: {wait_timeout}秒)...")
            logger.info("    💡 提示: 请在弹窗中进行操作,系统会等待您完成")
            # 记录初始URL
            initial_url = page.url
            url_changed = False
            # 轮询检测用户操作或超时
            elapsed_time = 0
            check_interval = 2  # 每2秒检查一次
            while elapsed_time < wait_timeout:
                await asyncio.sleep(check_interval)
                elapsed_time += check_interval
                current_url = page.url
                # 检测URL是否变化 (用户可能点击了弹窗中的链接)
                if current_url != initial_url:
                    url_changed = True
                    logger.info(f"    ✓ 检测到用户操作,页面跳转: {current_url}")
                    break
                # 检测弹窗是否被关闭
                modal_still_open = await self._is_modal_page(page)
                if not modal_still_open:
                    logger.info(f"    ✓ 检测到用户关闭弹窗 (耗时: {elapsed_time}秒)")
                    return
                # 每10秒提醒一次
                if elapsed_time % 10 == 0 and elapsed_time < wait_timeout:
                    remaining = wait_timeout - elapsed_time
                    logger.info(f"    ⏰ 等待中... (剩余 {remaining}秒)")
            # 超时处理
            if not url_changed:
                logger.warning(f"    ⏱️  等待超时 ({wait_timeout}秒),开始自动采集弹窗内容...")
                # 采集弹窗内容
                await self._collect_modal_content(page, modal_url, state)
                # 关闭弹窗
                await self._close_modal(page)
                await asyncio.sleep(1)
            else:
                # 用户进行了跳转,继续探索新页面
                logger.info("    🔄 用户操作导致页面跳转,继续探索新页面...")
                new_state = ExplorationState(
                    visited_urls=state.visited_urls.copy(),
                    url_visit_count=state.url_visit_count.copy(),
                    depth=state.depth + 1,
                    sequence_counter=state.sequence_counter,
                    parent_url=initial_url
                )
                await self._explore_page(page, new_state)
                # 更新全局序号
                state.sequence_counter = new_state.sequence_counter
        except Exception as e:
            logger.error(f"处理模态框失败: {e}")
            import traceback
            traceback.print_exc()
    async def _collect_modal_content(self, page: Page, modal_url: str, state: ExplorationState):
        """采集模态框内容"""
        try:
            logger.info("    📋 采集弹窗内容...")
            # 使用LLM分析弹窗内容
            if self.enable_llm_vision:
                elements_data = await self._analyze_page_with_llm(page, modal_url)
            else:
                elements_data = await self._analyze_page_traditional(page, modal_url)
            # 记录弹窗内容
            await self._record_page_content(
                modal_url,
                elements_data['text_content'],
                elements_data['images']
            )
            # 记录弹窗中的可交互元素 (但不执行点击)
            for element_info in elements_data['clickable_elements']:
                try:
                    element_text = element_info['text']
                    element_type = element_info['type']
                    selector_hint = element_info.get('selector_hint')
                    # 查找选择器
                    if self.enable_llm_vision and 'element' not in element_info:
                        selector = await self.llm_vision.find_element_selector(
                            page,
                            element_text,
                            element_type,
                            selector_hint
                        )
                    else:
                        selector = f":has-text('{element_text}')"
                    # 创建UIElement节点
                    state.sequence_counter += 1
                    element_id = self._generate_element_id(modal_url, element_type, element_text)
                    self.neo4j.create_ui_element(
                        element_id=element_id,
                        element_type=element_type,
                        text=element_text,
                        selector=selector,
                        page_url=modal_url
                    )
                    # 创建关系
                    self.neo4j.link_with_action(
                        from_type="Page",
                        from_id=modal_url,
                        to_type="UIElement",
                        to_id=element_id,
                        action="available",  # 标记为可用但未点击
                        sequence=state.sequence_counter
                    )
                    logger.debug(f"      ✓ 记录元素: {element_type} - {element_text}")
                except Exception as e:
                    logger.warning(f"      记录元素失败: {e}")
                    continue
            logger.info(f"    ✓ 弹窗内容采集完成,共 {len(elements_data['clickable_elements'])} 个元素")
        except Exception as e:
            logger.error(f"采集弹窗内容失败: {e}")
    async def _close_modal(self, page: Page):
        """关闭模态框"""
        try:
            logger.info("    🚪 尝试关闭弹窗...")
            close_selectors = [
                'button:has-text("关闭")',
                'button:has-text("Close")',
                'button:has-text("×")',
                '.close',
                '[aria-label="Close"]'
            ]
            for selector in close_selectors:
                try:
                    await page.click(selector, timeout=2000)
                    await asyncio.sleep(0.5)
                    logger.info("    ✓ 模态框已关闭")
                    return
                except:
                    continue
            await page.keyboard.press('Escape')
            await asyncio.sleep(0.5)
            logger.info("    ✓ 按ESC关闭模态框")
        except Exception as e:
            logger.warning(f"关闭模态框失败: {e}")
    async def _analyze_expanded_content(
        self,
        page: Page,
        parent_url: str,
        parent_element_id: str,
        element_type: str
    ) -> List[Dict]:
        """
        分析展开后的内容(悬浮框/下拉框)
        Args:
            page: 页面对象
            parent_url: 父页面URL
            parent_element_id: 触发元素ID
            element_type: 触发元素类型
        Returns:
            展开内容中的可交互元素列表
        """
        try:
            # 等待展开动画完成
            await asyncio.sleep(0.5)
            logger.info("    📸 截图分析展开的内容...")
            # 使用LLM分析展开后的页面
            if self.enable_llm_vision:
                analysis_result = await self.llm_vision.analyze_page(page, parent_url)
                # 过滤低优先级元素
                expanded_elements = [
                    elem for elem in analysis_result.get('clickable_elements', [])
                    if elem.get('priority', 0) >= self.min_priority
                ]
                return expanded_elements
            else:
                # 传统方法: 查找新出现的可见元素
                return await self._find_expanded_elements_traditional(page)
        except Exception as e:
            logger.error(f"分析展开内容失败: {e}")
            return []
    async def _find_expanded_elements_traditional(self, page: Page) -> List[Dict]:
        """传统方法查找展开的元素"""
        try:
            elements = []
            # 查找悬浮菜单/下拉框中的链接
            visible_links = await page.query_selector_all('a[href]:visible')
            for link in visible_links[:10]:  # 限制数量
                try:
                    text = await link.inner_text()
                    if text and text.strip():
                        elements.append({
                            'type': 'link',
                            'text': text.strip(),
                            'priority': 6,
                            'element': link
                        })
                except:
                    continue
            return elements
        except Exception as e:
            logger.error(f"传统方法查找失败: {e}")
            return []
    async def _explore_expanded_elements(
        self,
        page: Page,
        parent_url: str,
        parent_element_id: str,
        elements: List[Dict],
        state: ExplorationState
    ):
        """
        探索展开的元素(悬浮框/下拉框内部)
        记录: ParentElement -> HAS_ACTION:hover/click -> ExpandedElement -> ENTER -> Page
        """
        logger.info(f"    📋 探索展开的 {len(elements)} 个元素...")
        for idx, element_info in enumerate(elements[:5]):  # 限制探索前5个
            try:
                element_text = element_info['text']
                element_type = element_info['type']
                selector_hint = element_info.get('selector_hint')
                display_text = element_text if element_text != "ICON_ONLY" else f"[图标]"
                logger.info(f"      [{idx+1}] {element_type}: {display_text}")
                # 查找选择器
                if self.enable_llm_vision and 'element' not in element_info:
                    selector = await self.llm_vision.find_element_selector(
                        page,
                        element_text,
                        element_type,
                        selector_hint
                    )
                else:
                    selector = f":has-text('{element_text}')"
                # 创建展开元素节点
                state.sequence_counter += 1
                expanded_element_id = self._generate_element_id(parent_url, element_type, element_text)
                self.neo4j.create_ui_element(
                    element_id=expanded_element_id,
                    element_type=element_type,
                    text=element_text,
                    selector=selector,
                    page_url=parent_url
                )
                # 创建关系: ParentElement -[HAS_ACTION:expand]-> ExpandedElement
                self.neo4j.link_with_action(
                    from_type="UIElement",
                    from_id=parent_element_id,
                    to_type="UIElement",
                    to_id=expanded_element_id,
                    action="expand",
                    sequence=state.sequence_counter
                )
                # 记录当前URL
                current_url = page.url
                # 点击展开的元素
                action_result = await self._perform_action(
                    page,
                    selector,
                    element_text,
                    element_type,
                    'click'
                )
                if not action_result['success']:
                    logger.warning(f"      ⚠️  点击失败: {action_result.get('error', 'unknown')}")
                    continue
                # 检查是否跳转
                new_url = page.url
                if new_url != current_url:
                    logger.info(f"      ✓ 跳转到: {new_url}")
                    # 创建目标页面
                    new_title = await page.title()
                    self.neo4j.create_page(url=new_url, title=new_title, page_type="normal")
                    # 创建 ENTER 关系
                    state.sequence_counter += 1
                    self.neo4j.link_element_to_page(
                        element_id=expanded_element_id,
                        page_url=new_url,
                        sequence=state.sequence_counter
                    )
                    # 检查是否是弹窗
                    is_modal = await self._is_modal_page(page)
                    if is_modal:
                        await self._handle_modal_with_user_wait(page, new_url, state, self.modal_wait_timeout)
                    else:
                        # 递归探索新页面
                        new_state = ExplorationState(
                            visited_urls=state.visited_urls.copy(),
                            url_visit_count=state.url_visit_count.copy(),
                            depth=state.depth + 1,
                            sequence_counter=state.sequence_counter,
                            parent_url=current_url
                        )
                        await self._explore_page(page, new_state)
                        state.sequence_counter = new_state.sequence_counter
                        # 回退
                        logger.info(f"      ⬅️  回退到: {current_url}")
                        await page.go_back()
                        await asyncio.sleep(1)
                        # 重新打开悬浮框(因为回退后会关闭)
                        # 这里需要重新hover/click父元素
                        break  # 简化处理: 只探索第一个跳转的元素
                else:
                    logger.info(f"      ✓ 无跳转")
            except Exception as e:
                logger.error(f"      ❌ 探索展开元素失败: {e}")
                continue
    async def _handle_user_choice_element(
        self,
        page: Page,
        current_url: str,
        element_id: str,
        element_info: Dict,
        selector: str,
        state: ExplorationState,
        wait_timeout: int = 10
    ):
        """
        处理需要用户选择的元素(checkbox/radio)
        Args:
            page: 页面对象
            current_url: 当前URL
            element_id: 元素ID
            element_info: 元素信息
            selector: 元素选择器
            state: 探索状态
            wait_timeout: 等待超时时间(秒), 默认10秒
        """
        try:
            element_text = element_info['text']
            element_type = element_info['type']
            logger.info(f"    ⏳ 检测到{element_type},等待用户选择 (超时:{wait_timeout}秒)")
            logger.info(f"    💡 提示: 请勾选/取消勾选 '{element_text}',系统会检测页面变化")
            # 记录初始状态
            initial_checked = await self._get_checkbox_state(page, selector)
            logger.info(f"    📌 当前状态: {'已勾选' if initial_checked else '未勾选'}")
            # 等待用户操作
            elapsed_time = 0
            check_interval = 2
            user_operated = False
            final_checked = initial_checked
            while elapsed_time < wait_timeout:
                await asyncio.sleep(check_interval)
                elapsed_time += check_interval
                # 检查状态是否变化
                current_checked = await self._get_checkbox_state(page, selector)
                if current_checked != initial_checked:
                    user_operated = True
                    final_checked = current_checked
                    logger.info(f"    ✓ 检测到用户操作: {element_text} → {'已勾选' if final_checked else '取消勾选'} (耗时{elapsed_time}秒)")
                    break
                # 每5秒提醒一次
                if elapsed_time % 5 == 0 and elapsed_time < wait_timeout:
                    remaining = wait_timeout - elapsed_time
                    logger.info(f"    ⏰ 等待中... (剩余 {remaining}秒)")
            # 超时处理
            if not user_operated:
                logger.warning(f"    ⏱️  等待超时 ({wait_timeout}秒),用户未操作")
                logger.info(f"    ✓ 记录为未勾选状态,不触发后续变化")
            # 创建关系: Page -[HAS_ACTION]-> CheckboxElement
            action = 'check' if final_checked else 'uncheck'
            self.neo4j.link_with_action(
                from_type="Page",
                from_id=current_url,
                to_type="UIElement",
                to_id=element_id,
                action=action,
                sequence=state.sequence_counter,
                checked=final_checked
            )
            # 如果用户勾选了,检测页面变化并进行二次识别
            if user_operated and final_checked:
                logger.info(f"    🔄 检测页面变化,进行二次识别...")
                await asyncio.sleep(1)  # 等待页面更新
                # 二次识别新出现的元素
                new_elements = await self._analyze_filter_result(page, current_url)
                if new_elements:
                    logger.info(f"    ✓ 识别到 {len(new_elements)} 个筛选后的元素")
                    # 探索筛选后的元素
                    await self._explore_filtered_elements(
                        page,
                        current_url,
                        element_id,
                        new_elements,
                        state
                    )
                else:
                    logger.info(f"    ✓ 未检测到明显变化")
        except Exception as e:
            logger.error(f"处理用户选择元素失败: {e}")
            import traceback
            traceback.print_exc()
    async def _get_checkbox_state(self, page: Page, selector: str) -> bool:
        """获取checkbox/radio的勾选状态"""
        try:
            element = await page.query_selector(selector)
            if not element:
                return False
            # 尝试获取checked属性
            is_checked = await element.is_checked()
            return is_checked
        except Exception as e:
            logger.debug(f"获取勾选状态失败: {e}")
            return False
    async def _analyze_filter_result(self, page: Page, page_url: str) -> List[Dict]:
        """分析筛选后的结果"""
        try:
            await asyncio.sleep(0.5)  # 等待动画
            logger.info("    📸 截图分析筛选后的内容...")
            if self.enable_llm_vision:
                analysis_result = await self.llm_vision.analyze_page(page, page_url)
                # 过滤低优先级元素
                filtered_elements = [
                    elem for elem in analysis_result.get('clickable_elements', [])
                    if elem.get('priority', 0) >= self.min_priority
                ]
                return filtered_elements
            else:
                return await self._analyze_page_traditional(page, page_url).get('clickable_elements', [])
        except Exception as e:
            logger.error(f"分析筛选结果失败: {e}")
            return []
    async def _explore_filtered_elements(
        self,
        page: Page,
        parent_url: str,
        filter_element_id: str,
        elements: List[Dict],
        state: ExplorationState
    ):
        """
        探索筛选后出现的元素
        记录: FilterElement -[SHOW_FILTERED]-> FilteredElement
        """
        logger.info(f"    📋 探索筛选后的 {len(elements)} 个元素...")
        for idx, element_info in enumerate(elements[:5]):  # 限制探索前5个
            try:
                element_text = element_info['text']
                element_type = element_info['type']
                selector_hint = element_info.get('selector_hint')
                display_text = element_text if element_text != "ICON_ONLY" else f"[图标]"
                logger.info(f"      [{idx+1}] {element_type}: {display_text}")
                # 查找选择器
                if self.enable_llm_vision and 'element' not in element_info:
                    selector = await self.llm_vision.find_element_selector(
                        page,
                        element_text,
                        element_type,
                        selector_hint
                    )
                else:
                    selector = f":has-text('{element_text}')"
                # 创建筛选后的元素节点
                state.sequence_counter += 1
                filtered_element_id = self._generate_element_id(parent_url, element_type, element_text)
                self.neo4j.create_ui_element(
                    element_id=filtered_element_id,
                    element_type=element_type,
                    text=element_text,
                    selector=selector,
                    page_url=parent_url
                )
                # 创建关系: FilterElement -[SHOW_FILTERED]-> FilteredElement
                self.neo4j.link_with_action(
                    from_type="UIElement",
                    from_id=filter_element_id,
                    to_type="UIElement",
                    to_id=filtered_element_id,
                    action="show_filtered",
                    sequence=state.sequence_counter
                )
                logger.debug(f"      ✓ 记录筛选元素: {element_type} - {element_text}")
            except Exception as e:
                logger.warning(f"      记录筛选元素失败: {e}")
                continue
        logger.info(f"    ✓ 筛选元素记录完成")

    # ============= 方案A: 链接目标预测 =============
    async def _predict_link_target(self, page: Page, selector: str, element_text: str) -> Optional[str]:
        """
        预测链接的目标URL (方案A)
        尝试多种方法推断链接会导向哪个页面,忽略query参数的变化
        返回规范化的路由(不含query参数,便于比对)
        """
        try:
            # 方法1: 检查 href 属性
            href = await page.locator(selector).get_attribute('href')
            if href:
                if href.startswith('#'):
                    # 处理 hash 路由 (SPA) - 提取 # 后面的部分
                    hash_part = href if href.startswith('#') else '#' + href
                    # 去掉 query 参数 (? 之后的内容)
                    base_hash = hash_part.split('?')[0]
                    return f"{page.url.split('#')[0]}{base_hash}"
                elif href.startswith('http'):
                    return href.split('?')[0]  # 去掉query参数
                elif href.startswith('/'):
                    base_url = page.url.split('#')[0].split('?')[0]
                    return f"{base_url}{href.split('?')[0]}"

            # 方法2: 检查 onclick 属性中的路由信息
            onclick = await page.locator(selector).get_attribute('onclick')
            if onclick and 'navigate' in onclick.lower():
                import re
                match = re.search(r"['\"]([/#].*?)['\"]", onclick)
                if match:
                    route = match.group(1)
                    base_hash = route.split('?')[0]
                    return f"{page.url.split('#')[0]}#{base_hash}"

            # 方法3: 检查 data-* 属性 (React/Vue 路由)
            for attr in ['data-route', 'data-path', 'data-href', 'data-link']:
                value = await page.locator(selector).get_attribute(attr)
                if value:
                    route = value if value.startswith('#') or value.startswith('/') else '#' + value
                    base_hash = route.split('?')[0]
                    return f"{page.url.split('#')[0]}{base_hash}"

            # 方法4: 基于元素文本推测导航菜单项 (启发式)
            nav_keywords = {
                '工作台': '#/',
                '事件表': '#/risk/event',
                '事件': '#/risk/event',
                '报告中心': '#/report',
                '客户管理': '#/customer',
                '分析平台': '#/analysis',
                '工具箱': '#/toolbox',
                '安全能力管理': '#/capability',
                '微信群管理': '#/wechat',
                '定时任务': '#/schedule',
                '情报中心': '#/intelligence',
                '云端工单': '#/cloud-ticket',
                '远程工单': '#/remote-ticket',
                '运营管理': '#/operation',
                '专家管理': '#/expert',
                '角色管理': '#/role',
                '用户管理': '#/user',
                '攻防演练': '#/exercise',
                '值守服务': '#/service',
                '系统设置': '#/setting',
            }
            for keyword, route in nav_keywords.items():
                if keyword in element_text:
                    return f"{page.url.split('#')[0]}{route}"

            return None
        except Exception as e:
            logger.debug(f"预测链接目标失败: {e}")
            return None

    # ============= 方案B: 页面指纹计算和去重 =============
    async def _compute_page_fingerprint(self, page: Page) -> str:
        """
        计算页面的内容指纹 (方案B)
        用于检测看似不同URL的页面是否实际上是同一个页面
        """
        try:
            # 获取DOM结构 (简化版本,只取主要元素)
            script = """
            () => {
                const elements = [];
                const selectors = [
                    'h1, h2, h3',           // 标题
                    '[role="main"]',        // 主要内容
                    '.content, main',       // 内容容器
                    'nav, .nav',            // 导航
                ];

                selectors.forEach(sel => {
                    document.querySelectorAll(sel).forEach(el => {
                        if (el.innerText && el.innerText.length > 0) {
                            elements.push({
                                tag: el.tagName,
                                text: el.innerText.substring(0, 50),  // 前50字符
                                class: el.className.substring(0, 30),
                            });
                        }
                    });
                });

                return JSON.stringify(elements.slice(0, 20));  // 最多20个元素
            }
            """
            dom_structure = await page.evaluate(script)

            # 获取页面标题
            title = await page.title()

            # 获取URL的路由部分 (去掉参数)
            url_route = page.url.split('?')[0]  # 去掉查询参数

            # 组合内容计算hash
            content = f"{title}|{url_route}|{dom_structure}"
            fingerprint = hashlib.md5(content.encode()).hexdigest()

            return fingerprint
        except Exception as e:
            logger.debug(f"计算页面指纹失败: {e}")
            # 如果计算失败,使用URL作为备用指纹
            return hashlib.md5(page.url.encode()).hexdigest()

    async def _is_page_already_visited_by_content(self, page: Page, state: ExplorationState) -> bool:
        """
        基于内容指纹检查页面是否已访问 (方案B)
        解决了不同URL可能是同一内容的问题
        """
        try:
            current_fingerprint = await self._compute_page_fingerprint(page)
            current_url = page.url

            # 检查是否有相同指纹的已访问URL
            for visited_url, visited_fingerprint in state.url_fingerprints.items():
                if current_fingerprint == visited_fingerprint:
                    logger.info(f"    📋 内容指纹匹配: {current_url} 与 {visited_url} 是同一页面")
                    return True

            # 保存当前页面的指纹
            state.url_fingerprints[current_url] = current_fingerprint

            return False
        except Exception as e:
            logger.debug(f"内容去重检查失败: {e}")
            return False
