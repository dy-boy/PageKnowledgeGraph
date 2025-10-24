"""
页面去重和回溯算法实现
"""

import asyncio
import hashlib
import json
import time
import re
from typing import Dict, List, Optional, Set, Tuple, Any
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import uuid
import math

# 导入项目模块
from utils.logger import setup_logger
from core.relationship_builder import ElementInfo

logger = setup_logger(__name__)

class PageState(Enum):
    """页面状态枚举"""
    UNVISITED = "unvisited"
    VISITING = "visiting"
    VISITED = "visited"
    DUPLICATE = "duplicate"
    BACKTRACKING = "backtracking"
    ERROR = "error"

class FingerprintType(Enum):
    """指纹类型枚举"""
    URL_ONLY = "url_only"
    TITLE_CONTENT = "title_content"
    DOM_STRUCTURE = "dom_structure"
    HASH_SUMMARY = "hash_summary"
    FULL_CONTENT = "full_content"

@dataclass
class PageFingerprint:
    """页面指纹数据类"""
    url: str
    fingerprint_id: str
    fingerprint_type: FingerprintType
    fingerprint_value: str
    content_hash: str
    title: str
    size_info: Dict[str, int]
    element_count: int
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    visit_count: int = 0
    last_visited: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "url": self.url,
            "fingerprint_id": self.fingerprint_id,
            "fingerprint_type": self.fingerprint_type.value,
            "fingerprint_value": self.fingerprint_value,
            "content_hash": self.content_hash,
            "title": self.title,
            "size_info": self.size_info,
            "element_count": self.element_count,
            "created_at": self.created_at,
            "visit_count": self.visit_count,
            "last_visited": self.last_visited
        }

@dataclass
class PageInfo:
    """页面信息数据类"""
    url: str
    page_id: str
    state: PageState
    fingerprint: Optional[PageFingerprint] = None
    elements: List[ElementInfo] = field(default_factory=list)
    links: List[str] = field(default_factory=list)
    interactions: List[Dict[str, Any]] = field(default_factory=list)
    visit_history: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    last_visited: str = field(default_factory=lambda: datetime.now().isoformat())
    depth: int = 0
    parent_url: Optional[str] = None
    children: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "url": self.url,
            "page_id": self.page_id,
            "state": self.state.value,
            "fingerprint": self.fingerprint.to_dict() if self.fingerprint else None,
            "element_count": len(self.elements),
            "link_count": len(self.links),
            "interaction_count": len(self.interactions),
            "visit_history": self.visit_history,
            "created_at": self.created_at,
            "last_visited": self.last_visited,
            "depth": self.depth,
            "parent_url": self.parent_url,
            "children": self.children
        }

