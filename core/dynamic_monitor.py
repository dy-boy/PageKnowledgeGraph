"""
动态内容监控器 - 基于MutationObserver和IntersectionObserver
"""

import asyncio
import json
import time
from typing import Dict, List, Optional, Any, Set, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import uuid
import re

# 导入项目模块
from utils.logger import setup_logger
from core.relationship_builder import ElementInfo

logger = setup_logger(__name__)

class MutationType(Enum):
    """变更类型枚举"""
    CHILD_LIST = "child_list"      # 子节点变化
    ATTRIBUTE = "attribute"         # 属性变化
    CHARACTER_DATA = "character_data"  # 文本内容变化
    STYLE = "style"               # 样式变化
    CLASS = "class"               # 类名变化
    INPUT = "input"               # 输入值变化

class EventType(Enum):
    """事件类型枚举"""
    MUTATION = "mutation"         # DOM变更事件
    INTERSECTION = "intersection"  # 可见性事件
    CUSTOM = "custom"            # 自定义事件
    LOAD = "load"               # 页面加载事件
    ERROR = "error"             # 错误事件

@dataclass
class MutationRecord:
    """变更记录数据类"""
    id: str
    type: MutationType
    target_element: str
    timestamp: str
    data: Dict[str, Any] = field(default_factory=dict)
    element_before: Optional[str] = None
    element_after: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "type": self.type.value,
            "target_element": self.target_element,
            "timestamp": self.timestamp,
            "data": self.data,
            "element_before": self.element_before,
            "element_after": self.element_after
        }

@dataclass
class IntersectionRecord:
    """可见性记录数据类"""
    id: str
    target_element: str
    is_intersecting: bool
    timestamp: str
    intersection_ratio: float
    root_bounds: Dict[str, float] = field(default_factory=dict)
    target_bounds: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "target_element": self.target_element,
            "is_intersecting": self.is_intersecting,
            "timestamp": self.timestamp,
            "intersection_ratio": self.intersection_ratio,
            "root_bounds": self.root_bounds,
            "target_bounds": self.target_bounds
        }

@dataclass
class DynamicElement:
    """动态元素数据类"""
    id: str
    element_info: ElementInfo
    mutations: List[MutationRecord] = field(default_factory=list)
    visibility_records: List[IntersectionRecord] = field(default_factory=list)
    last_updated: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "element_info": self.element_info.to_dict(),
            "mutation_count": len(self.mutations),
            "visibility_record_count": len(self.visibility_records),
            "last_updated": self.last_updated
        }

@dataclass
class MonitoringSession:
    """监控会话数据类"""
    session_id: str
    url: str
    start_time: str
    end_time: Optional[str] = None
    elements: Dict[str, DynamicElement] = field(default_factory=dict)
    mutations: List[MutationRecord] = field(default_factory=list)
    intersections: List[IntersectionRecord] = field(default_factory=list)
    events: List[Dict[str, Any]] = field(default_factory=list)
    stats: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "session_id": self.session_id,
            "url": self.url,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "element_count": len(self.elements),
            "mutation_count": len(self.mutations),
            "intersection_count": len(self.intersections),
            "event_count": len(self.events),
            "stats": self.stats,
            "elements": {k: v.to_dict() for k, v in self.elements.items()}
        }

