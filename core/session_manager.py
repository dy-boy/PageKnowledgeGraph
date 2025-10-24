"""
会话管理器 - 多图谱构建支持
"""

import asyncio
import json
import time
from typing import Dict, List, Optional, Any, Set, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import uuid
import re
import os

# 导入项目模块
from utils.neo4j_client_v3 import Neo4jClient
from utils.logger import setup_logger
from core.relationship_builder import RelationshipBuilder, ElementInfo
from core.page_deduplicator import PageDeduplicator
from core.dynamic_monitor import DynamicMonitor
from core.manual_intervention import ManualIntervention

logger = setup_logger(__name__)

class SessionStatus(Enum):
    """会话状态枚举"""
    CREATED = "created"           # 已创建
    ACTIVE = "active"            # 活跃
    PAUSED = "paused"           # 暂停
    COMPLETED = "completed"      # 已完成
    CANCELLED = "cancelled"      # 已取消
    ERROR = "error"             # 错误

class SessionType(Enum):
    """会话类型枚举"""
    STATIC_EXPLORATION = "static_exploration"      # 静态探索
    INTERACTIVE_EXPLORATION = "interactive_exploration"  # 交互式探索
    HYBRID_EXPLORATION = "hybrid_exploration"        # 混合式探索
    MANUAL_EXPLORATION = "manual_exploration"        # 手动探索
    BATCH_PROCESSING = "batch_processing"            # 批量处理

@dataclass
class GraphSession:
    """图会话数据类"""
    session_id: str
    name: str
    session_type: SessionType
    status: SessionStatus
    start_url: str
    start_time: str
    end_time: Optional[str] = None
    neo4j_session_id: Optional[str] = None
    neo4j_transaction: Optional[str] = None

    # 会话配置
    max_depth: int = 5
    max_pages: int = 100
    max_duration: int = 3600  # 秒

    # 统计信息
    pages_collected: int = 0
    elements_collected: int = 0
    relationships_built: int = 0
    operations_performed: int = 0

    # 元数据
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "session_id": self.session_id,
            "name": self.name,
            "session_type": self.session_type.value,
            "status": self.status.value,
            "start_url": self.start_url,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "neo4j_session_id": self.neo4j_session_id,
            "neo4j_transaction": self.neo4j_transaction,
            "max_depth": self.max_depth,
            "max_pages": self.max_pages,
            "max_duration": self.max_duration,
            "pages_collected": self.pages_collected,
            "elements_collected": self.elements_collected,
            "relationships_built": self.relationships_built,
            "operations_performed": self.operations_performed,
            "metadata": self.metadata
        }

@dataclass
class PageNode:
    """页面节点数据类"""
    node_id: str
    url: str
    title: str
    timestamp: str
    depth: int
    elements: List[ElementInfo] = field(default_factory=list)
    relationships: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class SessionMetrics:
    """会话指标数据类"""
    session_id: str
    timestamp: str
    metrics: Dict[str, Any] = field(default_factory=dict)