class PageDeduplicator:
    """页面去重和回溯器"""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or self._get_default_config()

        # 页面指纹缓存
        self.fingerprints: Dict[str, PageFingerprint] = {}
        self.fingerprint_lookup: Dict[str, List[PageFingerprint]] = {}

        # 页面信息缓存
        self.pages: Dict[str, PageInfo] = {}
        self.page_id_lookup: Dict[str, PageInfo] = {}  # URL -> PageInfo

        # 访问状态
        self.visited_urls: Set[str] = set()
        self.visiting_urls: Set[str] = set()
        self.current_path: List[str] = []

        # 回溯相关
        self.max_depth = self.config.get('max_depth', 5)
        self.max_pages = self.config.get('max_pages', 100)
        self.max_path_length = self.config.get('max_path_length', 20)

        # 指纹计算相关
        self.fingerprint_strategies = {
            FingerprintType.URL_ONLY: self._calculate_url_fingerprint,
            FingerprintType.TITLE_CONTENT: self._calculate_title_content_fingerprint,
            FingerprintType.DOM_STRUCTURE: self._calculate_dom_structure_fingerprint,
            FingerprintType.HASH_SUMMARY: self._calculate_hash_summary_fingerprint,
            FingerprintType.FULL_CONTENT: self._calculate_full_content_fingerprint
        }

        # 性能监控
        self.performance_metrics = {
            'fingerprint_calculations': 0,
            'duplicate_detections': 0,
            'backtrack_operations': 0,
            'pages_processed': 0
        }

        logger.info("页面去重器初始化完成")

    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            'max_depth': 5,
            'max_pages': 100,
            'max_path_length': 20,
            'fingerprint_type': FingerprintType.HASH_SUMMARY.value,
            'duplicate_threshold': 0.95,  # 相似度阈值
            'backtrack_on_cycle': True,
            'backtrack_on_dead_end': True,
            'enable_performance_monitoring': True,
            'fingerprint_cache_size': 1000,
            'bfs_mode': True  # 使用BFS模式进行页面发现
        }

    async def process_page(self, page, start_url: str, current_depth: int = 0) -> Tuple[Optional[PageInfo], Optional[str]]:
        """处理页面，返回页面信息和可能的回溯URL"""
        try:
            # 获取页面信息
            page_url = page.url
            title = await page.title()
            content = await page.content()

            logger.info(f"处理页面: {page_url} (深度: {current_depth})")

            # 计算页面指纹
            fingerprint = await self._calculate_page_fingerprint(page, page_url, title, content)

            # 检查重复
            is_duplicate, duplicate_info = await self._check_duplicate(fingerprint)

            if is_duplicate:
                self.performance_metrics['duplicate_detections'] += 1
                logger.info(f"检测到重复页面: {page_url} -> {duplicate_info.original_url}")

                # 更新指纹访问次数
                self.fingerprints[fingerprint.fingerprint_id].visit_count += 1
                self.fingerprints[fingerprint.fingerprint_id].last_visited = datetime.now().isoformat()

                # 返回重复页面信息
                page_info = PageInfo(
                    url=page_url,
                    page_id=f"page_{uuid.uuid4().hex[:8]}",
                    state=PageState.DUPLICATE,
                    fingerprint=fingerprint,
                    visit_history=[page_url]
                )
                return page_info, None

            # 检查循环和深度限制
            should_backtrack = await self._should_backtrack(page_url, current_depth, fingerprint)

            if should_backtrack:
                backtrack_url = await self._perform_backtrack(current_depth)
                self.performance_metrics['backtrack_operations'] += 1
                return None, backtrack_url

            # 创建页面信息
            page_info = PageInfo(
                url=page_url,
                page_id=f"page_{uuid.uuid4().hex[:8]}",
                state=PageState.VISITING,
                fingerprint=fingerprint,
                depth=current_depth,
                parent_url=self.current_path[-1] if self.current_path else start_url,
                visit_history=self.current_path.copy() + [page_url]
            )

            # 保存页面信息
            self.pages[page_info.page_id] = page_info
            self.page_id_lookup[page_url] = page_info
            self.visited_urls.add(page_url)

            # 更新当前路径
            self.current_path.append(page_url)
            page_info.visit_history = self.current_path.copy()

            # 更新性能指标
            self.performance_metrics['pages_processed'] += 1

            logger.info(f"页面处理成功: {page_url} (ID: {page_info.page_id})")
            return page_info, None

        except Exception as e:
            logger.error(f"处理页面失败: {e}")
            return None, None

    async def _calculate_page_fingerprint(self, page, url: str, title: str, content: str) -> PageFingerprint:
        """计算页面指纹"""
        try:
            fingerprint_type = FingerprintType(self.config['fingerprint_type'])

            # 使用对应的指纹计算策略
            fingerprint_func = self.fingerprint_strategies[fingerprint_type]
            fingerprint_value = await fingerprint_func(page, url, title, content)

            # 计算内容哈希
            content_hash = hashlib.md5(content.encode('utf-8')).hexdigest()

            # 收集页面大小信息
            size_info = await self._get_page_size_info(page, content)

            # 统计元素数量
            element_count = len(re.findall(r'<[^>]+>', content))

            # 创建指纹
            fingerprint = PageFingerprint(
                url=url,
                fingerprint_id=f"fingerprint_{uuid.uuid4().hex[:12]}",
                fingerprint_type=fingerprint_type,
                fingerprint_value=fingerprint_value,
                content_hash=content_hash,
                title=title,
                size_info=size_info,
                element_count=element_count
            )

            # 缓存指纹
            self._cache_fingerprint(fingerprint)

            # 更新性能指标
            self.performance_metrics['fingerprint_calculations'] += 1

            return fingerprint

        except Exception as e:
            logger.error(f"计算页面指纹失败: {e}")
            # 返回基础指纹
            return self._create_basic_fingerprint(url, title, content)

    def _create_basic_fingerprint(self, url: str, title: str, content: str) -> PageFingerprint:
        """创建基础指纹"""
        content_hash = hashlib.md5(content.encode('utf-8')).hexdigest()

        return PageFingerprint(
            url=url,
            fingerprint_id=f"basic_{uuid.uuid4().hex[:12]}",
            fingerprint_type=FingerprintType.URL_ONLY,
            fingerprint_value=url,
            content_hash=content_hash,
            title=title,
            size_info={"total_length": len(content)},
            element_count=0
        )

    async def _calculate_url_fingerprint(self, page, url: str, title: str, content: str) -> str:
        """仅基于URL的指纹"""
        return hashlib.md5(url.encode('utf-8')).hexdigest()

    async def _calculate_title_content_fingerprint(self, page, url: str, title: str, content: str) -> str:
        """基于标题和内容的指纹"""
        # 提取主要文本内容（去除标签和脚本）
        text_content = re.sub(r'<script[^>]*>.*?</script>', '', content, flags=re.DOTALL)
        text_content = re.sub(r'<style[^>]*>.*?</style>', '', text_content, flags=re.DOTALL)
        text_content = re.sub(r'<[^>]+>', ' ', text_content)
        text_content = re.sub(r'\s+', ' ', text_content).strip()

        # 组合标题和文本内容
        combined = f"{title.lower()}:{text_content.lower()}"
        return hashlib.md5(combined.encode('utf-8')).hexdigest()

    async def _calculate_dom_structure_fingerprint(self, page, url: str, title: str, content: str) -> str:
        """基于DOM结构的指纹"""
        try:
            # 使用JavaScript获取DOM结构信息
            dom_structure = await page.evaluate("""
                () => {
                    const elements = Array.from(document.querySelectorAll('*'));
                    return elements.map(el => {
                        return {
                            tag: el.tagName.toLowerCase(),
                            id: el.id,
                            classes: Array.from(el.classList),
                            hasText: el.textContent && el.textContent.trim().length > 0
                        };
                    });
                }
            """)

            # 生成结构指纹
            structure_hash = hashlib.md5(json.dumps(dom_structure, sort_keys=True).encode('utf-8')).hexdigest()
            return structure_hash

        except Exception as e:
            logger.error(f"计算DOM结构指纹失败: {e}")
            return await self._calculate_title_content_fingerprint(page, url, title, content)

    async def _calculate_hash_summary_fingerprint(self, page, url: str, title: str, content: str) -> str:
        """基于哈希摘要的指纹"""
        try:
            # 提取多个特征生成综合指纹
            features = []

            # 1. URL特征
            features.append(url)

            # 2. 标题特征
            features.append(title.lower())

            # 3. 内容长度特征
            features.append(str(len(content)))

            # 4. 标签统计特征
            tag_counts = {}
            for tag in re.findall(r'<([^>]+)', content):
                tag_name = tag.split()[0] if ' ' in tag else tag
                tag_counts[tag_name] = tag_counts.get(tag_name, 0) + 1

            # 5. 主要标签的统计
            main_tags = ['div', 'span', 'a', 'img', 'button', 'input', 'p', 'h1', 'h2', 'h3']
            for tag in main_tags:
                features.append(f"{tag}:{tag_counts.get(tag, 0)}")

            # 生成综合指纹
            combined = ':'.join(features)
            return hashlib.md5(combined.encode('utf-8')).hexdigest()

        except Exception as e:
            logger.error(f"计算哈希摘要指纹失败: {e}")
            return await self._calculate_title_content_fingerprint(page, url, title, content)

    async def _calculate_full_content_fingerprint(self, page, url: str, title: str, content: str) -> str:
        """基于完整内容的指纹"""
        # 对内容进行规范化处理
        normalized_content = self._normalize_content(content)
        return hashlib.md5(normalized_content.encode('utf-8')).hexdigest()

    def _normalize_content(self, content: str) -> str:
        """规范化内容"""
        # 移除多余空白字符
        normalized = re.sub(r'\s+', ' ', content)
        # 移除注释
        normalized = re.sub(r'<!--.*?-->', '', normalized, flags=re.DOTALL)
        # 移除内联样式和脚本
        normalized = re.sub(r'<style[^>]*>.*?</style>', '', normalized, flags=re.DOTALL)
        normalized = re.sub(r'<script[^>]*>.*?</script>', '', normalized, flags=re.DOTALL)
        return normalized.strip()

    async def _get_page_size_info(self, page, content: str) -> Dict[str, int]:
        """获取页面大小信息"""
        try:
            return {
                "total_length": len(content),
                "text_length": len(re.sub(r'<[^>]+>', '', content)),
                "tag_count": len(re.findall(r'<[^>]+>', content)),
                "script_count": len(re.findall(r'<script[^>]*>.*?</script>', content, flags=re.DOTALL))
            }
        except Exception as e:
            logger.debug(f"获取页面大小信息失败: {e}")
            return {"total_length": len(content)}

    def _cache_fingerprint(self, fingerprint: PageFingerprint):
        """缓存指纹"""
        # 保存指纹
        self.fingerprints[fingerprint.fingerprint_id] = fingerprint

        # 按指纹值建立索引
        if fingerprint.fingerprint_value not in self.fingerprint_lookup:
            self.fingerprint_lookup[fingerprint.fingerprint_value] = []
        self.fingerprint_lookup[fingerprint.fingerprint_value].append(fingerprint)

        # 限制缓存大小
        if len(self.fingerprints) > self.config['fingerprint_cache_size']:
            self._cleanup_fingerprint_cache()

    def _cleanup_fingerprint_cache(self):
        """清理指纹缓存"""
        if len(self.fingerprints) <= self.config['fingerprint_cache_size']:
            return

        # 按最后访问时间排序，删除最老的指纹
        sorted_fingerprints = sorted(
            self.fingerprints.values(),
            key=lambda x: x.last_visited
        )

        fingerprints_to_remove = sorted_fingerprints[:len(self.fingerprints) - self.config['fingerprint_cache_size']]

        for fingerprint in fingerprints_to_remove:
            # 从主字典删除
            del self.fingerprints[fingerprint.fingerprint_id]

            # 从查找字典删除
            if fingerprint.fingerprint_value in self.fingerprint_lookup:
                self.fingerprint_lookup[fingerprint.fingerprint_value].remove(fingerprint)

    async def _check_duplicate(self, fingerprint: PageFingerprint) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """检查页面是否重复"""
        fingerprint_value = fingerprint.fingerprint_value

        if fingerprint_value not in self.fingerprint_lookup:
            return False, None

        existing_fingerprints = self.fingerprint_lookup[fingerprint_value]

        for existing_fingerprint in existing_fingerprints:
            # 计算相似度（这里使用完全匹配）
            similarity = self._calculate_similarity(fingerprint, existing_fingerprint)

            if similarity >= self.config['duplicate_threshold']:
                return True, {
                    "original_url": existing_fingerprint.url,
                    "fingerprint_id": existing_fingerprint.fingerprint_id,
                    "similarity": similarity,
                    "visit_count": existing_fingerprint.visit_count
                }

        return False, None

    def _calculate_similarity(self, fingerprint1: PageFingerprint, fingerprint2: PageFingerprint) -> float:
        """计算两个指纹的相似度"""
        # 完全匹配
        if fingerprint1.fingerprint_value == fingerprint2.fingerprint_value:
            return 1.0

        # URL相似度
        url_similarity = self._calculate_string_similarity(fingerprint1.url, fingerprint2.url)

        # 标题相似度
        title_similarity = self._calculate_string_similarity(fingerprint1.title, fingerprint2.title)

        # 内容长度相似度
        length_similarity = 1.0 - abs(len(fingerprint1.url) - len(fingerprint2.url)) / max(len(fingerprint1.url), len(fingerprint2.url))

        # 综合相似度
        overall_similarity = (url_similarity * 0.5 + title_similarity * 0.3 + length_similarity * 0.2)

        return overall_similarity

    def _calculate_string_similarity(self, str1: str, str2: str) -> float:
        """计算字符串相似度"""
        # 简单的编辑距离算法
        len1, len2 = len(str1), len(str2)
        max_len = max(len1, len2)

        if max_len == 0:
            return 1.0

        # 计算匹配字符数
        matches = sum(1 for c1, c2 in zip(str1, str2) if c1 == c2)

        return matches / max_len

    async def _should_backtrack(self, url: str, current_depth: int, fingerprint: PageFingerprint) -> bool:
        """判断是否应该回溯"""
        # 检查深度限制
        if current_depth >= self.max_depth:
            logger.info(f"达到最大深度 {self.max_depth}，需要回溯")
            return True

        # 检查页面数限制
        if len(self.visited_urls) >= self.max_pages:
            logger.info(f"达到最大页面数 {self.max_pages}，需要回溯")
            return True

        # 检查路径长度限制
        if len(self.current_path) >= self.max_path_length:
            logger.info(f"达到最大路径长度 {self.max_path_length}，需要回溯")
            return True

        # 检查是否为死胡同（没有可点击的链接）
        if await self._is_dead_end(url):
            logger.info(f"检测到死胡同页面，需要回溯")
            return True

        # 检查是否形成循环
        if self._has_cycle(url):
            logger.info(f"检测到循环，需要回溯")
            return True

        # 检查是否为低质量页面
        if await self._is_low_quality_page(fingerprint):
            logger.info(f"检测到低质量页面，需要回溯")
            return True

        return False

    async def _is_dead_end(self, url: str) -> bool:
        """检查是否为死胡同（没有可点击的链接）"""
        try:
            # 这里可以检查页面的链接数量
            # 简化实现，假设链接少于3个为死胡同
            page_info = self.page_id_lookup.get(url)
            if page_info and len(page_info.links) < 3:
                return True
        except Exception as e:
            logger.debug(f"检查死胡同失败: {e}")

        return False

    def _has_cycle(self, url: str) -> bool:
        """检查是否形成循环"""
        return url in self.current_path

    async def _is_low_quality_page(self, fingerprint: PageFingerprint) -> bool:
        """检查是否为低质量页面"""
        try:
            # 内容过短
            if fingerprint.size_info.get("total_length", 0) < 1000:
                return True

            # 没有主要内容
            if fingerprint.element_count < 10:
                return True

            # 标题为空
            if not fingerprint.title or len(fingerprint.title.strip()) == 0:
                return True

            return False

        except Exception as e:
            logger.debug(f"检查页面质量失败: {e}")
            return False

    async def _perform_backtrack(self, current_depth: int) -> Optional[str]:
        """执行回溯操作"""
        if len(self.current_path) <= 1:
            logger.warning("已经是起始页面，无法回溯")
            return None

        # 移除当前页面
        current_url = self.current_path.pop()
        self.visiting_urls.discard(current_url)

        # 更新页面状态
        if current_url in self.page_id_lookup:
            page_info = self.page_id_lookup[current_url]
            page_info.state = PageState.BACKTRACKING

        logger.info(f"回溯到: {self.current_path[-1] if self.current_path else '起始页面'}")

        return self.current_path[-1] if self.current_path else None

    def get_current_state(self) -> Dict[str, Any]:
        """获取当前状态"""
        return {
            "current_path": self.current_path.copy(),
            "visited_urls_count": len(self.visited_urls),
            "visiting_urls_count": len(self.visiting_urls),
            "pages_count": len(self.pages),
            "fingerprints_count": len(self.fingerprints),
            "current_depth": len(self.current_path),
            "performance_metrics": self.performance_metrics.copy()
        }

    def get_page_info(self, url: str) -> Optional[PageInfo]:
        """获取页面信息"""
        return self.page_id_lookup.get(url)

    def get_all_pages(self) -> List[PageInfo]:
        """获取所有页面信息"""
        return list(self.pages.values())

    def clear_cache(self):
        """清理缓存"""
        self.fingerprints.clear()
        self.fingerprint_lookup.clear()
        self.pages.clear()
        self.page_id_lookup.clear()
        self.visited_urls.clear()
        self.visiting_urls.clear()
        self.current_path.clear()

        # 重置性能指标
        self.performance_metrics = {
            'fingerprint_calculations': 0,
            'duplicate_detections': 0,
            'backtrack_operations': 0,
            'pages_processed': 0
        }

        logger.info("页面去重器缓存已清理")

    async def export_session_data(self) -> Dict[str, Any]:
        """导出会话数据"""
        return {
            "fingerprints": [fp.to_dict() for fp in self.fingerprints.values()],
            "pages": [page.to_dict() for page in self.pages.values()],
            "current_path": self.current_path.copy(),
            "visited_urls": list(self.visited_urls),
            "performance_metrics": self.performance_metrics.copy(),
            "export_timestamp": datetime.now().isoformat()
        }

# 使用示例
"""
async def example_usage():
    # 初始化页面去重器
    config = {
        'max_depth': 3,
        'max_pages': 20,
        'fingerprint_type': FingerprintType.HASH_SUMMARY.value,
        'duplicate_threshold': 0.95
    }

    deduplicator = PageDeduplicator(config)

    # 处理页面
    page_url = "https://example.com"
    page_info, backtrack_url = await deduplicator.process_page(page, page_url)

    if page_info:
        logger.info(f"处理成功: {page_info.url}")
        logger.info(f"页面状态: {page_info.state}")
        logger.info(f"页面深度: {page_info.depth}")
    elif backtrack_url:
        logger.info(f"需要回溯到: {backtrack_url}")

    # 获取当前状态
    state = deduplicator.get_current_state()
    logger.info(f"当前状态: {state}")

    # 导出会话数据
    session_data = await deduplicator.export_session_data()
    logger.info(f"会话数据已导出，包含 {len(session_data['pages'])} 个页面")
"""