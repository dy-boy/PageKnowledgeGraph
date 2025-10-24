"""
分阶段采集 - 静态元素 + 交互元素
"""

import asyncio
import json
import time
from typing import Dict, List, Optional, Any, Set, Tuple, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import uuid
import re
from abc import ABC, abstractmethod

# 导入项目模块
from utils.logger import setup_logger
from core.relationship_builder import ElementInfo, Relationship, RelationshipType
from core.retry_handler import RetryHandler
from core.dynamic_monitor import DynamicMonitor

logger = setup_logger(__name__)

class CollectionPhase(Enum):
    """采集阶段枚举"""
    STATIC_ANALYSIS = "static_analysis"          # 静态分析阶段
    DYNAMIC_MONITORING = "dynamic_monitoring"    # 动态监控阶段
    INTERACTIVE_EXPLORATION = "interactive_exploration"  # 交互式探索阶段
    VALIDATION = "validation"                   # 验证阶段
    OPTIMIZATION = "optimization"               # 优化阶段

class ElementType(Enum):
    """元素类型枚举"""
    TEXT = "text"
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    BUTTON = "button"
    INPUT = "input"
    LINK = "link"
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    IFRAME = "iframe"
    SELECT = "select"
    TEXTAREA = "textarea"
    CHECKBOX = "checkbox"
    RADIO = "radio"
    FORM = "form"
    TABLE = "table"
    CONTAINER = "container"
    DIALOG = "dialog"
    MODAL = "modal"
    NAVIGATION = "navigation"
    OTHER = "other"

class InteractionType(Enum):
    """交互类型枚举"""
    CLICK = "click"
    HOVER = "hover"
    FOCUS = "focus"
    INPUT = "input"
    SELECT = "select"
    SCROLL = "scroll"
    KEYBOARD = "keyboard"
    DRAG = "drag"
    DROP = "drop"
    TOUCH = "touch"
    CUSTOM = "custom"

@dataclass
class CollectionResult:
    """采集结果数据类"""
    phase: CollectionPhase
    success: bool
    elements: List[ElementInfo] = field(default_factory=list)
    relationships: List[Relationship] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    duration: float = 0.0
    errors: List[str] = field(default_factory=list)

@dataclass
class PhaseConfig:
    """阶段配置数据类"""
    phase: CollectionPhase
    enabled: bool = True
    timeout: float = 30.0
    max_elements: int = 1000
    element_selectors: List[str] = field(default_factory=list)
    interaction_selectors: List[str] = field(default_factory=list)
    filters: Dict[str, Any] = field(default_factory=dict)
    priorities: List[str] = field(default_factory=list)
    callbacks: List[str] = field(default_factory=list)

class CollectionStrategy(ABC):
    """采集策略抽象基类"""

    @abstractmethod
    async def collect(self, page, config: PhaseConfig) -> CollectionResult:
        """采集元素"""
        pass

