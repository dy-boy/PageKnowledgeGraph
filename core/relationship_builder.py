"""
关系构建器 - 实现新的关系模型
"""

import asyncio
import json
import hashlib
import time
from typing import Dict, List, Optional, Any, Set
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import re

# 导入项目模块
from utils.neo4j_client_v3 import Neo4jClient
from utils.logger import setup_logger

logger = setup_logger(__name__)

class RelationshipType(Enum):
    """关系类型枚举"""
    # 包含关系
    CONTAINS = "page-contains"
    PARENT_CHILD = "parent-child"

    # 交互关系
    CLICK = "button-click"
    NAVIGATE = "link-navigate"
    INPUT = "input-value"
    SELECT = "select-option"
    SUBMIT = "form-submit"
    HOVER = "element-hover"
    SCROLL = "page-scroll"

    # 状态关系
    VISIBILITY_CHANGE = "visibility-change"
    STATE_CHANGE = "state-change"
    FOCUS_CHANGE = "focus-change"

    # 弹窗关系
    MODAL_OPEN = "modal-open"
    POPUP_OPEN = "popup-open"
    TAB_SWITCH = "tab-switch"

    # 特殊关系
    DUPLICATE = "page-duplicate"
    REDIRECT = "page-redirect"

class ElementType(Enum):
    """元素类型枚举"""
    TEXT = "text"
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
    DIV = "div"
    CONTAINER = "container"
    OTHER = "other"

@dataclass
class ElementInfo:
    """元素信息数据类"""
    id: str
    type: ElementType
    text: str = ""
    html: str = ""
    position: Dict[str, float] = field(default_factory=dict)
    size: Dict[str, float] = field(default_factory=dict)
    attributes: Dict[str, str] = field(default_factory=dict)
    visibility: bool = True
    interactive: bool = False
    xpath: str = ""
    css_selector: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "type": self.type.value,
            "text": self.text,
            "html": self.html,
            "position": self.position,
            "size": self.size,
            "attributes": self.attributes,
            "visibility": self.visibility,
            "interactive": self.interactive,
            "xpath": self.xpath,
            "css_selector": self.css_selector,
            "created_at": self.created_at
        }

@dataclass
class Relationship:
    """关系数据类"""
    from_id: str
    to_id: str
    type: RelationshipType
    properties: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "from_id": self.from_id,
            "to_id": self.to_id,
            "type": self.type.value,
            "properties": self.properties,
            "created_at": self.created_at
        }