class DynamicMonitor:
    """动态内容监控器"""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or self._get_default_config()

        # 监控会话
        self.current_session: Optional[MonitoringSession] = None
        self.all_sessions: List[MonitoringSession] = []

        # JavaScript注入脚本
        self.mutation_observer_script = """
        (function() {
            const mutations = [];
            const mutationCallbacks = [];
            let isRunning = false;

            // 创建MutationObserver实例
            const observer = new MutationObserver(function(mutations_list) {
                mutations_list.forEach(function(mutation) {
                    mutations.push({
                        type: mutation.type,
                        target: {
                            id: mutation.target.id || '',
                            class: mutation.target.className || '',
                            tag: mutation.target.tagName.toLowerCase(),
                            text: mutation.target.textContent ? mutation.target.textContent.substring(0, 100) : ''
                        },
                        addedNodes: mutation.addedNodes.length,
                        removedNodes: mutation.removedNodes.length,
                        attributeName: mutation.attributeName,
                        oldValue: mutation.oldValue,
                        timestamp: Date.now()
                    });
                });

                // 触发回调
                mutationCallbacks.forEach(callback => {
                    if (mutations.length > 0) {
                        callback(mutations.slice());
                        mutations.length = 0; // 清空已处理的变更
                    }
                });
            });

            // 开始观察
            function startObserving() {
                if (!isRunning) {
                    observer.observe(document.body, {
                        childList: true,
                        subtree: true,
                        attributes: true,
                        attributeOldValue: true,
                        characterData: true,
                        characterDataOldValue: true,
                        attributeFilter: ['class', 'style', 'id', 'value']
                    });
                    isRunning = true;
                    console.log('MutationObserver已启动');
                }
            }

            // 停止观察
            function stopObserving() {
                if (isRunning) {
                    observer.disconnect();
                    isRunning = false;
                    console.log('MutationObserver已停止');
                }
            }

            // 添加回调
            function addMutationCallback(callback) {
                mutationCallbacks.push(callback);
            }

            // 获取当前变更
            function getCurrentMutations() {
                const result = mutations.slice();
                mutations.length = 0;
                return result;
            }

            // 暴露到全局
            window.MutationObserverManager = {
                startObserving: startObserving,
                stopObserving: stopObserving,
                addMutationCallback: addMutationCallback,
                getCurrentMutations: getCurrentMutations,
                isRunning: isRunning
            };
        })();
        """

        self.intersection_observer_script = """
        (function() {
            const visibleElements = [];
            const intersectionCallbacks = [];
            let observer = null;

            // 创建IntersectionObserver实例
            function createIntersectionObserver() {
                if (!observer) {
                    observer = new IntersectionObserver(function(entries) {
                        entries.forEach(function(entry) {
                            const data = {
                                element: {
                                    id: entry.target.id || '',
                                    class: entry.target.className || '',
                                    tag: entry.target.tagName.toLowerCase(),
                                    text: entry.target.textContent ? entry.target.textContent.substring(0, 100) : ''
                                },
                                isIntersecting: entry.isIntersecting,
                                intersectionRatio: entry.intersectionRatio,
                                boundingClientRect: {
                                    x: entry.boundingClientRect.x,
                                    y: entry.boundingClientRect.y,
                                    width: entry.boundingClientRect.width,
                                    height: entry.boundingClientRect.height
                                },
                                rootBounds: entry.rootBounds ? {
                                    x: entry.rootBounds.x,
                                    y: entry.rootBounds.y,
                                    width: entry.rootBounds.width,
                                    height: entry.rootBounds.height
                                } : null,
                                timestamp: Date.now()
                            };

                            visibleElements.push(data);
                            intersectionCallbacks.forEach(callback => callback(data));
                        });
                    }, {
                        root: null,
                        rootMargin: '0px',
                        threshold: [0, 0.1, 0.5, 1.0]
                    });
                }
            }

            // 观察元素
            function observeElement(selector) {
                createIntersectionObserver();
                document.querySelectorAll(selector).forEach(function(element) {
                    observer.observe(element);
                });
            }

            // 停止观察元素
            function unobserveElement(selector) {
                if (observer) {
                    document.querySelectorAll(selector).forEach(function(element) {
                        observer.unobserve(element);
                    });
                }
            }

            // 添加回调
            function addIntersectionCallback(callback) {
                intersectionCallbacks.push(callback);
            }

            // 获取当前可见元素
            function getCurrentVisibility() {
                const result = visibleElements.slice();
                visibleElements.length = 0;
                return result;
            }

            // 暴露到全局
            window.IntersectionObserverManager = {
                observeElement: observeElement,
                unobserveElement: unobserveElement,
                addIntersectionCallback: addIntersectionCallback,
                getCurrentVisibility: getCurrentVisibility
            };
        })();
        """

        # 事件回调
        self.event_callbacks: Dict[str, List[Callable]] = {}

        # 统计信息
        self.stats = {
            'mutations_detected': 0,
            'visibility_changes': 0,
            'custom_events': 0,
            'elements_monitored': 0,
            'session_duration': 0
        }

        logger.info("动态内容监控器初始化完成")

    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            'enabled': True,
            'mutation_observer': True,
            'intersection_observer': True,
            'custom_events': True,
            'monitoring_interval': 2,  # 秒
            'max_records_per_session': 10000,
            'element_monitor_limit': 500,
            'include_dom_changes': True,
            'include_style_changes': True,
            'include_input_changes': True,
            'lazy_load_threshold': 0.1,
            'performance_monitoring': True
        }

    async def start_monitoring(self, page, url: str) -> str:
        """开始监控页面"""
        if not self.config['enabled']:
            logger.warning("动态监控已禁用")
            return ""

        try:
            # 创建监控会话
            session_id = f"session_{uuid.uuid4().hex[:12]}_{int(time.time())}"
            self.current_session = MonitoringSession(
                session_id=session_id,
                url=url,
                start_time=datetime.now().isoformat()
            )

            # 注入JavaScript脚本
            await self._inject_scripts(page)

            # 启动监控循环
            asyncio.create_task(self._monitoring_loop(page))

            logger.info(f"开始监控页面: {url} (会话ID: {session_id})")
            return session_id

        except Exception as e:
            logger.error(f"启动监控失败: {e}")
            return ""

    async def stop_monitoring(self):
        """停止监控"""
        if self.current_session:
            self.current_session.end_time = datetime.now().isoformat()
            self.all_sessions.append(self.current_session)

            # 计算会话持续时间
            start_time = datetime.fromisoformat(self.current_session.start_time)
            end_time = datetime.fromisoformat(self.current_session.end_time)
            self.current_session.stats['session_duration'] = (end_time - start_time).total_seconds()

            logger.info(f"监控会话结束: {self.current_session.session_id}")
            logger.info(f"会话统计: {self.current_session.stats}")

            self.current_session = None

    async def _inject_scripts(self, page):
        """注入JavaScript脚本"""
        try:
            # 注入MutationObserver脚本
            if self.config['mutation_observer']:
                await page.evaluate(self.mutation_observer_script)
                await page.evaluate("MutationObserverManager.startObserving()")
                logger.debug("MutationObserver脚本已注入并启动")

            # 注入IntersectionObserver脚本
            if self.config['intersection_observer']:
                await page.evaluate(self.intersection_observer_script)
                logger.debug("IntersectionObserver脚本已注入")

        except Exception as e:
            logger.error(f"注入脚本失败: {e}")

    async def _monitoring_loop(self, page):
        """监控主循环"""
        try:
            while self.current_session and self.config['enabled']:
                start_time = time.time()

                # 检查变更
                if self.config['mutation_observer']:
                    await self._check_mutations(page)

                # 检查可见性
                if self.config['intersection_observer']:
                    await self._check_visibility(page)

                # 监控性能
                if self.config['performance_monitoring']:
                    await self._monitor_performance(page)

                # 控制监控间隔
                elapsed = time.time() - start_time
                await asyncio.sleep(max(0, self.config['monitoring_interval'] - elapsed))

        except Exception as e:
            logger.error(f"监控循环错误: {e}")
            await self.stop_monitoring()

    async def _check_mutations(self, page):
        """检查DOM变更"""
        try:
            mutations_data = await page.evaluate("MutationObserverManager.getCurrentMutations()")

            if mutations_data:
                for mutation_data in mutations_data:
                    mutation_record = self._parse_mutation_data(mutation_data)
                    self.current_session.mutations.append(mutation_record)
                    self.stats['mutations_detected'] += 1

                    # 触发回调
                    await self._trigger_event_callbacks(EventType.MUTATION, mutation_record)

                logger.debug(f"检测到 {len(mutations_data)} 个DOM变更")

        except Exception as e:
            logger.error(f"检查DOM变更失败: {e}")

    async def _check_visibility(self, page):
        """检查元素可见性"""
        try:
            visibility_data = await page.evaluate("IntersectionObserverManager.getCurrentVisibility()")

            if visibility_data:
                for visibility_data_item in visibility_data:
                    intersection_record = self._parse_visibility_data(visibility_data_item)
                    self.current_session.intersections.append(intersection_record)
                    self.stats['visibility_changes'] += 1

                    # 触发回调
                    await self._trigger_event_callbacks(EventType.INTERSECTION, intersection_record)

                logger.debug(f"检测到 {len(visibility_data)} 个可见性变化")

        except Exception as e:
            logger.error(f"检查元素可见性失败: {e}")

    def _parse_mutation_data(self, data: Dict[str, Any]) -> MutationRecord:
        """解析变更数据"""
        mutation_type = self._map_mutation_type(data.get('type', 'unknown'))
        element_id = f"element_{uuid.uuid4().hex[:8]}"

        return MutationRecord(
            id=f"mutation_{uuid.uuid4().hex[:12]}",
            type=mutation_type,
            target_element=element_id,
            timestamp=datetime.now().isoformat(),
            data={
                'target_info': data.get('target', {}),
                'added_nodes': data.get('addedNodes', 0),
                'removed_nodes': data.get('removedNodes', 0),
                'attribute_name': data.get('attributeName'),
                'old_value': data.get('oldValue'),
                'timestamp_ms': data.get('timestamp')
            }
        )

    def _parse_visibility_data(self, data: Dict[str, Any]) -> IntersectionRecord:
        """解析可见性数据"""
        return IntersectionRecord(
            id=f"intersection_{uuid.uuid4().hex[:12]}",
            target_element=data.get('element', {}).get('id', f"element_{uuid.uuid4().hex[:8]}"),
            is_intersecting=data.get('isIntersecting', False),
            intersection_ratio=data.get('intersectionRatio', 0.0),
            timestamp=datetime.now().isoformat(),
            target_bounds=data.get('boundingClientRect', {}),
            root_bounds=data.get('rootBounds', {})
        )

    def _map_mutation_type(self, mutation_type: str) -> MutationType:
        """映射变更类型"""
        type_mapping = {
            'childList': MutationType.CHILD_LIST,
            'attributes': MutationType.ATTRIBUTE,
            'characterData': MutationType.CHARACTER_DATA,
            'style': MutationType.STYLE,
            'class': MutationType.CLASS,
            'input': MutationType.INPUT
        }
        return type_mapping.get(mutation_type, MutationType.CHILD_LIST)

    async def _monitor_performance(self, page):
        """监控性能指标"""
        try:
            performance_data = await page.evaluate("""
                () => {
                    return {
                        memory: {
                            usedJSHeapSize: window.performance.memory ? window.performance.memory.usedJSHeapSize : 0,
                            totalJSHeapSize: window.performance.memory ? window.performance.memory.totalJSHeapSize : 0
                        },
                        navigation: {
                            loadTime: window.performance.timing ? window.performance.timing.loadEventEnd - window.performance.timing.navigationStart : 0,
                            domComplete: window.performance.timing ? window.performance.timing.domComplete : 0
                        },
                        elements: {
                            total: document.querySelectorAll('*').length,
                            visible: document.querySelectorAll('*:visible').length,
                            interactive: document.querySelectorAll('button, input, select, a, [role="button"]').length
                        }
                    };
                }
            """)

            # 记录性能数据
            performance_record = {
                'timestamp': datetime.now().isoformat(),
                'data': performance_data
            }

            if 'performance' not in self.current_session.stats:
                self.current_session.stats['performance'] = []
            self.current_session.stats['performance'].append(performance_record)

        except Exception as e:
            logger.debug(f"性能监控失败: {e}")

    async def observe_elements(self, page, selectors: List[str]):
        """观察特定元素"""
        try:
            for selector in selectors:
                await page.evaluate(f"IntersectionObserverManager.observeElement('{selector}')")
                logger.debug(f"开始观察元素: {selector}")
        except Exception as e:
            logger.error(f"观察元素失败: {e}")

    async def unobserve_elements(self, page, selectors: List[str]):
        """停止观察特定元素"""
        try:
            for selector in selectors:
                await page.evaluate(f"IntersectionObserverManager.unobserveElement('{selector}')")
                logger.debug(f"停止观察元素: {selector}")
        except Exception as e:
            logger.error(f"停止观察元素失败: {e}")

    async def add_event_callback(self, event_type: EventType, callback: Callable):
        """添加事件回调"""
        if event_type.value not in self.event_callbacks:
            self.event_callbacks[event_type.value] = []
        self.event_callbacks[event_type.value].append(callback)
        logger.info(f"添加事件回调: {event_type.value}")

    async def _trigger_event_callbacks(self, event_type: EventType, data: Any):
        """触发事件回调"""
        callbacks = self.event_callbacks.get(event_type.value, [])
        for callback in callbacks:
            try:
                await callback(data)
            except Exception as e:
                logger.error(f"事件回调执行失败: {e}")

    async def monitor_custom_events(self, page, event_types: List[str], element_selector: str = None):
        """监控自定义事件"""
        try:
            for event_type in event_types:
                script = f"""
                (function() {{
                    const callback = function(event) {{
                        window.CustomEventTrigger = {{
                            type: '{event_type}',
                            target: {{
                                id: event.target.id || '',
                                class: event.target.className || '',
                                tag: event.target.tagName.toLowerCase()
                            }},
                            timestamp: Date.now(),
                            data: {{
                                key: event.key,
                                value: event.value,
                                detail: event.detail
                            }}
                        }};
                    }};

                    document.addEventListener('{event_type}', callback);
                }})();
                """
                await page.evaluate(script)

                logger.debug(f"开始监控自定义事件: {event_type}")

        except Exception as e:
            logger.error(f"监控自定义事件失败: {e}")

    async def get_session_data(self) -> Dict[str, Any]:
        """获取当前会话数据"""
        if self.current_session:
            return self.current_session.to_dict()
        return {}

    async def get_all_sessions(self) -> List[Dict[str, Any]]:
        """获取所有会话数据"""
        return [session.to_dict() for session in self.all_sessions]

    async def export_monitoring_data(self, format_type: str = "json") -> str:
        """导出监控数据"""
        data = {
            'sessions': await self.get_all_sessions(),
            'current_session': await self.get_session_data(),
            'stats': self.stats.copy(),
            'export_timestamp': datetime.now().isoformat()
        }

        if format_type == "json":
            return json.dumps(data, indent=2, ensure_ascii=False)
        elif format_type == "csv":
            return self._export_to_csv(data)
        else:
            return str(data)

    def _export_to_csv(self, data: Dict[str, Any]) -> str:
        """导出为CSV格式"""
        lines = []
        lines.append("Session ID,URL,Start Time,End Time,Mutations,Intersections,Elements")

        for session in data['sessions']:
            lines.append(f"{session['session_id']},{session['url']},{session['start_time']},{session['end_time'] or 'N/A'},{session['mutation_count']},{session['intersection_count']},{session['element_count']}")

        return "\n".join(lines)

    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        stats['active_sessions'] = len(self.all_sessions)
        stats['current_session'] = self.current_session.session_id if self.current_session else None
        stats['config'] = self.config.copy()
        return stats

    def clear_cache(self):
        """清理缓存"""
        self.all_sessions.clear()
        self.current_session = None
        self.event_callbacks.clear()
        self.stats = {
            'mutations_detected': 0,
            'visibility_changes': 0,
            'custom_events': 0,
            'elements_monitored': 0,
            'session_duration': 0
        }
        logger.info("动态监控缓存已清理")