class StaticCollectionStrategy(CollectionStrategy):
    """静态采集策略"""

    def __init__(self, retry_handler: RetryHandler):
        self.retry_handler = retry_handler

    async def collect(self, page, config: PhaseConfig) -> CollectionResult:
        """静态采集元素"""
        start_time = time.time()
        result = CollectionResult(
            phase=CollectionPhase.STATIC_ANALYSIS,
            success=True,
            timestamp=datetime.now().isoformat()
        )

        try:
            # 获取页面HTML
            html = await page.content()

            # 解析页面结构
            elements = await self._parse_static_elements(page, html, config)

            # 过滤元素
            filtered_elements = self._filter_elements(elements, config.filters)

            # 优先级排序
            sorted_elements = self._prioritize_elements(filtered_elements, config.priorities)

            # 限制元素数量
            result.elements = sorted_elements[:config.max_elements]

            # 构建静态关系
            result.relationships = await self._build_static_relationships(result.elements)

            result.duration = time.time() - start_time
            result.metadata = {
                'total_elements': len(elements),
                'filtered_elements': len(filtered_elements),
                'final_elements': len(result.elements),
                'collection_time': result.duration
            }

            logger.info(f"静态采集完成: {len(result.elements)} 个元素")

        except Exception as e:
            result.success = False
            result.errors.append(f"静态采集失败: {str(e)}")
            logger.error(f"静态采集失败: {e}")

        return result

    async def _parse_static_elements(self, page, html: str, config: PhaseConfig) -> List[ElementInfo]:
        """解析静态元素"""
        elements = []

        try:
            # 使用BeautifulSoup解析HTML
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html, 'html.parser')

            # 根据选择器收集元素
            for selector in config.element_selectors:
                try:
                    # 使用Playwright获取元素信息
                    page_elements = await page.query_selector_all(selector)

                    for element in page_elements:
                        element_info = await self._extract_element_info(element, selector)
                        if element_info:
                            elements.append(element_info)

                except Exception as e:
                    logger.debug(f"元素选择器失败: {selector} - {e}")

            # 添加通用元素选择器
            default_selectors = [
                'h1, h2, h3, h4, h5, h6',
                'p, span, div',
                'button, input, select, textarea',
                'a, img, video, audio',
                'iframe, form, table',
                '[class*="btn"], [class*="button"], [class*="link"]'
            ]

            for selector in default_selectors:
                if selector not in config.element_selectors:
                    try:
                        page_elements = await page.query_selector_all(selector)
                        for element in page_elements:
                            element_info = await self._extract_element_info(element, selector)
                            if element_info:
                                elements.append(element_info)
                    except Exception as e:
                        logger.debug(f"默认选择器失败: {selector} - {e}")

        except Exception as e:
            logger.error(f"解析静态元素失败: {e}")

        return elements

    async def _extract_element_info(self, element, selector: str) -> Optional[ElementInfo]:
        """提取元素信息"""
        try:
            # 生成元素ID
            element_id = f"element_{uuid.uuid4().hex[:8]}"

            # 获取元素信息
            tag_name = await element.evaluate('element => element.tagName.toLowerCase()')

            # 分类元素类型
            element_type = self._classify_element_type(tag_name)

            # 获取文本内容
            text = await element.inner_text()

            # 获取位置和大小
            bbox = await element.bounding_box()
            position = {"x": bbox.x if bbox else 0, "y": bbox.y if bbox else 0}
            size = {"width": bbox.width if bbox else 0, "height": bbox.height if bbox else 0}

            # 获取属性
            attributes = await self._extract_attributes(element)

            # 检查可见性
            visibility = await element.is_visible()

            # 检查交互性
            interactive = await self._check_interactivity(element)

            element_info = ElementInfo(
                id=element_id,
                type=element_type,
                text=text.strip(),
                position=position,
                size=size,
                attributes=attributes,
                visibility=visibility,
                interactive=interactive
            )

            return element_info

        except Exception as e:
            logger.debug(f"提取元素信息失败: {e}")
            return None

    def _classify_element_type(self, tag_name: str) -> ElementType:
        """分类元素类型"""
        tag_lower = tag_name.lower()

        if tag_lower in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
            return ElementType.HEADING
        elif tag_lower == 'p':
            return ElementType.PARAGRAPH
        elif tag_lower == 'button':
            return ElementType.BUTTON
        elif tag_lower == 'input':
            input_type = 'text'  # 可以根据实际情况获取
            if input_type == 'checkbox':
                return ElementType.CHECKBOX
            elif input_type == 'radio':
                return ElementType.RADIO
            else:
                return ElementType.INPUT
        elif tag_lower == 'a':
            return ElementType.LINK
        elif tag_lower == 'img':
            return ElementType.IMAGE
        elif tag_lower == 'video':
            return ElementType.VIDEO
        elif tag_lower == 'audio':
            return ElementType.AUDIO
        elif tag_lower == 'iframe':
            return ElementType.IFRAME
        elif tag_lower == 'select':
            return ElementType.SELECT
        elif tag_lower == 'textarea':
            return ElementType.TEXTAREA
        elif tag_lower == 'form':
            return ElementType.FORM
        elif tag_lower == 'table':
            return ElementType.TABLE
        elif tag_lower in ['div', 'section', 'article']:
            return ElementType.CONTAINER
        elif tag_lower in ['dialog', 'modal']:
            return ElementType.DIALOG
        else:
            return ElementType.OTHER

    async def _extract_attributes(self, element) -> Dict[str, str]:
        """提取元素属性"""
        attributes = {}

        try:
            # 获取常用属性
            common_attrs = ['id', 'class', 'name', 'type', 'placeholder', 'alt', 'title', 'href', 'src']

            for attr in common_attrs:
                value = await element.get_attribute(attr)
                if value:
                    attributes[attr] = value

        except Exception as e:
            logger.debug(f"提取元素属性失败: {e}")

        return attributes

    async def _check_interactivity(self, element) -> bool:
        """检查元素交互性"""
        try:
            # 检查是否可见
            if not await element.is_visible():
                return False

            # 检查是否可交互
            is_clickable = await element.is_enabled() and await element.is_visible()

            # 检查是否有交互事件
            has_events = await element.evaluate("""
                element => {
                    return element.onclick || element.onchange ||
                           element.onsubmit || element.addEventListener ||
                           element.role === 'button' ||
                           element.role === 'link' ||
                           element.role === 'menuitem' ||
                           element.tagName.toLowerCase() === 'input' ||
                           element.tagName.toLowerCase() === 'button' ||
                           element.tagName.toLowerCase() === 'a' ||
                           element.tagName.toLowerCase() === 'select';
                }
            """)

            return is_clickable and has_events

        except Exception as e:
            logger.debug(f"检查元素交互性失败: {e}")
            return False

    def _filter_elements(self, elements: List[ElementInfo], filters: Dict[str, Any]) -> List[ElementInfo]:
        """过滤元素"""
        filtered_elements = elements

        # 按类型过滤
        if 'element_types' in filters:
            allowed_types = set(filters['element_types'])
            filtered_elements = [e for e in filtered_elements if e.type in allowed_types]

        # 按可见性过滤
        if 'visibility' in filters:
            if filters['visibility'] == 'visible':
                filtered_elements = [e for e in filtered_elements if e.visibility]
            elif filters['visibility'] == 'invisible':
                filtered_elements = [e for e in filtered_elements if not e.visibility]

        # 按交互性过滤
        if 'interactive' in filters:
            if filters['interactive'] is True:
                filtered_elements = [e for e in filtered_elements if e.interactive]
            elif filters['interactive'] is False:
                filtered_elements = [e for e in filtered_elements if not e.interactive]

        # 按文本内容过滤
        if 'text_pattern' in filters:
            pattern = re.compile(filters['text_pattern'], re.IGNORECASE)
            filtered_elements = [e for e in filtered_elements if pattern.search(e.text)]

        # 按位置过滤
        if 'position_filter' in filters:
            pos_filter = filters['position_filter']
            filtered_elements = [
                e for e in filtered_elements
                if self._check_position_filter(e.position, pos_filter)
            ]

        return filtered_elements

    def _check_position_filter(self, position: Dict[str, float], filter_config: Dict[str, Any]) -> bool:
        """检查位置过滤"""
        if 'x_min' in filter_config and position.get('x', 0) < filter_config['x_min']:
            return False
        if 'x_max' in filter_config and position.get('x', 0) > filter_config['x_max']:
            return False
        if 'y_min' in filter_config and position.get('y', 0) < filter_config['y_min']:
            return False
        if 'y_max' in filter_config and position.get('y', 0) > filter_config['y_max']:
            return False
        return True

    def _prioritize_elements(self, elements: List[ElementInfo], priorities: List[str]) -> List[ElementInfo]:
        """优先级排序"""
        if not priorities:
            return elements

        # 优先级权重映射
        priority_weights = {
            'interactive': 10,
            'button': 9,
            'link': 8,
            'input': 7,
            'heading': 6,
            'text': 5,
            'image': 4,
            'other': 1
        }

        # 计算优先级分数
        element_scores = []
        for element in elements:
            score = 0
            for priority in priorities:
                if priority == 'interactive' and element.interactive:
                    score += priority_weights.get('interactive', 0)
                elif priority == element.type.value:
                    score += priority_weights.get(element.type.value, 0)

            element_scores.append((element, score))

        # 按分数排序
        element_scores.sort(key=lambda x: x[1], reverse=True)

        # 返回排序后的元素
        return [element for element, score in element_scores]

    async def _build_static_relationships(self, elements: List[ElementInfo]) -> List[Relationship]:
        """构建静态关系"""
        relationships = []

        try:
            # 构建页面-元素包含关系
            page_id = f"page_{uuid.uuid4().hex[:8]}"
            for element in elements:
                relationship = Relationship(
                    from_id=page_id,
                    to_id=element.id,
                    type=RelationshipType.CONTAINS,
                    properties={
                        'element_type': element.type.value,
                        'element_text': element.text[:100],
                        'position': element.position,
                        'size': element.size,
                        'relationship_type': 'static_contains'
                    }
                )
                relationships.append(relationship)

            # 构建元素之间的层级关系
            hierarchy_relationships = self._build_hierarchy_relationships(elements)
            relationships.extend(hierarchy_relationships)

        except Exception as e:
            logger.error(f"构建静态关系失败: {e}")

        return relationships

    def _build_hierarchy_relationships(self, elements: List[ElementInfo]) -> List[Relationship]:
        """构建层级关系"""
        relationships = []

        try:
            # 简化的层级关系构建
            # 基于元素位置和类型建立父子关系
            for element in elements:
                if element.type == ElementType.CONTAINER:
                    # 容器内的子元素
                    for other_element in elements:
                        if other_element.id != element.id:
                            # 检查是否在容器内
                            if (other_element.position.get('x', 0) >= element.position.get('x', 0) and
                                other_element.position.get('y', 0) >= element.position.get('y', 0) and
                                other_element.position.get('x', 0) + other_element.size.get('width', 0) <= element.position.get('x', 0) + element.size.get('width', 0) and
                                other_element.position.get('y', 0) + other_element.size.get('height', 0) <= element.position.get('y', 0) + element.size.get('height', 0)):

                                relationship = Relationship(
                                    from_id=element.id,
                                    to_id=other_element.id,
                                    type=RelationshipType.CONTAINS,
                                    properties={
                                        'relationship_type': 'hierarchy_contains',
                                        'parent_type': element.type.value,
                                        'child_type': other_element.type.value
                                    }
                                )
                                relationships.append(relationship)

        except Exception as e:
            logger.error(f"构建层级关系失败: {e}")

        return relationships