class RelationshipBuilder:
    """关系构建器"""

    def __init__(self, neo4j_client: Neo4jClient):
        self.neo4j_client = neo4j_client
        self.element_id_counter = 0
        self.relationship_id_counter = 0
        self.relationships: List[Relationship] = []
        self.elements: Dict[str, ElementInfo] = {}
        self.page_elements: Dict[str, List[str]] = {}

        # 关系类型配置
        self.relationship_config = {
            RelationshipType.CONTAINS: {
                "description": "页面包含元素",
                "properties": ["element_type", "element_text", "position", "size", "visibility"]
            },
            RelationshipType.CLICK: {
                "description": "点击操作",
                "properties": ["target_url", "element_text", "timestamp", "result"]
            },
            RelationshipType.NAVIGATE: {
                "description": "导航操作",
                "properties": ["from_url", "to_url", "link_text", "timestamp"]
            },
            RelationshipType.INPUT: {
                "description": "输入操作",
                "properties": ["input_value", "input_type", "timestamp", "validation"]
            },
            RelationshipType.SELECT: {
                "description": "选择操作",
                "properties": ["option_value", "option_text", "timestamp"]
            },
            RelationshipType.HOVER: {
                "description": "悬浮操作",
                "properties": ["element_text", "timestamp", "result"]
            },
            RelationshipType.MODAL_OPEN: {
                "description": "弹窗打开",
                "properties": ["modal_title", "modal_content", "trigger_element", "timestamp"]
            },
            RelationshipType.REDIRECT: {
                "description": "页面重定向",
                "properties": ["from_url", "to_url", "redirect_type", "timestamp"]
            }
        }

        logger.info("关系构建器初始化完成")

    def generate_element_id(self, element_type: ElementType, page_url: str) -> str:
        """生成元素ID"""
        self.element_id_counter += 1
        timestamp = int(time.time() * 1000)
        return f"{element_type.value}_{self.element_id_counter}_{hash(page_url) % 10000}_{timestamp}"

    def generate_relationship_id(self) -> str:
        """生成关系ID"""
        self.relationship_id_counter += 1
        return f"rel_{self.relationship_id_counter}"

    async def extract_element_info(self, element, page_url: str) -> ElementInfo:
        """提取元素信息"""
        try:
            # 生成元素ID
            element_type = self._classify_element(element)
            element_id = self.generate_element_id(element_type, page_url)

            # 提取基本信息
            text = await element.inner_text() if hasattr(element, 'inner_text') else ""
            html = await element.inner_html() if hasattr(element, 'inner_html') else ""

            # 提取位置和大小
            position, size = await self._get_element_geometry(element)

            # 提取属性
            attributes = await self._extract_attributes(element)

            # 检查可见性
            visibility = await self._check_visibility(element)

            # 检查交互性
            interactive = await self._check_interactivity(element)

            # 生成XPath和CSS选择器
            xpath = await self._generate_xpath(element)
            css_selector = await self._generate_css_selector(element)

            element_info = ElementInfo(
                id=element_id,
                type=element_type,
                text=text.strip(),
                html=html,
                position=position,
                size=size,
                attributes=attributes,
                visibility=visibility,
                interactive=interactive,
                xpath=xpath,
                css_selector=css_selector
            )

            # 保存元素信息
            self.elements[element_id] = element_info

            return element_info

        except Exception as e:
            logger.error(f"提取元素信息失败: {e}")
            return None

    def _classify_element(self, element) -> ElementType:
        """分类元素类型"""
        tag_name = element.tag_name.lower()

        # 根据标签名分类
        if tag_name == 'button':
            return ElementType.BUTTON
        elif tag_name == 'input':
            input_type = element.get_attribute('type', '').lower()
            if input_type == 'checkbox':
                return ElementType.CHECKBOX
            elif input_type == 'radio':
                return ElementType.RADIO
            else:
                return ElementType.INPUT
        elif tag_name == 'a':
            return ElementType.LINK
        elif tag_name == 'img':
            return ElementType.IMAGE
        elif tag_name == 'video':
            return ElementType.VIDEO
        elif tag_name == 'audio':
            return ElementType.AUDIO
        elif tag_name == 'iframe':
            return ElementType.IFRAME
        elif tag_name == 'select':
            return ElementType.SELECT
        elif tag_name == 'textarea':
            return ElementType.TEXTAREA
        elif tag_name == 'form':
            return ElementType.FORM
        elif tag_name == 'table':
            return ElementType.TABLE
        elif tag_name in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'span', 'div']:
            return ElementType.TEXT
        else:
            return ElementType.OTHER

    async def _get_element_geometry(self, element) -> tuple:
        """获取元素几何信息"""
        try:
            bbox = await element.bounding_box()
            if bbox:
                position = {
                    "x": bbox.x,
                    "y": bbox.y
                }
                size = {
                    "width": bbox.width,
                    "height": bbox.height
                }
                return position, size
        except Exception as e:
            logger.debug(f"获取元素几何信息失败: {e}")

        return {}, {}

    async def _extract_attributes(self, element) -> Dict[str, str]:
        """提取元素属性"""
        try:
            # 获取常用属性
            attributes = {}
            common_attrs = ['id', 'class', 'name', 'type', 'placeholder', 'alt', 'title', 'href', 'src']

            for attr in common_attrs:
                value = await element.get_attribute(attr)
                if value:
                    attributes[attr] = value

            return attributes
        except Exception as e:
            logger.debug(f"提取元素属性失败: {e}")
            return {}

    async def _check_visibility(self, element) -> bool:
        """检查元素可见性"""
        try:
            return await element.is_visible()
        except Exception as e:
            logger.debug(f"检查元素可见性失败: {e}")
            return False

    async def _check_interactivity(self, element) -> bool:
        """检查元素交互性"""
        try:
            # 检查是否可点击
            is_clickable = await element.is_enabled() and await element.is_visible()

            # 检查是否有交互事件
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

    async def _generate_xpath(self, element) -> str:
        """生成XPath"""
        try:
            return await element.evaluate("""
                element => {
                    if (element.id) {
                        return '//*[@id="' + element.id + '"]';
                    }

                    const path = [];
                    let current = element;

                    while (current && current.nodeType === Node.ELEMENT_NODE) {
                        let index = 0;
                        const siblings = current.parentNode ? current.parentNode.children : [];
                        for (let i = 0; i < siblings.length; i++) {
                            if (siblings[i] === current) {
                                index = i + 1;
                                break;
                            }
                        }

                        const tagName = current.tagName.toLowerCase();
                        const pathSegment = index > 1 ? `${tagName}[${index}]` : tagName;
                        path.unshift(pathSegment);

                        current = current.parentNode;
                    }

                    return '/' + path.join('/');
                }
            """)
        except Exception as e:
            logger.debug(f"生成XPath失败: {e}")
            return ""

    async def _generate_css_selector(self, element) -> str:
        """生成CSS选择器"""
        try:
            return await element.evaluate("""
                element => {
                    if (element.id) {
                        return '#' + element.id;
                    }

                    const path = [];
                    let current = element;

                    while (current && current.nodeType === Node.ELEMENT_NODE) {
                        const tagName = current.tagName.toLowerCase();

                        if (current.className) {
                            const classes = current.className.split(' ').join('.');
                            path.unshift(`${classes}.${tagName}`);
                        } else {
                            path.unshift(tagName);
                        }

                        current = current.parentNode;
                    }

                    return path.join(' > ');
                }
            """)
        except Exception as e:
            logger.debug(f"生成CSS选择器失败: {e}")
            return ""

    async def build_contains_relationships(self, page_url: str, elements: List[ElementInfo]):
        """构建包含关系 (page-contains:text->text1)"""
        page_id = f"page_{hash(page_url) % 10000}_{int(time.time() * 1000)}"

        # 保存页面元素映射
        self.page_elements[page_id] = [elem.id for elem in elements]

        # 为每个元素创建包含关系
        for element in elements:
            relationship = Relationship(
                from_id=page_id,
                to_id=element.id,
                type=RelationshipType.CONTAINS,
                properties={
                    "element_type": element.type.value,
                    "element_text": element.text[:100],  # 限制文本长度
                    "element_position": element.position,
                    "element_size": element.size,
                    "element_visibility": element.visibility,
                    "element_interactive": element.interactive,
                    "page_url": page_url,
                    "created_at": datetime.now().isoformat()
                }
            )

            self.relationships.append(relationship)

            # 保存到Neo4j
            await self._save_relationship_to_neo4j(relationship)

    async def build_action_relationships(self, actions: List[Dict[str, Any]]):
        """构建交互关系"""
        for action in actions:
            action_type = action.get('type')
            element_id = action.get('element_id')

            # 根据操作类型确定关系类型
            if action_type == 'click':
                rel_type = RelationshipType.CLICK
            elif action_type == 'navigate':
                rel_type = RelationshipType.NAVIGATE
            elif action_type == 'input':
                rel_type = RelationshipType.INPUT
            elif action_type == 'select':
                rel_type = RelationshipType.SELECT
            elif action_type == 'hover':
                rel_type = RelationshipType.HOVER
            else:
                continue

            # 创建关系
            relationship = Relationship(
                from_id=element_id,
                to_id=f"page_{hash(action.get('target_url', '')) % 10000}_{int(time.time() * 1000)}",
                type=rel_type,
                properties={
                    "action_type": action_type,
                    "target_url": action.get('target_url', ''),
                    "element_text": action.get('element_text', ''),
                    "timestamp": action.get('timestamp', datetime.now().isoformat()),
                    "result": action.get('result', 'success')
                }
            )

            self.relationships.append(relationship)

            # 保存到Neo4j
            await self._save_relationship_to_neo4j(relationship)

    async def build_hierarchy_relationships(self, elements: List[ElementInfo]):
        """构建层级关系 (parent-child)"""
        # 构建DOM树并建立父子关系
        element_tree = await self._build_element_tree(elements)

        # 遍历树结构建立关系
        for parent_id, children in element_tree.items():
            for child_id in children:
                relationship = Relationship(
                    from_id=parent_id,
                    to_id=child_id,
                    type=RelationshipType.PARENT_CHILD,
                    properties={
                        "relationship_type": "parent-child",
                        "created_at": datetime.now().isoformat()
                    }
                )

                self.relationships.append(relationship)

                # 保存到Neo4j
                await self._save_relationship_to_neo4j(relationship)

    async def _build_element_tree(self, elements: List[ElementInfo]) -> Dict[str, List[str]]:
        """构建元素树结构"""
        tree = {}

        # 简化的树构建逻辑
        # 这里可以根据元素的XPath或DOM位置关系来构建更复杂的树结构
        for element in elements:
            if element.id not in tree:
                tree[element.id] = []

        # 根据元素类型和位置建立父子关系
        text_elements = [e for e in elements if e.type == ElementType.TEXT]
        container_elements = [e for e in elements if e.type in [ElementType.DIV, ElementType.CONTAINER]]

        # 文本元素通常包含在容器中
        for text_elem in text_elements:
            for container_elem in container_elements:
                # 简单的位置关系判断
                if (container_elem.position.get('x', 0) <= text_elem.position.get('x', 0) and
                    container_elem.position.get('y', 0) <= text_elem.position.get('y', 0) and
                    container_elem.position.get('x', 0) + container_elem.size.get('width', 0) >= text_elem.position.get('x', 0) + text_elem.size.get('width', 0)):

                    if container_elem.id not in tree:
                        tree[container_elem.id] = []
                    tree[container_elem.id].append(text_elem.id)

        return tree

    async def _save_relationship_to_neo4j(self, relationship: Relationship):
        """保存关系到Neo4j"""
        try:
            # 构建Cypher查询
            query = f"""
            MERGE (a {{id: $from_id}})
            MERGE (b {{id: $to_id}})
            MERGE (a)-[r:RELATIONSHIP {{type: $rel_type, properties: $props}}]->(b)
            RETURN r
            """

            parameters = {
                "from_id": relationship.from_id,
                "to_id": relationship.to_id,
                "rel_type": relationship.type.value,
                "props": relationship.properties
            }

            await self.neo4j_client.execute_query(query, parameters)

        except Exception as e:
            logger.error(f"保存关系到Neo4j失败: {e}")

    async def save_all_relationships(self):
        """保存所有关系到Neo4j"""
        logger.info(f"开始保存 {len(self.relationships)} 个关系到Neo4j")

        try:
            # 创建索引
            await self.neo4j_client.create_indexes()

            # 批量保存关系
            batch_size = 100
            for i in range(0, len(self.relationships), batch_size):
                batch = self.relationships[i:i + batch_size]

                for relationship in batch:
                    await self._save_relationship_to_neo4j(relationship)

                logger.info(f"已保存 {min(i + batch_size, len(self.relationships))} / {len(self.relationships)} 个关系")

            logger.info("所有关系保存完成")

        except Exception as e:
            logger.error(f"批量保存关系失败: {e}")

    async def get_relationship_statistics(self) -> Dict[str, Any]:
        """获取关系统计信息"""
        stats = {
            "total_relationships": len(self.relationships),
            "total_elements": len(self.elements),
            "total_pages": len(self.page_elements),
            "relationship_types": {},
            "element_types": {}
        }

        # 统计关系类型
        for rel in self.relationships:
            rel_type = rel.type.value
            stats["relationship_types"][rel_type] = stats["relationship_types"].get(rel_type, 0) + 1

        # 统计元素类型
        for elem in self.elements.values():
            elem_type = elem.type.value
            stats["element_types"][elem_type] = stats["element_types"].get(elem_type, 0) + 1

        return stats

    def clear_cache(self):
        """清理缓存"""
        self.relationships.clear()
        self.elements.clear()
        self.page_elements.clear()
        self.element_id_counter = 0
        self.relationship_id_counter = 0

        logger.info("关系构建器缓存已清理")

# 使用示例
"""
async def example_usage():
    # 初始化Neo4j客户端
    neo4j_client = Neo4jClient("bolt://localhost:7687", "neo4j", "password")

    # 初始化关系构建器
    relationship_builder = RelationshipBuilder(neo4j_client)

    # 模拟页面元素
    page_url = "https://example.com"
    elements = [...]  # 从页面提取的元素列表

    # 构建包含关系
    await relationship_builder.build_contains_relationships(page_url, elements)

    # 构建交互关系
    actions = [
        {"type": "click", "element_id": "button_1", "target_url": "https://example.com/page2"},
        {"type": "input", "element_id": "input_1", "value": "test"},
    ]
    await relationship_builder.build_action_relationships(actions)

    # 构建层级关系
    await relationship_builder.build_hierarchy_relationships(elements)

    # 保存所有关系
    await relationship_builder.save_all_relationships()

    # 获取统计信息
    stats = await relationship_builder.get_relationship_statistics()
    print(stats)
"""