class SessionManager:
    """会话管理器"""

    def __init__(self, neo4j_client: Neo4jClient, config: Dict[str, Any] = None):
        self.neo4j_client = neo4j_client
        self.config = config or self._get_default_config()

        # 活跃会话
        self.active_sessions: Dict[str, GraphSession] = {}
        self.session_data: Dict[str, PageNode] = {}

        # 会话历史
        self.completed_sessions: List[GraphSession] = []
        self.session_history: List[Dict[str, Any]] = []

        # 统计信息
        self.stats = {
            'total_sessions': 0,
            'active_sessions': 0,
            'completed_sessions': 0,
            'failed_sessions': 0,
            'total_pages': 0,
            'total_elements': 0,
            'total_relationships': 0
        }

        # 性能监控
        self.performance_metrics = {
            'session_creation_time': [],
            'page_collection_time': [],
            'relationship_building_time': [],
            'average_memory_usage': 0,
            'average_cpu_usage': 0
        }

        # 会话锁
        self.session_locks: Dict[str, asyncio.Lock] = {}

        logger.info("会话管理器初始化完成")

    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            'max_concurrent_sessions': 5,
            'session_timeout': 3600,  # 秒
            'cleanup_interval': 300,  # 秒
            'enable_performance_monitoring': True,
            'enable_auto_cleanup': True,
            'save_session_history': True,
            'max_history_size': 100,
            'neo4j_session_timeout': 1800  # 秒
        }

    async def create_session(self, name: str, start_url: str,
                           session_type: SessionType = SessionType.HYBRID_EXPLORATION,
                           config: Dict[str, Any] = None) -> str:
        """创建新会话"""
        try:
            # 生成会话ID
            session_id = f"session_{uuid.uuid4().hex[:12]}_{int(time.time())}"

            # 检查并发会话限制
            if len(self.active_sessions) >= self.config['max_concurrent_sessions']:
                raise Exception(f"已达到最大并发会话数: {self.config['max_concurrent_sessions']}")

            # 创建Neo4j会话
            neo4j_session = await self.neo4j_client.create_session()
            neo4j_session_id = neo4j_session.session_id

            # 创建会话
            session = GraphSession(
                session_id=session_id,
                name=name,
                session_type=session_type,
                status=SessionStatus.CREATED,
                start_url=start_url,
                start_time=datetime.now().isoformat(),
                neo4j_session_id=neo4j_session_id,
                metadata=config or {}
            )

            # 保存会话
            self.active_sessions[session_id] = session
            self.session_data[session_id] = {
                'nodes': {},
                'relationships': [],
                'elements': []
            }

            # 创建会话锁
            self.session_locks[session_id] = asyncio.Lock()

            # 更新统计信息
            self.stats['total_sessions'] += 1
            self.stats['active_sessions'] += 1

            # 启动会话清理任务
            if self.config['enable_auto_cleanup']:
                asyncio.create_task(self._session_cleanup_loop(session_id))

            logger.info(f"创建会话成功: {session_id} - {name}")
            return session_id

        except Exception as e:
            logger.error(f"创建会话失败: {e}")
            raise

    async def start_session(self, session_id: str) -> bool:
        """启动会话"""
        try:
            if session_id not in self.active_sessions:
                raise Exception(f"会话不存在: {session_id}")

            session = self.active_sessions[session_id]
            session.status = SessionStatus.ACTIVE

            # 开始Neo4j事务
            neo4j_transaction = await self.neo4j_client.create_transaction()
            session.neo4j_transaction = neo4j_transaction.transaction_id

            # 创建会话根节点
            await self._create_session_root(session)

            logger.info(f"启动会话成功: {session_id}")
            return True

        except Exception as e:
            logger.error(f"启动会话失败: {e}")
            await self.cancel_session(session_id)
            return False

    async def pause_session(self, session_id: str) -> bool:
        """暂停会话"""
        try:
            if session_id not in self.active_sessions:
                raise Exception(f"会话不存在: {session_id}")

            session = self.active_sessions[session_id]
            session.status = SessionStatus.PAUSED

            # 暂停Neo4j事务
            if session.neo4j_transaction:
                await self.neo4j_client.rollback_transaction(session.neo4j_transaction)
                session.neo4j_transaction = None

            logger.info(f"暂停会话成功: {session_id}")
            return True

        except Exception as e:
            logger.error(f"暂停会话失败: {e}")
            return False

    async def resume_session(self, session_id: str) -> bool:
        """恢复会话"""
        try:
            if session_id not in self.active_sessions:
                raise Exception(f"会话不存在: {session_id}")

            session = self.active_sessions[session_id]
            session.status = SessionStatus.ACTIVE

            # 恢复Neo4j事务
            neo4j_transaction = await self.neo4j_client.create_transaction()
            session.neo4j_transaction = neo4j_transaction.transaction_id

            logger.info(f"恢复会话成功: {session_id}")
            return True

        except Exception as e:
            logger.error(f"恢复会话失败: {e}")
            return False

    async def complete_session(self, session_id: str) -> bool:
        """完成会话"""
        try:
            if session_id not in self.active_sessions:
                raise Exception(f"会话不存在: {session_id}")

            session = self.active_sessions[session_id]
            session.status = SessionStatus.COMPLETED
            session.end_time = datetime.now().isoformat()

            # 提交Neo4j事务
            if session.neo4j_transaction:
                await self.neo4j_client.commit_transaction(session.neo4j_transaction)
                session.neo4j_transaction = None

            # 关闭Neo4j会话
            if session.neo4j_session_id:
                await self.neo4j_client.close_session(session.neo4j_session_id)

            # 移动到已完成会话
            self.completed_sessions.append(session)
            del self.active_sessions[session_id]
            del self.session_data[session_id]
            del self.session_locks[session_id]

            # 更新统计信息
            self.stats['active_sessions'] -= 1
            self.stats['completed_sessions'] += 1

            # 记录会话历史
            if self.config['save_session_history']:
                self._add_to_session_history(session)

            logger.info(f"完成会话成功: {session_id}")
            return True

        except Exception as e:
            logger.error(f"完成会话失败: {e}")
            await self.cancel_session(session_id)
            return False

    async def cancel_session(self, session_id: str) -> bool:
        """取消会话"""
        try:
            if session_id not in self.active_sessions:
                raise Exception(f"会话不存在: {session_id}")

            session = self.active_sessions[session_id]
            session.status = SessionStatus.CANCELLED
            session.end_time = datetime.now().isoformat()

            # 回滚Neo4j事务
            if session.neo4j_transaction:
                await self.neo4j_client.rollback_transaction(session.neo4j_transaction)
                session.neo4j_transaction = None

            # 关闭Neo4j会话
            if session.neo4j_session_id:
                await self.neo4j_client.close_session(session.neo4j_session_id)

            # 移动到历史记录
            self.session_history.append(session.to_dict())
            del self.active_sessions[session_id]
            del self.session_data[session_id]
            del self.session_locks[session_id]

            # 更新统计信息
            self.stats['active_sessions'] -= 1
            self.stats['failed_sessions'] += 1

            logger.info(f"取消会话成功: {session_id}")
            return True

        except Exception as e:
            logger.error(f"取消会话失败: {e}")
            return False

    async def add_page_to_session(self, session_id: str, page_node: PageNode) -> bool:
        """添加页面到会话"""
        try:
            if session_id not in self.active_sessions:
                raise Exception(f"会话不存在: {session_id}")

            # 获取会话锁
            lock = self.session_locks[session_id]
            async with lock:
                session = self.active_sessions[session_id]

                # 保存页面节点
                self.session_data[session_id]['nodes'][page_node.node_id] = page_node

                # 更新会话统计
                session.pages_collected += 1
                session.elements_collected += len(page_node.elements)

                # 保存到Neo4j
                await self._save_page_to_neo4j(session, page_node)

                logger.info(f"添加页面到会话成功: {session_id} - {page_node.url}")
                return True

        except Exception as e:
            logger.error(f"添加页面到会话失败: {e}")
            return False

    async def add_relationship_to_session(self, session_id: str, relationship: Dict[str, Any]) -> bool:
        """添加关系到会话"""
        try:
            if session_id not in self.active_sessions:
                raise Exception(f"会话不存在: {session_id}")

            # 获取会话锁
            lock = self.session_locks[session_id]
            async with lock:
                session = self.active_sessions[session_id]

                # 保存关系
                self.session_data[session_id]['relationships'].append(relationship)

                # 更新会话统计
                session.relationships_built += 1

                # 保存到Neo4j
                await self._save_relationship_to_neo4j(session, relationship)

                logger.info(f"添加关系到会话成功: {session_id}")
                return True

        except Exception as e:
            logger.error(f"添加关系到会话失败: {e}")
            return False

    async def get_session(self, session_id: str) -> Optional[GraphSession]:
        """获取会话"""
        if session_id in self.active_sessions:
            return self.active_sessions[session_id]
        return None

    async def get_all_sessions(self) -> List[GraphSession]:
        """获取所有会话"""
        return list(self.active_sessions.values())

    async def get_session_data(self, session_id: str) -> Optional[Dict[str, Any]]:
        """获取会话数据"""
        if session_id in self.session_data:
            return self.session_data[session_id].copy()
        return None

    async def get_session_metrics(self, session_id: str) -> Optional[SessionMetrics]:
        """获取会话指标"""
        try:
            if session_id not in self.active_sessions:
                return None

            session = self.active_sessions[session_id]

            # 计算指标
            metrics = {
                'session_duration': self._calculate_session_duration(session),
                'pages_per_minute': session.pages_collected / max(1, self._calculate_session_duration(session) / 60),
                'elements_per_page': session.elements_collected / max(1, session.pages_collected),
                'relationships_per_element': session.relationships_built / max(1, session.elements_collected),
                'memory_usage': self._estimate_memory_usage(session_id),
                'operations_count': session.operations_performed
            }

            return SessionMetrics(
                session_id=session_id,
                timestamp=datetime.now().isoformat(),
                metrics=metrics
            )

        except Exception as e:
            logger.error(f"获取会话指标失败: {e}")
            return None

    async def _create_session_root(self, session: GraphSession):
        """创建会话根节点"""
        try:
            # 创建页面节点
            node_id = f"page_{uuid.uuid4().hex[:8]}_{int(time.time())}"

            # 在Neo4j中创建页面节点
            query = """
            CREATE (p:Page {
                id: $node_id,
                url: $url,
                title: $title,
                timestamp: $timestamp,
                session_id: $session_id,
                is_root: true,
                depth: 0
            })
            """

            parameters = {
                "node_id": node_id,
                "url": session.start_url,
                "title": f"Session Root: {session.name}",
                "timestamp": datetime.now().isoformat(),
                "session_id": session.session_id
            }

            await self.neo4j_client.execute_query(query, parameters)

            # 保存到会话数据
            root_node = PageNode(
                node_id=node_id,
                url=session.start_url,
                title=f"Session Root: {session.name}",
                timestamp=datetime.now().isoformat(),
                depth=0
            )

            self.session_data[session_id]['nodes'][node_id] = root_node

        except Exception as e:
            logger.error(f"创建会话根节点失败: {e}")

    async def _save_page_to_neo4j(self, session: GraphSession, page_node: PageNode):
        """保存页面到Neo4j"""
        try:
            # 创建页面节点
            query = """
            CREATE (p:Page {
                id: $node_id,
                url: $url,
                title: $title,
                timestamp: $timestamp,
                session_id: $session_id,
                depth: $depth
            })
            """

            parameters = {
                "node_id": page_node.node_id,
                "url": page_node.url,
                "title": page_node.title,
                "timestamp": page_node.timestamp,
                "session_id": session.session_id,
                "depth": page_node.depth
            }

            await self.neo4j_client.execute_query(query, parameters)

            # 创建元素节点
            for element in page_node.elements:
                element_query = """
                CREATE (e:UIElement {
                    id: $element_id,
                    type: $element_type,
                    text: $text,
                    position: $position,
                    size: $size,
                    timestamp: $timestamp
                })
                """

                element_parameters = {
                    "element_id": element.id,
                    "element_type": element.type.value,
                    "text": element.text,
                    "position": element.position,
                    "size": element.size,
                    "timestamp": element.timestamp
                }

                await self.neo4j_client.execute_query(element_query, element_parameters)

                # 创建包含关系
                relation_query = """
                CREATE (p)-[r:CONTAINS]->(e)
                """

                await self.neo4j_client.execute_query(relation_query)

        except Exception as e:
            logger.error(f"保存页面到Neo4j失败: {e}")

    async def _save_relationship_to_neo4j(self, session: GraphSession, relationship: Dict[str, Any]):
        """保存关系到Neo4j"""
        try:
            query = """
            MATCH (a {id: $from_id})
            MATCH (b {id: $to_id})
            CREATE (a)-[r:RELATIONSHIP {
                type: $type,
                properties: $properties,
                timestamp: $timestamp
            }]->(b)
            """

            parameters = {
                "from_id": relationship['from_id'],
                "to_id": relationship['to_id'],
                "type": relationship['type'],
                "properties": relationship['properties'],
                "timestamp": datetime.now().isoformat()
            }

            await self.neo4j_client.execute_query(query, parameters)

        except Exception as e:
            logger.error(f"保存关系到Neo4j失败: {e}")

    def _calculate_session_duration(self, session: GraphSession) -> float:
        """计算会话持续时间"""
        start_time = datetime.fromisoformat(session.start_time)
        end_time = datetime.fromisoformat(session.end_time) if session.end_time else datetime.now()
        return (end_time - start_time).total_seconds()

    def _estimate_memory_usage(self, session_id: str) -> float:
        """估算内存使用"""
        try:
            if session_id not in self.session_data:
                return 0.0

            session_data = self.session_data[session_id]
            node_count = len(session_data.get('nodes', {}))
            relationship_count = len(session_data.get('relationships', []))

            # 简单估算：每个节点约1KB，每个关系约0.5KB
            estimated_memory = (node_count * 1024 + relationship_count * 512) / 1024  # KB

            return estimated_memory

        except Exception as e:
            logger.debug(f"估算内存使用失败: {e}")
            return 0.0

    async def _session_cleanup_loop(self, session_id: str):
        """会话清理循环"""
        try:
            while session_id in self.active_sessions:
                session = self.active_sessions[session_id]

                # 检查会话超时
                if self._is_session_expired(session):
                    logger.warning(f"会话超时，自动取消: {session_id}")
                    await self.cancel_session(session_id)
                    break

                # 检查会话暂停时间过长
                if session.status == SessionStatus.PAUSED:
                    if self._is_session_paused_too_long(session):
                        logger.warning(f"会话暂停时间过长，自动取消: {session_id}")
                        await self.cancel_session(session_id)
                        break

                await asyncio.sleep(self.config['cleanup_interval'])

        except Exception as e:
            logger.error(f"会话清理循环错误: {e}")

    def _is_session_expired(self, session: GraphSession) -> bool:
        """检查会话是否过期"""
        session_duration = self._calculate_session_duration(session)
        return session_duration > self.config['session_timeout']

    def _is_session_paused_too_long(self, session: GraphSession) -> bool:
        """检查会话暂停时间是否过长"""
        if session.status != SessionStatus.PAUSED:
            return False

        # 假设暂停超过1小时为过长
        pause_duration = (datetime.now() - datetime.fromisoformat(session.end_time)).total_seconds()
        return pause_duration > 3600  # 1小时

    def _add_to_session_history(self, session: GraphSession):
        """添加到会话历史"""
        self.session_history.append(session.to_dict())

        # 限制历史记录大小
        if len(self.session_history) > self.config['max_history_size']:
            self.session_history = self.session_history[-self.config['max_history_size']:]

    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        stats['active_sessions_count'] = len(self.active_sessions)
        stats['completed_sessions_count'] = len(self.completed_sessions)
        stats['session_history_size'] = len(self.session_history)
        stats['performance_metrics'] = self.performance_metrics.copy()
        return stats

    def clear_cache(self):
        """清理缓存"""
        self.active_sessions.clear()
        self.session_data.clear()
        self.completed_sessions.clear()
        self.session_history.clear()
        self.session_locks.clear()

        # 重置统计信息
        self.stats = {
            'total_sessions': 0,
            'active_sessions': 0,
            'completed_sessions': 0,
            'failed_sessions': 0,
            'total_pages': 0,
            'total_elements': 0,
            'total_relationships': 0
        }

        # 重置性能指标
        self.performance_metrics = {
            'session_creation_time': [],
            'page_collection_time': [],
            'relationship_building_time': [],
            'average_memory_usage': 0,
            'average_cpu_usage': 0
        }

        logger.info("会话管理器缓存已清理")

    async def export_session_data(self, session_id: str) -> Optional[Dict[str, Any]]:
        """导出会话数据"""
        try:
            session = await self.get_session(session_id)
            if not session:
                return None

            session_data = await self.get_session_data(session_id)
            metrics = await self.get_session_metrics(session_id)

            return {
                'session': session.to_dict(),
                'session_data': session_data,
                'metrics': metrics.to_dict() if metrics else None,
                'export_timestamp': datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"导出会话数据失败: {e}")
            return None

    async def export_all_sessions(self) -> Dict[str, Any]:
        """导出所有会话数据"""
        try:
            all_data = {
                'active_sessions': [session.to_dict() for session in self.active_sessions.values()],
                'completed_sessions': [session.to_dict() for session in self.completed_sessions],
                'session_history': self.session_history.copy(),
                'statistics': self.get_statistics(),
                'export_timestamp': datetime.now().isoformat()
            }

            return all_data

        except Exception as e:
            logger.error(f"导出所有会话数据失败: {e}")
            return {}