class InteractiveCollectionStrategy(CollectionStrategy):
    """交互式采集策略"""

    def __init__(self, retry_handler: RetryHandler, dynamic_monitor: DynamicMonitor):
        self.retry_handler = retry_handler
        self.dynamic_monitor = dynamic_monitor

    async def collect(self, page, config: PhaseConfig) -> CollectionResult:
        """交互式采集元素"""
        start_time = time.time()
        result = CollectionResult(
            phase=CollectionPhase.INTERACTIVE_EXPLORATION,
            success=True,
            timestamp=datetime.now().isoformat()
        )

        try:
            # 启动动态监控
            if self.dynamic_monitor:
                session_id = await self.dynamic_monitor.start_monitoring(page, page.url)
                result.metadata['dynamic_session_id'] = session_id

            # 执行交互操作
            interactive_elements = await self._execute_interactions(page, config)

            # 收集动态元素
            dynamic_elements = await self._collect_dynamic_elements(page)

            # 合并元素
            all_elements = result.elements + interactive_elements + dynamic_elements

            # 去重
            unique_elements = self._deduplicate_elements(all_elements)

            result.elements = unique_elements

            # 构建交互关系
            result.relationships = await self._build_interactive_relationships(result.elements)

            result.duration = time.time() - start_time
            result.metadata = {
                'interactive_elements': len(interactive_elements),
                'dynamic_elements': len(dynamic_elements),
                'unique_elements': len(unique_elements),
                'interaction_time': result.duration
            }

            logger.info(f"交互式采集完成: {len(result.elements)} 个元素")

        except Exception as e:
            result.success = False
            result.errors.append(f"交互式采集失败: {str(e)}")
            logger.error(f"交互式采集失败: {e}")

        finally:
            # 停止动态监控
            if self.dynamic_monitor and session_id:
                await self.dynamic_monitor.stop_monitoring()

        return result

    async def _execute_interactions(self, page, config: PhaseConfig) -> List[ElementInfo]:
        """执行交互操作"""
        interactive_elements = []

        try:
            # 执行点击操作
            click_elements = await self._execute_click_operations(page, config)
            interactive_elements.extend(click_elements)

            # 执行悬浮操作
            hover_elements = await self._execute_hover_operations(page, config)
            interactive_elements.extend(hover_elements)

            # 执行输入操作
            input_elements = await self._execute_input_operations(page, config)
            interactive_elements.extend(input_elements)

            # 执行选择操作
            select_elements = await self._execute_select_operations(page, config)
            interactive_elements.extend(select_elements)

        except Exception as e:
            logger.error(f"执行交互操作失败: {e}")

        return interactive_elements

    async def _execute_click_operations(self, page, config: PhaseConfig) -> List[ElementInfo]:
        """执行点击操作"""
        click_elements = []

        try:
            for selector in config.interaction_selectors:
                if 'click' in selector or 'button' in selector:
                    elements = await page.query_selector_all(selector)

                    for element in elements:
                        try:
                            # 执行点击
                            await element.click()

                            # 获取元素信息
                            element_info = await self._extract_interactive_element_info(element, 'click')
                            if element_info:
                                click_elements.append(element_info)

                            # 等待页面稳定
                            await asyncio.sleep(1)

                        except Exception as e:
                            logger.debug(f"点击操作失败: {selector} - {e}")

        except Exception as e:
            logger.error(f"执行点击操作失败: {e}")

        return click_elements

    async def _execute_hover_operations(self, page, config: PhaseConfig) -> List[ElementInfo]:
        """执行悬浮操作"""
        hover_elements = []

        try:
            for selector in config.interaction_selectors:
                if 'hover' in selector or 'menu' in selector:
                    elements = await page.query_selector_all(selector)

                    for element in elements:
                        try:
                            # 执行悬浮
                            await element.hover()

                            # 获取元素信息
                            element_info = await self._extract_interactive_element_info(element, 'hover')
                            if element_info:
                                hover_elements.append(element_info)

                            # 等待页面稳定
                            await asyncio.sleep(0.5)

                        except Exception as e:
                            logger.debug(f"悬浮操作失败: {selector} - {e}")

        except Exception as e:
            logger.error(f"执行悬浮操作失败: {e}")

        return hover_elements

    async def _execute_input_operations(self, page, config: PhaseConfig) -> List[ElementInfo]:
        """执行输入操作"""
        input_elements = []

        try:
            input_selectors = ['input[type="text"]', 'input[type="email"]', 'input[type="password"]', 'textarea']

            for selector in input_selectors:
                elements = await page.query_selector_all(selector)

                for element in elements:
                    try:
                        # 生成测试值
                        test_value = f"test_input_{uuid.uuid4().hex[:8]}"

                        # 执行输入
                        await element.fill(test_value)

                        # 获取元素信息
                        element_info = await self._extract_interactive_element_info(element, 'input')
                        if element_info:
                            input_elements.append(element_info)

                        # 清空输入
                        await element.fill('')

                        # 等待页面稳定
                        await asyncio.sleep(0.5)

                    except Exception as e:
                        logger.debug(f"输入操作失败: {selector} - {e}")

        except Exception as e:
            logger.error(f"执行输入操作失败: {e}")

        return input_elements

    async def _execute_select_operations(self, page, config: PhaseConfig) -> List[ElementInfo]:
        """执行选择操作"""
        select_elements = []

        try:
            select_selector = 'select'

            elements = await page.query_selector_all(select_selector)

            for element in elements:
                try:
                    # 获取选项
                    options = await element.evalute("""
                        element => {
                            return Array.from(element.options).map(opt => ({
                                value: opt.value,
                                text: opt.text
                            }));
                        }
                    """)

                    if options:
                        # 选择第一个选项
                        await element.select_option(options[0]['value'])

                        # 获取元素信息
                        element_info = await self._extract_interactive_element_info(element, 'select')
                        if element_info:
                            select_elements.append(element_info)

                        # 等待页面稳定
                        await asyncio.sleep(0.5)

                except Exception as e:
                    logger.debug(f"选择操作失败: {select_selector} - {e}")

        except Exception as e:
            logger.error(f"执行选择操作失败: {e}")

        return select_elements

    async def _extract_interactive_element_info(self, element, interaction_type: str) -> Optional[ElementInfo]:
        """提取交互元素信息"""
        try:
            element_id = f"interactive_{uuid.uuid4().hex[:8]}"

            # 获取基本信息
            tag_name = await element.evaluate('element => element.tagName.toLowerCase()')
            element_type = self._classify_element_type(tag_name)
            text = await element.inner_text()

            # 获取位置和大小
            bbox = await element.bounding_box()
            position = {"x": bbox.x if bbox else 0, "y": bbox.y if bbox else 0}
            size = {"width": bbox.width if bbox else 0, "height": bbox.height if bbox else 0}

            # 获取属性
            attributes = await self._extract_attributes(element)

            # 检查可见性
            visibility = await element.is_visible()

            # 检查交互性
            interactive = await self._check_interactivity(element)

            element_info = ElementInfo(
                id=element_id,
                type=element_type,
                text=text.strip(),
                position=position,
                size=size,
                attributes=attributes,
                visibility=visibility,
                interactive=interactive
            )

            # 添加交互类型信息
            element_info.metadata = {'interaction_type': interaction_type}

            return element_info

        except Exception as e:
            logger.debug(f"提取交互元素信息失败: {e}")
            return None

    def _classify_element_type(self, tag_name: str) -> ElementType:
        """分类元素类型"""
        # 这里可以复用StaticCollectionStrategy中的逻辑
        tag_lower = tag_name.lower()
        if tag_lower == 'button':
            return ElementType.BUTTON
        elif tag_lower == 'input':
            return ElementType.INPUT
        elif tag_lower == 'a':
            return ElementType.LINK
        elif tag_lower == 'select':
            return ElementType.SELECT
        elif tag_lower == 'textarea':
            return ElementType.TEXTAREA
        else:
            return ElementType.OTHER

    async def _extract_attributes(self, element) -> Dict[str, str]:
        """提取元素属性"""
        attributes = {}

        try:
            common_attrs = ['id', 'class', 'name', 'type', 'placeholder', 'alt', 'title', 'href', 'src']
            for attr in common_attrs:
                value = await element.get_attribute(attr)
                if value:
                    attributes[attr] = value

        except Exception as e:
            logger.debug(f"提取元素属性失败: {e}")

        return attributes

    async def _check_interactivity(self, element) -> bool:
        """检查元素交互性"""
        try:
            if not await element.is_visible():
                return False

            is_clickable = await element.is_enabled() and await element.is_visible()

            has_events = await element.evaluate("""
                element => {
                    return element.onclick || element.onchange ||
                           element.onsubmit || element.addEventListener ||
                           element.role === 'button' ||
                           element.role === 'link' ||
                           element.role === 'menuitem';
                }
            """)

            return is_clickable and has_events

        except Exception as e:
            logger.debug(f"检查元素交互性失败: {e}")
            return False

    async def _collect_dynamic_elements(self, page) -> List[ElementInfo]:
        """收集动态元素"""
        dynamic_elements = []

        try:
            # 获取当前会话数据
            session_data = await self.dynamic_monitor.get_session_data()

            if session_data and 'elements' in session_data:
                for element_data in session_data['elements']:
                    element_info = ElementInfo(
                        id=element_data['id'],
                        type=element_data['element_info']['type'],
                        text=element_data['element_info']['text'],
                        position=element_data['element_info']['position'],
                        size=element_data['element_info']['size'],
                        attributes=element_data['element_info']['attributes'],
                        visibility=element_data['element_info']['visibility'],
                        interactive=element_data['element_info']['interactive']
                    )
                    dynamic_elements.append(element_info)

        except Exception as e:
            logger.error(f"收集动态元素失败: {e}")

        return dynamic_elements

    def _deduplicate_elements(self, elements: List[ElementInfo]) -> List[ElementInfo]:
        """去重元素"""
        seen_ids = set()
        unique_elements = []

        for element in elements:
            if element.id not in seen_ids:
                seen_ids.add(element.id)
                unique_elements.append(element)

        return unique_elements

    async def _build_interactive_relationships(self, elements: List[ElementInfo]) -> List[Relationship]:
        """构建交互关系"""
        relationships = []

        try:
            # 构建交互-结果关系
            for element in elements:
                if element.metadata and 'interaction_type' in element.metadata:
                    relationship = Relationship(
                        from_id=element.id,
                        to_id=f"result_{uuid.uuid4().hex[:8]}",
                        type=RelationshipType.CLICK,
                        properties={
                            'interaction_type': element.metadata['interaction_type'],
                            'element_text': element.text[:100],
                            'interaction_result': 'success',
                            'timestamp': datetime.now().isoformat()
                        }
                    )
                    relationships.append(relationship)

        except Exception as e:
            logger.error(f"构建交互关系失败: {e}")

        return relationships

