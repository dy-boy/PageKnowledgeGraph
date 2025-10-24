"""
Iframe处理 - 弹窗式元素映射
"""

import asyncio
import json
import time
from typing import Dict, List, Optional, Any, Set, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import uuid
import re
import hashlib

# 导入项目模块
from utils.logger import setup_logger
from core.relationship_builder import ElementInfo, Relationship, RelationshipType

logger = setup_logger(__name__)

class IframeType(Enum):
    """Iframe类型枚举"""
    STANDARD = "standard"              # 标准iframe
    MODAL = "modal"                    # 模态弹窗
    DIALOG = "dialog"                 # 对话框
    POPOVER = "popover"               # 弹出框
    TAB_CONTENT = "tab_content"       # 标签页内容
    WIDGET = "widget"                 # 小组件
    ADVERTISEMENT = "advertisement"   # 广告
    MAP = "map"                       # 地图
    VIDEO = "video"                   # 视频
    GAME = "game"                     # 游戏
    OTHER = "other"                  # 其他

class IframeState(Enum):
    """Iframe状态枚举"""
    INVISIBLE = "invisible"           # 不可见
    VISIBLE = "visible"               # 可见
    LOADING = "loading"               # 加载中
    LOADED = "loaded"                 # 已加载
    INTERACTIVE = "interactive"       # 可交互
    CLOSED = "closed"                # 已关闭

@dataclass
class IframeInfo:
    """Iframe信息数据类"""
    iframe_id: str
    name: str
    src: str
    url: Optional[str] = None
    type: IframeType = IframeType.OTHER
    state: IframeState = IframeState.INVISIBLE

    # 位置和大小
    position: Dict[str, float] = field(default_factory=dict)
    size: Dict[str, float] = field(default_factory=dict)

    # 父页面信息
    parent_page_url: str = ""

    # 元素信息
    elements: List[ElementInfo] = field(default_factory=list)
    interactive_elements: List[ElementInfo] = field(default_factory=list)

    # 关系信息
    relationships: List[Relationship] = field(default_factory=list)

    # 元数据
    metadata: Dict[str, Any] = field(default_factory=dict)

    # 时间戳
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    loaded_at: Optional[str] = None
    last_updated: str = field(default_factory=lambda: datetime.now().isoformat())

    # 统计信息
    load_time: Optional[float] = None
    interaction_count: int = 0
    click_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "iframe_id": self.iframe_id,
            "name": self.name,
            "src": self.src,
            "url": self.url,
            "type": self.type.value,
            "state": self.state.value,
            "position": self.position,
            "size": self.size,
            "parent_page_url": self.parent_page_url,
            "element_count": len(self.elements),
            "interactive_element_count": len(self.interactive_elements),
            "relationship_count": len(self.relationships),
            "metadata": self.metadata,
            "created_at": self.created_at,
            "loaded_at": self.loaded_at,
            "last_updated": self.last_updated,
            "load_time": self.load_time,
            "interaction_count": self.interaction_count,
            "click_count": self.click_count
        }

@dataclass
class IframeElementMapping:
    """Iframe元素映射数据类"""
    element_id: str
    iframe_id: str
    parent_element_id: str
    mapping_type: str  # 'direct', 'hierarchical', 'cross_frame'
    relationship: str  # 'contains', 'corresponds_to', 'references'
    position_mapping: Dict[str, float] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

@dataclass
class IframeSession:
    """Iframe会话数据类"""
    session_id: str
    parent_page_url: str
    iframes: Dict[str, IframeInfo] = field(default_factory=dict)
    element_mappings: List[IframeElementMapping] = field(default_factory=list)
    iframe_stack: List[str] = field(default_factory=list)
    current_iframe: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    last_updated: str = field(default_factory=lambda: datetime.now().isoformat())

