"""
Web交互路径知识图谱系统 V3 - BFS探索引擎
采用广度优先搜索 (BFS) 策略
先收集所有链接，分组后再点击，识别导航菜单和其他重复元素
"""
import asyncio
from typing import Dict, List, Set, Optional, Tuple
from dataclasses import dataclass, field
from collections import deque
from playwright.async_api import Page
from loguru import logger


@dataclass
class PageNode:
    """页面节点"""
    url: str
    title: str
    depth: int
    parent_url: Optional[str] = None
    visited: bool = False


@dataclass
class ElementInfo:
    """交互元素信息"""
    text: str
    element_type: str
    selector: str
    page_url: str
    priority: int = 5
    element_id: str = ""


@dataclass
class NavigationMenu:
    """导航菜单分组"""
    menu_texts: Set[str] = field(default_factory=set)  # 菜单项文字集合
    element_selectors: Dict[str, str] = field(default_factory=dict)  # 文字 -> 选择器映射
    is_sticky_menu: bool = False  # 是否是粘性导航菜单（在多个页面都存在）


class ExplorerBFS:
    """BFS探索引擎 - 广度优先搜索策略"""

    def __init__(
        self,
        neo4j_client,
        login_manager,
        llm_vision_analyzer=None,
        input_value_matcher=None,
        max_links_per_page: int = 100,
        platform: str = None,
        page_zoom: float = 1.0
    ):
        self.neo4j = neo4j_client
        self.login_manager = login_manager
        self.llm_vision = llm_vision_analyzer
        self.input_matcher = input_value_matcher
        self.max_links = max_links_per_page
        self.platform = platform
        self.page_zoom = page_zoom

        # BFS特有的状态
        self.page_queue: deque = deque()  # 待探索页面队列
        self.visited_pages: Set[str] = set()  # 已访问页面
        self.navigation_menu: NavigationMenu = NavigationMenu()  # 导航菜单分组
        self.page_elements: Dict[str, List[ElementInfo]] = {}  # URL -> 页面元素列表
        self.sequence_counter: int = 0
        self.visited_element_combinations: Set[str] = set()  # 避免重复 (page_url + element_id)

    async def explore(self, start_url: str, page: Page, platform: str = None):
        """BFS探索入口"""
        logger.info(f"\n{'=' * 70}")
        logger.info(f"🚀 开始BFS探索 (广度优先): {start_url}")
        logger.info(f"{'=' * 70}\n")

        # 1. 登录
        if platform and platform != "generic" and self.login_manager:
            login_config = self.login_manager.get_config(platform)
            if login_config:
                success = await self.login_manager.login(page, platform, wait_for_manual=True)
                if not success:
                    logger.error("❌ 登录失败,终止探索")
                    return
            else:
                logger.info(f"ℹ️  平台 '{platform}' 无登录配置,直接访问")
        else:
            logger.info("ℹ️  无需登录")

        # 2. 初始化起始页面
        await page.goto(start_url, wait_until='load', timeout=30000)
        await asyncio.sleep(2)

        page_title = await page.title()
        start_node = PageNode(url=start_url, title=page_title, depth=0)

        self.page_queue.append(start_node)
        self.visited_pages.add(start_url)

        # 3. BFS主循环
        await self._bfs_explore(page)

        # 4. 统计和显示结果
        stats = self.neo4j.get_statistics()
        logger.info("\n" + "=" * 70)
        logger.info("📊 BFS探索完成")
        logger.info("=" * 70)
        logger.info(f"已访问页面数: {len(self.visited_pages)}")
        logger.info(f"发现导航菜单项: {len(self.navigation_menu.menu_texts)}")
        logger.info(f"页面节点: {stats.get('pages', 0)}")
        logger.info(f"UI元素节点: {stats.get('ui_elements', 0)}")
        logger.info(f"关系: {stats.get('has_action_rels', 0) + stats.get('enter_rels', 0)}")

    async def _bfs_explore(self, page: Page):
        """BFS探索主逻辑"""
        while self.page_queue:
            # 取出一个页面
            current_node = self.page_queue.popleft()

            if current_node.visited:
                continue

            logger.info(f"\n📄 BFS探索页面 [深度{current_node.depth}]: {current_node.title}")
            logger.info(f"   URL: {current_node.url}")

            # 导航到该页面
            try:
                await page.goto(current_node.url, wait_until='load', timeout=30000)
                await asyncio.sleep(2)
            except Exception as e:
                logger.error(f"   ❌ 页面加载失败: {e}")
                current_node.visited = True
                continue

            # 创建页面节点
            self.neo4j.create_page(url=current_node.url, title=current_node.title, page_type="normal")

            # 收集该页面的所有交互元素
            elements = await self._collect_page_elements(page, current_node.url)
            logger.info(f"   找到 {len(elements)} 个交互元素")

            # 对元素进行分类：导航菜单 vs 功能链接
            nav_elements, func_elements = await self._classify_elements(page, elements, current_node.url)

            logger.info(f"   其中导航菜单: {len(nav_elements)}, 功能链接: {len(func_elements)}")

            # 处理导航菜单元素（只记录，不立即点击，以便在第一个菜单项上完成其他页面的探索）
            if nav_elements:
                await self._process_navigation_elements(nav_elements)

            # 处理功能链接（点击并添加新页面到队列）
            for idx, element in enumerate(func_elements, 1):
                logger.info(f"   🔗 尝试点击第 {idx}/{len(func_elements)} 个元素: {element.text}")
                new_url = await self._try_click_element(page, element, current_node)
                if new_url and new_url not in self.visited_pages:
                    new_title = await page.title()
                    new_node = PageNode(
                        url=new_url,
                        title=new_title,
                        depth=current_node.depth + 1,
                        parent_url=current_node.url
                    )
                    self.page_queue.append(new_node)
                    self.visited_pages.add(new_url)
                    logger.info(f"      ➕ 发现新页面: {new_url}")

                    # 回退到原页面
                    try:
                        await page.go_back()
                    except:
                        await page.goto(current_node.url, wait_until='load')
                    await asyncio.sleep(1)

            current_node.visited = True

    async def _collect_page_elements(self, page: Page, page_url: str) -> List[ElementInfo]:
        """收集页面的所有交互元素"""
        try:
            if self.llm_vision:
                # 使用LLM分析
                elements_data = await self.llm_vision.analyze_page(page)
            else:
                # 使用传统方法
                elements_data = await self._analyze_page_traditional(page)

            # 转换为ElementInfo对象并过滤不可见元素
            elements = []
            filtered_count = 0
            for elem in elements_data[:self.max_links]:
                # 检查元素是否真正可见
                is_visible = await self._is_element_visible(page, elem.get('selector', ''))
                if not is_visible:
                    filtered_count += 1
                    logger.debug(f"   ⊘ 跳过不可见元素 ({filtered_count}): {elem.get('text', '')} | 选择器: {elem.get('selector', '')}")
                    continue

                element = ElementInfo(
                    text=elem.get('text', ''),
                    element_type=elem.get('type', 'unknown'),
                    selector=elem.get('selector', ''),
                    page_url=page_url,
                    priority=elem.get('priority', 5)
                )
                element.element_id = self._generate_element_id(page_url, element.element_type, element.text)
                elements.append(element)
                logger.debug(f"   ✓ 添加可点击元素: {element.text}")

            if filtered_count > 0:
                logger.info(f"   ℹ️ 过滤了 {filtered_count} 个不可见的元素")

            self.page_elements[page_url] = elements
            return elements
        except Exception as e:
            logger.error(f"   ❌ 收集页面元素失败: {e}")
            return []

    async def _classify_elements(
        self,
        page: Page,
        elements: List[ElementInfo],
        page_url: str
    ) -> Tuple[List[ElementInfo], List[ElementInfo]]:
        """
        分类页面元素
        导航菜单：出现在多个页面，文字固定的链接
        功能链接：只出现在特定页面，指向新内容的链接
        """
        nav_elements = []
        func_elements = []

        for element in elements:
            if element.element_type not in ['link', 'button']:
                func_elements.append(element)
                continue

            # 检查是否是导航菜单项（启发式判断）
            is_nav = await self._is_navigation_item(element.text)

            if is_nav:
                nav_elements.append(element)
                self.navigation_menu.menu_texts.add(element.text)
                self.navigation_menu.element_selectors[element.text] = element.selector
                self.navigation_menu.is_sticky_menu = True
            else:
                func_elements.append(element)

        return nav_elements, func_elements

    async def _is_navigation_item(self, element_text: str) -> bool:
        """判断是否是导航菜单项"""
        nav_keywords = {
            '工作台', '事件表', '事件', '报告中心', '客户管理', '分析平台',
            '工具箱', '安全能力管理', '微信群管理', '定时任务', '情报中心',
            '云端工单', '远程工单', '运营管理', '专家管理', '角色管理',
            '用户管理', '攻防演练', '值守服务', '系统设置', 'Logout', '登出'
        }

        return any(keyword in element_text for keyword in nav_keywords)

    async def _process_navigation_elements(self, nav_elements: List[ElementInfo]):
        """处理导航菜单元素（只记录，不立即点击）"""
        logger.debug(f"   📋 识别到导航菜单项: {[e.text for e in nav_elements]}")

    async def _try_click_element(
        self,
        page: Page,
        element: ElementInfo,
        current_node: PageNode
    ) -> Optional[str]:
        """点击元素并返回新的URL（如果页面变化）"""
        try:
            # 检查是否已经点击过这个元素组合
            combination_key = f"{current_node.url}#{element.element_id}"
            if combination_key in self.visited_element_combinations:
                logger.debug(f"   ⊘ 跳过重复点击: {element.text} (页面: {current_node.url[:50]}...)")
                return None

            self.visited_element_combinations.add(combination_key)
            logger.info(f"   🔗 首次点击: {element.text}")

            original_url = page.url

            # 点击元素 - 使用force参数绕过事件拦截
            try:
                await page.click(element.selector, timeout=5000)
            except Exception as click_error:
                # 如果普通点击失败，尝试使用force参数
                logger.debug(f"   普通点击失败，尝试force点击: {click_error}")
                try:
                    await page.click(element.selector, timeout=5000, force=True)
                except Exception as force_error:
                    # 最后尝试使用JavaScript点击
                    logger.debug(f"   force点击失败，尝试JavaScript点击: {force_error}")
                    await page.evaluate("""
                        (selector) => {
                            const el = document.querySelector(selector);
                            if (el) {
                                el.click();
                            }
                        }
                    """, element.selector)

            await asyncio.sleep(2)

            # 等待页面稳定
            try:
                await page.wait_for_load_state('networkidle', timeout=3000)
            except:
                pass

            new_url = page.url

            # 记录操作
            self.sequence_counter += 1
            self.neo4j.create_ui_element(
                element_id=element.element_id,
                element_type=element.element_type,
                text=element.text,
                selector=element.selector,
                page_url=element.page_url
            )
            self.neo4j.link_with_action(
                from_type="Page",
                from_id=original_url,
                to_type="UIElement",
                to_id=element.element_id,
                action="click",
                sequence=self.sequence_counter
            )

            if new_url != original_url:
                logger.info(f"    ✓ 页面跳转: {new_url}")
                self.sequence_counter += 1
                self.neo4j.link_element_to_page(
                    element_id=element.element_id,
                    page_url=new_url,
                    sequence=self.sequence_counter
                )
                return new_url
            else:
                logger.info(f"    ⊘ 页面无变化")
                return None

        except Exception as e:
            logger.warning(f"    ⚠️  操作失败: {e}")
            return None

    async def _analyze_page_traditional(self, page: Page) -> List[Dict]:
        """传统方法分析页面（不使用LLM）"""
        try:
            script = """
            () => {
                const elements = [];

                // 收集所有可点击元素
                const selectors = [
                    'a', 'button', '[role="button"]', '[role="link"]',
                    'input[type="submit"]', 'input[type="button"]'
                ];

                selectors.forEach(selector => {
                    document.querySelectorAll(selector).forEach(el => {
                        // 检查元素是否可见且有有意义的文本
                        if (el.offsetParent !== null) {  // 可见性检查
                            const text = el.innerText?.trim() || el.textContent?.trim() || '';
                            if (text && text.length > 0 && text.length < 100) {
                                elements.push({
                                    text: text,
                                    type: selector.includes('a') ? 'link' : 'button',
                                    selector: selector,
                                    priority: 5
                                });
                            }
                        }
                    });
                });

                // 去重：按文字去重
                const seen = new Set();
                return elements.filter(el => {
                    if (seen.has(el.text)) return false;
                    seen.add(el.text);
                    return true;
                });
            }
            """
            return await page.evaluate(script)
        except Exception as e:
            logger.error(f"传统方法分析失败: {e}")
            return []

    async def _is_element_visible(self, page: Page, selector: str) -> bool:
        """检查元素是否真正可见且可点击"""
        try:
            # 检查元素是否存在
            element = await page.query_selector(selector)
            if not element:
                return False

            # 检查元素的display、visibility、opacity属性
            is_visible = await page.evaluate("""
                (selector) => {
                    const el = document.querySelector(selector);
                    if (!el) return false;

                    // 检查display属性
                    if (window.getComputedStyle(el).display === 'none') {
                        return false;
                    }

                    // 检查visibility属性
                    if (window.getComputedStyle(el).visibility === 'hidden') {
                        return false;
                    }

                    // 检查opacity属性
                    if (window.getComputedStyle(el).opacity === '0') {
                        return false;
                    }

                    // 检查offsetParent (检查是否脱离文档流)
                    if (el.offsetParent === null) {
                        return false;
                    }

                    // 检查是否在视口内
                    const rect = el.getBoundingClientRect();
                    if (rect.width === 0 || rect.height === 0) {
                        return false;
                    }

                    // 检查是否在视口范围内
                    const inViewport = rect.top < window.innerHeight &&
                                     rect.bottom > 0 &&
                                     rect.left < window.innerWidth &&
                                     rect.right > 0;

                    return inViewport;
                }
            """, selector)

            return is_visible
        except Exception as e:
            logger.debug(f"   元素可见性检查失败: {e}")
            return False

    def _generate_element_id(self, page_url: str, element_type: str, text: str) -> str:
        """生成UI元素ID"""
        text_hash = hash(text) % 10000 if text else 0
        return f"{page_url}#{element_type}#{text_hash}"