# 使用示例
"""
async def example_usage():
    # 初始化动态监控器
    config = {
        'enabled': True,
        'mutation_observer': True,
        'intersection_observer': True,
        'monitoring_interval': 2,
        'max_records_per_session': 1000
    }

    monitor = DynamicMonitor(config)

    # 启动监控
    session_id = await monitor.start_monitoring(page, "https://example.com")

    # 添加事件回调
    async def mutation_callback(mutation):
        print(f"检测到DOM变更: {mutation.type.value}")

    async def visibility_callback(visibility):
        print(f"检测到可见性变化: {visibility.is_intersecting}")

    await monitor.add_event_callback(EventType.MUTATION, mutation_callback)
    await monitor.add_event_callback(EventType.INTERSECTION, visibility_callback)

    # 观察特定元素
    await monitor.observe_elements(page, ['button', '.nav-item', '#content'])

    # 监控自定义事件
    await monitor.monitor_custom_events(page, ['click', 'input', 'change'])

    # 运行一段时间后获取数据
    await asyncio.sleep(30)

    # 获取统计数据
    stats = monitor.get_statistics()
    print(f"监控统计: {stats}")

    # 导出监控数据
    export_data = await monitor.export_monitoring_data("json")
    print(f"导出数据: {export_data}")

    # 停止监控
    await monitor.stop_monitoring()
"""