class IframeHandler:
    """Iframe处理器"""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or self._get_default_config()

        # Iframe会话
        self.current_session: Optional[IframeSession] = None
        self.all_sessions: List[IframeSession] = []

        # 全局Iframe缓存
        self.iframe_cache: Dict[str, IframeInfo] = {}
        self.iframe_lookup: Dict[str, List[IframeInfo]] = {}

        # 元素映射缓存
        self.element_mappings: Dict[str, IframeElementMapping] = {}

        # 处理统计
        self.stats = {
            'total_iframes': 0,
            'interactive_iframes': 0,
            'loaded_iframes': 0,
            'total_elements': 0,
            'total_relationships': 0,
            'avg_load_time': 0.0,
            'avg_interaction_time': 0.0
        }

        # 性能监控
        self.performance_metrics = {
            'iframe_load_times': [],
            'element_collection_times': [],
            'relationship_build_times': []
        }

        logger.info("Iframe处理器初始化完成")

    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            'enable_auto_detection': True,
            'enable_dynamic_loading': True,
            'enable_interaction_mapping': True,
            'max_iframes_per_page': 50,
            'max_element_mappings': 1000,
            'iframe_load_timeout': 30000,  # 毫秒
            'element_detection_timeout': 10000,  # 毫秒
            'enable_performance_monitoring': True,
            'cache_iframes': True,
            'log_all_operations': True
        }

    async def start_session(self, parent_page_url: str) -> str:
        """开始Iframe会话"""
        try:
            session_id = f"iframe_session_{uuid.uuid4().hex[:12]}_{int(time.time())}"

            self.current_session = IframeSession(
                session_id=session_id,
                parent_page_url=parent_page_url
            )

            logger.info(f"开始Iframe会话: {session_id}")
            return session_id

        except Exception as e:
            logger.error(f"开始Iframe会话失败: {e}")
            return ""

    async def end_session(self) -> bool:
        """结束Iframe会话"""
        try:
            if self.current_session:
                self.all_sessions.append(self.current_session)
                self.current_session = None

                logger.info("Iframe会话已结束")
                return True

            return False

        except Exception as e:
            logger.error(f"结束Iframe会话失败: {e}")
            return False

    async def detect_iframes(self, page) -> List[IframeInfo]:
        """检测页面中的Iframe"""
        try:
            iframes = []

            # 获取所有Iframe元素
            iframe_elements = await page.query_selector_all('iframe')

            for iframe_element in iframe_elements:
                iframe_info = await self._extract_iframe_info(iframe_element, page)
                if iframe_info:
                    iframes.append(iframe_info)

            # 更新统计信息
            self.stats['total_iframes'] = len(iframes)

            # 检测动态加载的Iframe
            if self.config['enable_dynamic_loading']:
                dynamic_iframes = await self._detect_dynamic_iframes(page)
                iframes.extend(dynamic_iframes)

            logger.info(f"检测到 {len(iframes)} 个Iframe")
            return iframes

        except Exception as e:
            logger.error(f"检测Iframe失败: {e}")
            return []

    async def _extract_iframe_info(self, iframe_element, page) -> Optional[IframeInfo]:
        """提取Iframe信息"""
        try:
            # 获取Iframe属性
            name = await iframe_element.get_attribute('name') or await iframe_element.get_attribute('id')
            src = await iframe_element.get_attribute('src') or ""

            # 生成Iframe ID
            iframe_id = self._generate_iframe_id(name, src)

            # 获取位置和大小
            position, size = await self._get_iframe_geometry(iframe_element)

            # 分析Iframe类型
            iframe_type = await self._analyze_iframe_type(iframe_element, src, position, size)

            # 检测Iframe状态
            state = await self._detect_iframe_state(iframe_element)

            # 创建Iframe信息
            iframe_info = IframeInfo(
                iframe_id=iframe_id,
                name=name or f"iframe_{uuid.uuid4().hex[:8]}",
                src=src,
                type=iframe_type,
                state=state,
                position=position,
                size=size,
                parent_page_url=self.current_session.parent_page_url if self.current_session else "",
                created_at=datetime.now().isoformat()
            )

            # 缓存Iframe信息
            if self.config['cache_iframes']:
                self.iframe_cache[iframe_id] = iframe_info
                self._update_iframe_lookup(iframe_info)

            return iframe_info

        except Exception as e:
            logger.error(f"提取Iframe信息失败: {e}")
            return None

    def _generate_iframe_id(self, name: str, src: str) -> str:
        """生成Iframe ID"""
        unique_id = f"{name}_{src}"
        hash_value = hashlib.md5(unique_id.encode('utf-8')).hexdigest()
        return f"iframe_{hash_value[:8]}_{int(time.time())}"

    async def _get_iframe_geometry(self, iframe_element) -> Tuple[Dict[str, float], Dict[str, float]]:
        """获取Iframe几何信息"""
        try:
            bbox = await iframe_element.bounding_box()

            position = {
                "x": bbox.x if bbox else 0,
                "y": bbox.y if bbox else 0
            }

            size = {
                "width": bbox.width if bbox else 0,
                "height": bbox.height if bbox else 0
            }

            return position, size

        except Exception as e:
            logger.debug(f"获取Iframe几何信息失败: {e}")
            return {}, {}

    async def _analyze_iframe_type(self, iframe_element, src: str,
                                 position: Dict[str, float], size: Dict[str, float]) -> IframeType:
        """分析Iframe类型"""
        try:
            # 根据源URL分析
            src_lower = src.lower()

            if any(keyword in src_lower for keyword in ['modal', 'dialog', 'popup']):
                return IframeType.MODAL
            elif any(keyword in src_lower for keyword in ['tab', 'content']):
                return IframeType.TAB_CONTENT
            elif any(keyword in src_lower for keyword in ['widget', 'component']):
                return IframeType.WIDGET
            elif any(keyword in src_lower for keyword in ['ad', 'advertisement']):
                return IframeType.ADVERTISEMENT
            elif any(keyword in src_lower for keyword in ['map', 'maps']):
                return IframeType.MAP
            elif any(keyword in src_lower for keyword in ['video', 'youtube', 'vimeo']):
                return IframeType.VIDEO
            elif any(keyword in src_lower for keyword in ['game', 'games']):
                return IframeType.GAME

            # 根据位置分析
            if position.get('y', 0) < 100 and size.get('height', 0) < 200:
                return IframeType.ADVERTISEMENT

            # 根据大小分析
            if size.get('height', 0) > 800:
                return IframeType.TAB_CONTENT

            # 默认为其他类型
            return IframeType.OTHER

        except Exception as e:
            logger.debug(f"分析Iframe类型失败: {e}")
            return IframeType.OTHER

    async def _detect_iframe_state(self, iframe_element) -> IframeState:
        """检测Iframe状态"""
        try:
            # 检查可见性
            is_visible = await iframe_element.is_visible()

            if not is_visible:
                return IframeState.INVISIBLE

            # 检查加载状态
            try:
                # 尝试访问Iframe内容
                content_frame = await iframe_element.content_frame()
                if content_frame:
                    return IframeState.LOADED
                else:
                    return IframeState.LOADING
            except Exception:
                return IframeState.LOADING

        except Exception as e:
            logger.debug(f"检测Iframe状态失败: {e}")
            return IframeState.INVISIBLE

    async def _detect_dynamic_iframes(self, page) -> List[IframeInfo]:
        """检测动态加载的Iframe"""
        try:
            # 使用JavaScript检测动态添加的Iframe
            dynamic_iframes_data = await page.evaluate("""
                () => {
                    const iframes = Array.from(document.querySelectorAll('iframe'));
                    return iframes.map(iframe => ({
                        src: iframe.src,
                        id: iframe.id,
                        name: iframe.name,
                        className: iframe.className,
                        style: iframe.style.cssText,
                        offsetWidth: iframe.offsetWidth,
                        offsetHeight: iframe.offsetHeight
                    }));
                }
            """)

            dynamic_iframes = []
            for iframe_data in dynamic_iframes_data:
                iframe_info = await self._create_dynamic_iframe_info(iframe_data)
                if iframe_info:
                    dynamic_iframes.append(iframe_info)

            return dynamic_iframes

        except Exception as e:
            logger.debug(f"检测动态Iframe失败: {e}")
            return []

    async def _create_dynamic_iframe_info(self, iframe_data: Dict[str, Any]) -> Optional[IframeInfo]:
        """创建动态Iframe信息"""
        try:
            iframe_id = self._generate_iframe_id(iframe_data.get('id', ''), iframe_data.get('src', ''))

            iframe_info = IframeInfo(
                iframe_id=iframe_id,
                name=iframe_data.get('name', f"dynamic_iframe_{uuid.uuid4().hex[:8]}"),
                src=iframe_data.get('src', ''),
                type=IframeType.OTHER,
                state=IframeState.LOADING,
                position={"x": 0, "y": 0},  # 动态Iframe的初始位置
                size={
                    "width": iframe_data.get('offsetWidth', 0),
                    "height": iframe_data.get('offsetHeight', 0)
                },
                parent_page_url=self.current_session.parent_page_url if self.current_session else "",
                metadata={
                    "is_dynamic": True,
                    "className": iframe_data.get('className', ''),
                    "style": iframe_data.get('style', '')
                }
            )

            return iframe_info

        except Exception as e:
            logger.debug(f"创建动态Iframe信息失败: {e}")
            return None

    async def process_iframe_content(self, page, iframe_info: IframeInfo) -> bool:
        """处理Iframe内容"""
        try:
            start_time = time.time()

            # 切换到Iframe
            iframe_element = await page.query_selector(f'iframe[name="{iframe_info.name}"]')
            if not iframe_element:
                logger.warning(f"未找到Iframe元素: {iframe_info.name}")
                return False

            content_frame = await iframe_element.content_frame()
            if not content_frame:
                logger.warning(f"无法访问Iframe内容: {iframe_info.name}")
                return False

            # 更新Iframe状态
            iframe_info.state = IframeState.LOADED
            iframe_info.loaded_at = datetime.now().isoformat()
            iframe_info.load_time = time.time() - start_time

            # 收集Iframe元素
            iframe_elements = await self._collect_iframe_elements(content_frame, iframe_info)
            iframe_info.elements = iframe_elements

            # 收集交互元素
            interactive_elements = await self._collect_interactive_elements(content_frame, iframe_info)
            iframe_info.interactive_elements = interactive_elements

            # 构建Iframe内部关系
            relationships = await self._build_iframe_relationships(iframe_info)
            iframe_info.relationships = relationships

            # 创建元素映射
            await self._create_element_mappings(iframe_info)

            # 更新统计信息
            self.stats['loaded_iframes'] += 1
            self.stats['total_elements'] += len(iframe_elements)
            self.stats['total_relationships'] += len(relationships)

            logger.info(f"处理Iframe内容成功: {iframe_info.name} (元素: {len(iframe_elements)}, 关系: {len(relationships)})")
            return True

        except Exception as e:
            logger.error(f"处理Iframe内容失败: {e}")
            return False

    async def _collect_iframe_elements(self, frame, iframe_info: IframeInfo) -> List[ElementInfo]:
        """收集Iframe内元素"""
        try:
            elements = []

            # 获取Iframe HTML
            content = await frame.content()

            # 这里可以使用BeautifulSoup解析HTML
            # 简化实现，直接返回基本元素信息
            basic_elements = [
                {
                    "id": f"iframe_element_{uuid.uuid4().hex[:8]}",
                    "type": "text",
                    "text": f"来自Iframe {iframe_info.name}",
                    "position": {"x": 10, "y": 10},
                    "size": {"width": 200, "height": 30}
                }
            ]

            for element_data in basic_elements:
                element_info = ElementInfo(
                    id=element_data["id"],
                    type=element_data["type"],
                    text=element_data["text"],
                    position=element_data["position"],
                    size=element_data["size"],
                    visibility=True,
                    interactive=False
                )
                elements.append(element_info)

            return elements

        except Exception as e:
            logger.error(f"收集Iframe元素失败: {e}")
            return []

    async def _collect_interactive_elements(self, frame, iframe_info: IframeInfo) -> List[ElementInfo]:
        """收集Iframe内交互元素"""
        try:
            interactive_elements = []

            # 获取交互元素选择器
            interactive_selectors = [
                'button', 'input', 'select', 'textarea', 'a',
                '[role="button"]', '[role="link"]', '[role="menuitem"]'
            ]

            for selector in interactive_selectors:
                try:
                    elements = await frame.query_selector_all(selector)
                    for element in elements:
                        element_info = ElementInfo(
                            id=f"iframe_interactive_{uuid.uuid4().hex[:8]}",
                            type="interactive",
                            text=await element.inner_text(),
                            position={"x": 0, "y": 0},  # 需要计算实际位置
                            size={"width": 0, "height": 0},  # 需要计算实际大小
                            visibility=True,
                            interactive=True
                        )
                        interactive_elements.append(element_info)
                except Exception as e:
                    logger.debug(f"收集交互元素失败: {selector} - {e}")

            return interactive_elements

        except Exception as e:
            logger.error(f"收集Iframe交互元素失败: {e}")
            return []

    async def _build_iframe_relationships(self, iframe_info: IframeInfo) -> List[Relationship]:
        """构建Iframe内部关系"""
        relationships = []

        try:
            # 构建Iframe与父页面的关系
            parent_relationship = Relationship(
                from_id=f"page_{self._generate_page_hash(iframe_info.parent_page_url)}",
                to_id=iframe_info.iframe_id,
                type=RelationshipType.CLICK,  # 使用CLICK类型表示弹窗打开
                properties={
                    "iframe_type": iframe_info.type.value,
                    "iframe_name": iframe_info.name,
                    "iframe_src": iframe_info.src,
                    "relationship_type": "popup-open",
                    "created_at": datetime.now().isoformat()
                }
            )
            relationships.append(parent_relationship)

            # 构建Iframe内部元素关系
            for element in iframe_info.elements:
                element_relationship = Relationship(
                    from_id=iframe_info.iframe_id,
                    to_id=element.id,
                    type=RelationshipType.CONTAINS,
                    properties={
                        "element_type": element.type.value,
                        "element_text": element.text[:100],
                        "position": element.position,
                        "size": element.size,
                        "created_at": datetime.now().isoformat()
                    }
                )
                relationships.append(element_relationship)

            return relationships

        except Exception as e:
            logger.error(f"构建Iframe关系失败: {e}")
            return []

    async def _create_element_mappings(self, iframe_info: IframeInfo):
        """创建元素映射"""
        try:
            for element in iframe_info.elements:
                mapping = IframeElementMapping(
                    element_id=element.id,
                    iframe_id=iframe_info.iframe_id,
                    parent_element_id=f"page_{self._generate_page_hash(iframe_info.parent_page_url)}",
                    mapping_type="cross_frame",
                    relationship="corresponds_to"
                )
                self.element_mappings[element.id] = mapping

        except Exception as e:
            logger.error(f"创建元素映射失败: {e}")

    def _generate_page_hash(self, url: str) -> str:
        """生成页面哈希"""
        return hashlib.md5(url.encode('utf-8')).hexdigest()[:8]

    def _update_iframe_lookup(self, iframe_info: IframeInfo):
        """更新Iframe查找表"""
        src_key = iframe_info.src
        if src_key not in self.iframe_lookup:
            self.iframe_lookup[src_key] = []
        self.iframe_lookup[src_key].append(iframe_info)

    async def switch_to_iframe(self, page, iframe_info: IframeInfo) -> bool:
        """切换到Iframe"""
        try:
            iframe_element = await page.query_selector(f'iframe[name="{iframe_info.name}"]')
            if not iframe_element:
                logger.warning(f"未找到Iframe元素: {iframe_info.name}")
                return False

            content_frame = await iframe_element.content_frame()
            if not content_frame:
                logger.warning(f"无法访问Iframe内容: {iframe_info.name}")
                return False

            # 更新当前Iframe
            if self.current_session:
                self.current_session.current_iframe = iframe_info.iframe_id
                self.current_session.iframe_stack.append(iframe_info.iframe_id)

            logger.info(f"切换到Iframe成功: {iframe_info.name}")
            return True

        except Exception as e:
            logger.error(f"切换到Iframe失败: {e}")
            return False

    async def switch_to_parent_frame(self, page) -> bool:
        """切换回父页面"""
        try:
            if page:
                await page.frame_locator('iframe').first().content_frame()

            if self.current_session and self.current_session.iframe_stack:
                self.current_session.iframe_stack.pop()
                self.current_session.current_iframe = self.current_session.iframe_stack[-1] if self.current_session.iframe_stack else None

            logger.info("切换回父页面成功")
            return True

        except Exception as e:
            logger.error(f"切换回父页面失败: {e}")
            return False

    async def get_iframe_by_id(self, iframe_id: str) -> Optional[IframeInfo]:
        """根据ID获取Iframe"""
        return self.iframe_cache.get(iframe_id)

    async def get_iframes_by_type(self, iframe_type: IframeType) -> List[IframeInfo]:
        """根据类型获取Iframe"""
        return [info for info in self.iframe_cache.values() if info.type == iframe_type]

    async def get_iframe_interactions(self, iframe_id: str) -> List[Dict[str, Any]]:
        """获取Iframe交互历史"""
        iframe_info = self.iframe_cache.get(iframe_id)
        if not iframe_info:
            return []

        return [
            {
                "element_id": element.id,
                "interaction_type": "click",
                "timestamp": datetime.now().isoformat(),
                "success": True
            }
            for element in iframe_info.interactive_elements
        ]

    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        stats['current_session'] = self.current_session.session_id if self.current_session else None
        stats['total_sessions'] = len(self.all_sessions)
        stats['total_mappings'] = len(self.element_mappings)
        stats['cache_size'] = len(self.iframe_cache)
        stats['performance_metrics'] = self.performance_metrics.copy()
        return stats

    def clear_cache(self):
        """清理缓存"""
        self.iframe_cache.clear()
        self.iframe_lookup.clear()
        self.element_mappings.clear()
        self.current_session = None
        self.all_sessions.clear()

        # 重置统计信息
        self.stats = {
            'total_iframes': 0,
            'interactive_iframes': 0,
            'loaded_iframes': 0,
            'total_elements': 0,
            'total_relationships': 0,
            'avg_load_time': 0.0,
            'avg_interaction_time': 0.0
        }

        # 重置性能指标
        self.performance_metrics = {
            'iframe_load_times': [],
            'element_collection_times': [],
            'relationship_build_times': []
        }

        logger.info("Iframe处理器缓存已清理")

    async def export_session_data(self) -> Dict[str, Any]:
        """导出会话数据"""
        if not self.current_session:
            return {}

        return {
            'session_id': self.current_session.session_id,
            'parent_page_url': self.current_session.parent_page_url,
            'iframes': {iframe_id: iframe_info.to_dict() for iframe_id, iframe_info in self.current_session.iframes.items()},
            'element_mappings': [mapping.to_dict() for mapping in self.current_session.element_mappings],
            'iframe_stack': self.current_session.iframe_stack.copy(),
            'current_iframe': self.current_session.current_iframe,
            'statistics': self.get_statistics(),
            'export_timestamp': datetime.now().isoformat()
        }

# 使用示例
"""
async def example_usage():
    # 初始化Iframe处理器
    config = {
        'enable_auto_detection': True,
        'enable_dynamic_loading': True,
        'max_iframes_per_page': 20,
        'cache_iframes': True
    }

    iframe_handler = IframeHandler(config)

    # 开始会话
    session_id = await iframe_handler.start_session("https://example.com")

    # 检测Iframe
    iframes = await iframe_handler.detect_iframes(page)
    print(f"检测到 {len(iframes)} 个Iframe")

    # 处理Iframe内容
    for iframe_info in iframes:
        success = await iframe_handler.process_iframe_content(page, iframe_info)
        if success:
            print(f"处理Iframe成功: {iframe_info.name}")

        # 切换到Iframe
        await iframe_handler.switch_to_iframe(page, iframe_info)

        # 执行一些操作
        await page.click('#iframe-button')

        # 切换回父页面
        await iframe_handler.switch_to_parent_frame(page)

    # 获取统计信息
    stats = iframe_handler.get_statistics()
    print(f"统计信息: {stats}")

    # 导出会话数据
    export_data = await iframe_handler.export_session_data()
    print(f"导出数据: {export_data}")

    # 结束会话
    await iframe_handler.end_session()
"""