# 使用示例
"""
async def example_usage():
    # 初始化Neo4j客户端
    neo4j_client = Neo4jClient("bolt://localhost:7687", "neo4j", "password")

    # 初始化会话管理器
    config = {
        'max_concurrent_sessions': 3,
        'session_timeout': 1800,
        'enable_auto_cleanup': True
    }

    session_manager = SessionManager(neo4j_client, config)

    # 创建会话
    session_id = await session_manager.create_session(
        name="测试会话",
        start_url="https://example.com",
        session_type=SessionType.HYBRID_EXPLORATION
    )

    # 启动会话
    await session_manager.start_session(session_id)

    # 模拟添加页面到会话
    page_node = PageNode(
        node_id="page_1",
        url="https://example.com/page1",
        title="测试页面",
        timestamp=datetime.now().isoformat(),
        depth=1
    )

    await session_manager.add_page_to_session(session_id, page_node)

    # 获取会话信息
    session = await session_manager.get_session(session_id)
    print(f"会话状态: {session.status}")

    # 获取会话指标
    metrics = await session_manager.get_session_metrics(session_id)
    if metrics:
        print(f"会话指标: {metrics.metrics}")

    # 完成会话
    await session_manager.complete_session(session_id)

    # 获取统计信息
    stats = session_manager.get_statistics()
    print(f"统计信息: {stats}")

    # 导出会话数据
    export_data = await session_manager.export_session_data(session_id)
    print(f"导出数据: {export_data}")
"""