class PhaseCollector:
    """分阶段采集器"""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or self._get_default_config()

        # 重试处理器
        self.retry_handler = RetryHandler(self.config.get('retry', {}))

        # 动态监控器
        self.dynamic_monitor = DynamicMonitor(self.config.get('dynamic_monitor', {}))

        # 采集策略
        self.strategies = {
            CollectionPhase.STATIC_ANALYSIS: StaticCollectionStrategy(self.retry_handler),
            CollectionPhase.INTERACTIVE_EXPLORATION: InteractiveCollectionStrategy(self.retry_handler, self.dynamic_monitor)
        }

        # 阶段配置
        self.phase_configs = self._initialize_phase_configs()

        # 采集历史
        self.collection_history: List[CollectionResult] = []

        # 统计信息
        self.stats = {
            'total_collections': 0,
            'successful_collections': 0,
            'failed_collections': 0,
            'total_elements': 0,
            'total_relationships': 0,
            'average_collection_time': 0.0
        }

        logger.info("分阶段采集器初始化完成")

    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            'retry': {
                'max_attempts': 3,
                'base_delay': 1.0,
                'max_delay': 30.0,
                'strategy': 'exponential_backoff'
            },
            'dynamic_monitor': {
                'enabled': True,
                'monitoring_interval': 2,
                'include_dom_changes': True
            },
            'phases': {
                'static_analysis': {
                    'enabled': True,
                    'timeout': 30.0,
                    'max_elements': 1000,
                    'priorities': ['interactive', 'button', 'link', 'input', 'heading', 'text']
                },
                'interactive_exploration': {
                    'enabled': True,
                    'timeout': 60.0,
                    'max_elements': 500,
                    'interaction_selectors': ['button', 'input', 'a', '[role="button"]', '[role="link"]']
                },
                'dynamic_monitoring': {
                    'enabled': True,
                    'timeout': 120.0
                }
            }
        }

    def _initialize_phase_configs(self) -> Dict[CollectionPhase, PhaseConfig]:
        """初始化阶段配置"""
        configs = {}

        # 静态分析阶段
        static_config = self.config['phases']['static_analysis']
        configs[CollectionPhase.STATIC_ANALYSIS] = PhaseConfig(
            phase=CollectionPhase.STATIC_ANALYSIS,
            enabled=static_config['enabled'],
            timeout=static_config['timeout'],
            max_elements=static_config['max_elements'],
            priorities=static_config['priorities']
        )

        # 交互式探索阶段
        interactive_config = self.config['phases']['interactive_exploration']
        configs[CollectionPhase.INTERACTIVE_EXPLORATION] = PhaseConfig(
            phase=CollectionPhase.INTERACTIVE_EXPLORATION,
            enabled=interactive_config['enabled'],
            timeout=interactive_config['timeout'],
            max_elements=interactive_config['max_elements'],
            interaction_selectors=interactive_config['interaction_selectors']
        )

        # 动态监控阶段
        dynamic_config = self.config['phases']['dynamic_monitoring']
        configs[CollectionPhase.DYNAMIC_MONITORING] = PhaseConfig(
            phase=CollectionPhase.DYNAMIC_MONITORING,
            enabled=dynamic_config['enabled'],
            timeout=dynamic_config['timeout']
        )

        return configs

    async def collect_all_phases(self, page) -> Dict[CollectionPhase, CollectionResult]:
        """采集所有阶段"""
        results = {}

        try:
            # 静态分析阶段
            if self.phase_configs[CollectionPhase.STATIC_ANALYSIS].enabled:
                static_result = await self.collect_phase(page, CollectionPhase.STATIC_ANALYSIS)
                results[CollectionPhase.STATIC_ANALYSIS] = static_result
                self.collection_history.append(static_result)

            # 动态监控阶段
            if self.phase_configs[CollectionPhase.DYNAMIC_MONITORING].enabled:
                dynamic_result = await self.collect_phase(page, CollectionPhase.DYNAMIC_MONITORING)
                results[CollectionPhase.DYNAMIC_MONITORING] = dynamic_result
                self.collection_history.append(dynamic_result)

            # 交互式探索阶段
            if self.phase_configs[CollectionPhase.INTERACTIVE_EXPLORATION].enabled:
                interactive_result = await self.collect_phase(page, CollectionPhase.INTERACTIVE_EXPLORATION)
                results[CollectionPhase.INTERACTIVE_EXPLORATION] = interactive_result
                self.collection_history.append(interactive_result)

            # 更新统计信息
            await self._update_statistics(results)

            logger.info(f"所有阶段采集完成: {len(results)} 个阶段")

        except Exception as e:
            logger.error(f"分阶段采集失败: {e}")

        return results

    async def collect_phase(self, page, phase: CollectionPhase) -> CollectionResult:
        """采集指定阶段"""
        if phase not in self.strategies:
            raise ValueError(f"不支持的阶段: {phase}")

        config = self.phase_configs.get(phase)
        if not config or not config.enabled:
            logger.warning(f"阶段未启用: {phase}")
            return CollectionResult(phase=phase, success=False, errors=[f"阶段未启用: {phase}"])

        logger.info(f"开始采集阶段: {phase}")

        # 使用重试处理器执行采集
        result = await self.retry_handler.execute_with_retry(
            self.strategies[phase].collect,
            f"collect_{phase.value}",
            operation_args=(page, config)
        )

        return result

    async def _update_statistics(self, results: Dict[CollectionPhase, CollectionResult]):
        """更新统计信息"""
        self.stats['total_collections'] += len(results)

        successful_results = [r for r in results.values() if r.success]
        failed_results = [r for r in results.values() if not r.success]

        self.stats['successful_collections'] = len(successful_results)
        self.stats['failed_collections'] = len(failed_results)

        # 计算总元素和关系数量
        total_elements = sum(len(r.elements) for r in results.values())
        total_relationships = sum(len(r.relationships) for r in results.values())

        self.stats['total_elements'] = total_elements
        self.stats['total_relationships'] = total_relationships

        # 计算平均采集时间
        total_time = sum(r.duration for r in results.values())
        self.stats['average_collection_time'] = total_time / len(results) if results else 0

    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        stats['collection_history_size'] = len(self.collection_history)
        stats['enabled_phases'] = [phase.value for phase, config in self.phase_configs.items() if config.enabled]
        return stats

    def get_collection_history(self, phase: CollectionPhase = None) -> List[CollectionResult]:
        """获取采集历史"""
        if phase:
            return [r for r in self.collection_history if r.phase == phase]
        return self.collection_history.copy()

    def clear_cache(self):
        """清理缓存"""
        self.collection_history.clear()
        self.stats = {
            'total_collections': 0,
            'successful_collections': 0,
            'failed_collections': 0,
            'total_elements': 0,
            'total_relationships': 0,
            'average_collection_time': 0.0
        }

        # 清理重试处理器缓存
        self.retry_handler.clear_cache()

        # 清理动态监控器缓存
        self.dynamic_monitor.clear_cache()

        logger.info("分阶段采集器缓存已清理")

# 使用示例
"""
async def example_usage():
    # 初始化分阶段采集器
    config = {
        'phases': {
            'static_analysis': {
                'enabled': True,
                'timeout': 30.0,
                'max_elements': 1000,
                'priorities': ['interactive', 'button', 'link', 'input']
            },
            'interactive_exploration': {
                'enabled': True,
                'timeout': 60.0,
                'max_elements': 500,
                'interaction_selectors': ['button', 'input', 'a']
            }
        }
    }

    collector = PhaseCollector(config)

    # 采集所有阶段
    results = await collector.collect_all_phases(page)

    # 输出结果
    for phase, result in results.items():
        print(f"阶段 {phase}: {len(result.elements)} 个元素, {len(result.relationships)} 个关系")

    # 获取统计信息
    stats = collector.get_statistics()
    print(f"统计信息: {stats}")

    # 获取采集历史
    history = collector.get_collection_history()
    print(f"采集历史: {len(history)} 条记录")

    # 清理缓存
    collector.clear_cache()
"""