"""
混合操作模式 - 自动化 + 手动干预控制器
"""

import asyncio
import json
import time
from typing import Dict, List, Optional, Any, Set, Callable, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import uuid
import re

# 导入项目模块
from utils.logger import setup_logger
from core.relationship_builder import ElementInfo

logger = setup_logger(__name__)

class OperationMode(Enum):
    """操作模式枚举"""
    FULLY_AUTOMATIC = "fully_automatic"    # 完全自动化
    SEMI_AUTOMATIC = "semi_automatic"      # 半自动（需要确认）
    MANUAL_ONLY = "manual_only"            # 仅手动
    HYBRID = "hybrid"                      # 混合模式

class InterventionType(Enum):
    """干预类型枚举"""
    CONFIRMATION = "confirmation"          # 确认操作
    SELECTION = "selection"               # 选择操作
    INPUT = "input"                       # 输入操作
    NAVIGATION = "navigation"              # 导航操作
    VALIDATION = "validation"              # 验证操作
    ERROR_RECOVERY = "error_recovery"      # 错误恢复
    TIMEOUT_HANDLER = "timeout_handler"    # 超时处理
    CAPTCHA = "captcha"                    # 验证码处理
    AUTHENTICATION = "authentication"      # 认证操作
    FORM_FILLING = "form_filling"          # 表单填写
    FILE_UPLOAD = "file_upload"           # 文件上传

class InterventionPriority(Enum):
    """干预优先级枚举"""
    LOW = "low"           # 低优先级（可自动处理）
    MEDIUM = "medium"     # 中优先级（需要确认）
    HIGH = "high"         # 高优先级（必须人工处理）
    CRITICAL = "critical" # 关键优先级（立即处理）

@dataclass
class InterventionScenario:
    """干预场景数据类"""
    scenario_id: str
    name: str
    description: str
    type: InterventionType
    priority: InterventionPriority
    triggers: List[str]  # 触发条件
    timeout: int = 60    # 超时时间（秒）
    max_attempts: int = 3
    retry_delay: int = 5
    suggested_actions: List[str] = field(default_factory=list)
    automatic_resolution: bool = True
    confirmation_required: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "scenario_id": self.scenario_id,
            "name": self.name,
            "description": self.description,
            "type": self.type.value,
            "priority": self.priority.value,
            "triggers": self.triggers,
            "timeout": self.timeout,
            "max_attempts": self.max_attempts,
            "retry_delay": self.retry_delay,
            "suggested_actions": self.suggested_actions,
            "automatic_resolution": self.automatic_resolution,
            "confirmation_required": self.confirmation_required
        }

@dataclass
class InterventionRequest:
    """干预请求数据类"""
    request_id: str
    scenario: InterventionScenario
    page_url: str
    element_info: Optional[ElementInfo] = None
    trigger_data: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    status: str = "pending"
    user_response: Optional[Dict[str, Any]] = None
    automatic_response: Optional[Dict[str, Any]] = None
    resolution_time: Optional[str] = None
    attempts: int = 0
    error_message: Optional[str] = None

    def to_dict(self -> Dict[str, Any]:
        """转换为字典"""
        return {
            "request_id": self.request_id,
            "scenario": self.scenario.to_dict(),
            "page_url": self.page_url,
            "element_info": self.element_info.to_dict() if self.element_info else None,
            "trigger_data": self.trigger_data,
            "timestamp": self.timestamp,
            "status": self.status,
            "user_response": self.user_response,
            "automatic_response": self.automatic_response,
            "resolution_time": self.resolution_time,
            "attempts": self.attempts,
            "error_message": self.error_message
        }

@dataclass
class OperationResult:
    """操作结果数据类"""
    operation_id: str
    element_selector: str
    operation_type: str
    success: bool
    result_data: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None
    execution_time: float = 0.0
    intervention_requested: bool = False
    intervention_required: bool = False

    def to_dict(self -> Dict[str, Any]:
        """转换为字典"""
        return {
            "operation_id": self.operation_id,
            "element_selector": self.element_selector,
            "operation_type": self.operation_type,
            "success": self.success,
            "result_data": self.result_data,
            "error_message": self.error_message,
            "execution_time": self.execution_time,
            "intervention_requested": self.intervention_requested,
            "intervention_required": self.intervention_required
        }

class ManualIntervention:
    """手动干预控制器"""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or self._get_default_config()

        # 干预场景
        self.scenarios: Dict[str, InterventionScenario] = {}
        self._setup_default_scenarios()

        # 干请求数据
        self.pending_requests: Dict[str, InterventionRequest] = {}
        self.completed_requests: Dict[str, InterventionRequest] = {}
        self.current_requests: List[InterventionRequest] = []

        # 操作历史
        self.operation_history: List[OperationResult] = []
        self.operation_results: Dict[str, OperationResult] = {}

        # 回调函数
        self.callbacks: Dict[str, List[Callable]] = {
            'intervention_triggered': [],
            'intervention_completed': [],
            'operation_performed': [],
            'error_occurred': []
        }

        # 统计信息
        self.stats = {
            'total_operations': 0,
            'successful_operations': 0,
            'failed_operations': 0,
            'interventions_requested': 0,
            'interventions_completed': 0,
            'automatic_resolutions': 0,
            'manual_resolutions': 0,
            'average_resolution_time': 0.0
        }

        # 会话状态
        self.current_mode = OperationMode.HYBRID
        self.session_active = False
        self.session_start_time: Optional[str] = None

        logger.info("手动干预控制器初始化完成")

    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            'default_mode': OperationMode.HYBRID.value,
            'enable_automatic_resolution': True,
            'max_pending_requests': 10,
            'intervention_timeout': 120,  # 秒
            'max_retry_attempts': 3,
            'retry_delay': 5,
            'enable_performance_monitoring': True,
            'log_all_operations': True,
            'log_interventions': True,
            'save_history': True
        }

    def _setup_default_scenarios(self):
        """设置默认干预场景"""
        scenarios = [
            # 登录场景
            InterventionScenario(
                scenario_id="login_required",
                name="登录要求",
                description="页面要求登录",
                type=InterventionType.AUTHENTICATION,
                priority=InterventionPriority.HIGH,
                triggers=["login", "signin", "sign-in", "authenticate"],
                timeout=60,
                suggested_actions=["输入用户名和密码", "选择记住我", "点击登录按钮"],
                automatic_resolution=False,
                confirmation_required=True
            ),

            # 验证码场景
            InterventionScenario(
                scenario_id="captcha_detected",
                name="验证码检测",
                description="检测到验证码",
                type=InterventionType.CAPTCHA,
                priority=InterventionPriority.CRITICAL,
                triggers=["captcha", "验证码", "请输入验证码"],
                timeout=30,
                suggested_actions=["输入验证码", "选择图片验证码"],
                automatic_resolution=False,
                confirmation_required=True
            ),

            # 文件上传场景
            InterventionScenario(
                scenario_id="file_upload",
                name="文件上传",
                description="需要上传文件",
                type=InterventionType.FILE_UPLOAD,
                priority=InterventionPriority.MEDIUM,
                triggers=["upload", "上传", "file", "browse"],
                timeout=45,
                suggested_actions=["选择文件", "点击上传按钮", "等待上传完成"],
                automatic_resolution=True,
                confirmation_required=False
            ),

            # 确认对话框场景
            InterventionScenario(
                scenario_id="confirmation_dialog",
                name="确认对话框",
                description="弹出确认对话框",
                type=InterventionType.CONFIRMATION,
                priority=InterventionPriority.MEDIUM,
                triggers=["confirm", "确认", "proceed", "continue", "确定", "取消"],
                timeout=30,
                suggested_actions=["确认操作", "取消操作"],
                automatic_resolution=True,
                confirmation_required=False
            ),

            # 超时处理场景
            InterventionScenario(
                scenario_id="timeout_error",
                name="超时错误",
                description="操作超时",
                type=InterventionType.TIMEOUT_HANDLER,
                priority=InterventionPriority.LOW,
                triggers=["timeout", "超时", "wait", "等待"],
                timeout=60,
                suggested_actions=["重试操作", "增加超时时间", "检查网络连接"],
                automatic_resolution=True,
                confirmation_required=False
            ),

            # 表单验证场景
            InterventionScenario(
                scenario_id="form_validation",
                name="表单验证",
                description="表单验证失败",
                type=InterventionType.VALIDATION,
                priority=InterventionPriority.MEDIUM,
                triggers=["validation", "验证", "invalid", "error", "required"],
                timeout=60,
                suggested_actions=["修正表单字段", "检查必填项", "重新提交"],
                automatic_resolution=False,
                confirmation_required=True
            ),

            # 错误恢复场景
            InterventionScenario(
                scenario_id="error_recovery",
                name="错误恢复",
                description="页面加载错误",
                type=InterventionType.ERROR_RECOVERY,
                priority=InterventionPriority.HIGH,
                triggers=["error", "错误", "failed", "失败", "exception"],
                timeout=45,
                suggested_actions=["重新加载页面", "检查网络连接", "清除缓存"],
                automatic_resolution=True,
                confirmation_required=False
            )
        ]

        for scenario in scenarios:
            self.scenarios[scenario.scenario_id] = scenario

        logger.info(f"已设置 {len(scenarios)} 个默认干预场景")

    async def set_operation_mode(self, mode: OperationMode):
        """设置操作模式"""
        self.current_mode = mode
        logger.info(f"操作模式已设置为: {mode.value}")

    async def start_session(self, url: str):
        """开始会话"""
        self.session_active = True
        self.session_start_time = datetime.now().isoformat()
        logger.info(f"手动干预会话开始: {url}")

    async def end_session(self):
        """结束会话"""
        self.session_active = False
        logger.info("手动干预会话结束")

    async def perform_operation(self, page, element_selector: str, operation_type: str,
                              operation_data: Dict[str, Any] = None) -> OperationResult:
        """执行操作"""
        operation_id = f"op_{uuid.uuid4().hex[:12]}"
        start_time = time.time()

        try:
            # 检查是否需要干预
            intervention_required = await self._check_intervention_required(page, element_selector, operation_type)

            operation_result = OperationResult(
                operation_id=operation_id,
                element_selector=element_selector,
                operation_type=operation_type,
                success=False,
                intervention_required=intervention_required
            )

            if intervention_required:
                # 请求干预
                intervention_request = await self._request_intervention(
                    page, element_selector, operation_type, operation_data
                )

                if intervention_request:
                    operation_result.intervention_requested = True
                    await self._wait_for_intervention(intervention_request)

                    if intervention_request.status == "completed":
                        # 根据用户响应执行操作
                        operation_result = await self._execute_with_user_response(
                            page, intervention_request, operation_type
                        )
                    else:
                        operation_result.success = False
                        operation_result.error_message = "等待用户响应超时"
                else:
                    operation_result.success = False
                    operation_result.error_message = "无法创建干预请求"
            else:
                # 直接执行操作
                operation_result = await self._execute_operation(
                    page, element_selector, operation_type, operation_data
                )

            # 记录操作结果
            operation_result.execution_time = time.time() - start_time
            self._record_operation_result(operation_result)

            # 触发回调
            await self._trigger_callback('operation_performed', operation_result)

            return operation_result

        except Exception as e:
            logger.error(f"执行操作失败: {e}")
            operation_result.success = False
            operation_result.error_message = str(e)
            return operation_result

    async def _check_intervention_required(self, page, element_selector: str, operation_type: str) -> bool:
        """检查是否需要干预"""
        try:
            # 获取页面内容
            page_content = await page.content()

            # 检查各种干预场景
            for scenario_id, scenario in self.scenarios.items():
                for trigger in scenario.triggers:
                    if trigger.lower() in page_content.lower():
                        logger.info(f"触发干预场景: {scenario.name}")

                        # 根据模式和场景决定是否需要干预
                        if scenario.type == InterventionType.CAPTCHA:
                            return True
                        elif scenario.type == InterventionType.AUTHENTICATION:
                            return self.current_mode != OperationMode.FULLY_AUTOMATIC
                        elif scenario.type == InterventionType.CONFIRMATION:
                            return self.current_mode == OperationMode.MANUAL_ONLY or scenario.confirmation_required
                        else:
                            return scenario.priority in [InterventionPriority.HIGH, InterventionPriority.CRITICAL]

            return False

        except Exception as e:
            logger.debug(f"检查干预需求失败: {e}")
            return False

    async def _request_intervention(self, page, element_selector: str, operation_type: str,
                                   operation_data: Dict[str, Any] = None) -> Optional[InterventionRequest]:
        """请求干预"""
        try:
            # 匹配干预场景
            scenario = await self._match_scenario(page, element_selector, operation_type)

            if not scenario:
                return None

            # 创建干预请求
            request = InterventionRequest(
                request_id=f"req_{uuid.uuid4().hex[:12]}",
                scenario=scenario,
                page_url=page.url,
                element_info=None,  # 可以在这里提取元素信息
                trigger_data=operation_data or {},
                timestamp=datetime.now().isoformat()
            )

            # 保存请求
            self.pending_requests[request.request_id] = request
            self.current_requests.append(request)

            # 触发回调
            await self._trigger_callback('intervention_triggered', request)

            logger.info(f"创建干预请求: {request.scenario.name} (ID: {request.request_id})")
            return request

        except Exception as e:
            logger.error(f"请求干预失败: {e}")
            return None

    async def _match_scenario(self, page, element_selector: str, operation_type: str) -> Optional[InterventionScenario]:
        """匹配干预场景"""
        try:
            # 获取页面内容
            page_content = await page.content()

            # 根据触发条件匹配场景
            for scenario in self.scenarios.values():
                for trigger in scenario.triggers:
                    if trigger.lower() in page_content.lower():
                        return scenario

            return None

        except Exception as e:
            logger.debug(f"匹配场景失败: {e}")
            return None

    async def _wait_for_intervention(self, request: InterventionRequest) -> bool:
        """等待用户干预"""
        try:
            start_time = time.time()
            timeout = request.scenario.timeout

            while time.time() - start_time < timeout:
                # 检查请求状态
                if request.status == "completed":
                    return True

                # 检查是否已超时
                if time.time() - start_time >= timeout:
                    logger.warning(f"干预请求超时: {request.request_id}")
                    request.status = "timeout"
                    request.resolution_time = datetime.now().isoformat()
                    return False

                # 等待一段时间
                await asyncio.sleep(1)

            return False

        except Exception as e:
            logger.error(f"等待干预失败: {e}")
            return False

    async def respond_to_intervention(self, request_id: str, user_response: Dict[str, Any]) -> bool:
        """响应干预请求"""
        try:
            if request_id not in self.pending_requests:
                logger.error(f"未找到干预请求: {request_id}")
                return False

            request = self.pending_requests[request_id]

            # 更新请求状态
            request.status = "completed"
            request.user_response = user_response
            request.resolution_time = datetime.now().isoformat()
            request.attempts += 1

            # 移动到已完成请求
            self.completed_requests[request_id] = request
            del self.pending_requests[request_id]
            self.current_requests.remove(request)

            # 触发回调
            await self._trigger_callback('intervention_completed', request)

            logger.info(f"干预请求已响应: {request_id}")
            return True

        except Exception as e:
            logger.error(f"响应干预失败: {e}")
            return False

    async def _execute_with_user_response(self, page, request: InterventionRequest, operation_type: str) -> OperationResult:
        """根据用户响应执行操作"""
        try:
            user_response = request.user_response

            if not user_response:
                return OperationResult(
                    operation_id=f"op_{uuid.uuid4().hex[:12]}",
                    element_selector="",
                    operation_type=operation_type,
                    success=False,
                    error_message="用户响应为空"
                )

            # 根据用户响应类型执行不同的操作
            response_type = user_response.get('type', '')

            if response_type == 'confirm':
                # 确认操作
                return await self._execute_operation(page, user_response.get('selector', ''), 'click')
            elif response_type == 'input':
                # 输入操作
                selector = user_response.get('selector', '')
                value = user_response.get('value', '')
                return await self._execute_operation(page, selector, 'fill', {'value': value})
            elif response_type == 'navigate':
                # 导航操作
                url = user_response.get('url', '')
                await page.goto(url)
                return OperationResult(
                    operation_id=f"op_{uuid.uuid4().hex[:12]}",
                    element_selector="",
                    operation_type='navigate',
                    success=True,
                    result_data={'url': url}
                )
            else:
                return OperationResult(
                    operation_id=f"op_{uuid.uuid4().hex[:12]}",
                    element_selector="",
                    operation_type=operation_type,
                    success=False,
                    error_message=f"未知的响应类型: {response_type}"
                )

        except Exception as e:
            logger.error(f"根据用户响应执行操作失败: {e}")
            return OperationResult(
                operation_id=f"op_{uuid.uuid4().hex[:12]}",
                element_selector="",
                operation_type=operation_type,
                success=False,
                error_message=str(e)
            )

    async def _execute_operation(self, page, element_selector: str, operation_type: str,
                               operation_data: Dict[str, Any] = None) -> OperationResult:
        """执行操作"""
        operation_id = f"op_{uuid.uuid4().hex[:12]}"
        start_time = time.time()

        try:
            # 根据操作类型执行不同的操作
            if operation_type == 'click':
                await page.click(element_selector)
            elif operation_type == 'fill':
                value = operation_data.get('value', '')
                await page.fill(element_selector, value)
            elif operation_type == 'select':
                value = operation_data.get('value', '')
                await page.select_option(element_selector, value)
            elif operation_type == 'hover':
                await page.hover(element_selector)
            elif operation_type == 'scroll':
                await page.evaluate(f"document.querySelector('{element_selector}').scrollIntoView()")
            elif operation_type == 'wait':
                wait_time = operation_data.get('time', 1)
                await asyncio.sleep(wait_time)
            else:
                raise ValueError(f"不支持的操作类型: {operation_type}")

            return OperationResult(
                operation_id=operation_id,
                element_selector=element_selector,
                operation_type=operation_type,
                success=True,
                execution_time=time.time() - start_time,
                result_data=operation_data or {}
            )

        except Exception as e:
            logger.error(f"执行操作失败: {operation_type} - {e}")
            return OperationResult(
                operation_id=operation_id,
                element_selector=element_selector,
                operation_type=operation_type,
                success=False,
                error_message=str(e),
                execution_time=time.time() - start_time
            )

    async def _trigger_callback(self, callback_name: str, data: Any):
        """触发回调"""
        if callback_name in self.callbacks:
            for callback in self.callbacks[callback_name]:
                try:
                    await callback(data)
                except Exception as e:
                    logger.error(f"回调执行失败: {e}")

    def _record_operation_result(self, result: OperationResult):
        """记录操作结果"""
        self.operation_history.append(result)
        self.operation_results[result.operation_id] = result

        # 更新统计信息
        self.stats['total_operations'] += 1

        if result.success:
            self.stats['successful_operations'] += 1
        else:
            self.stats['failed_operations'] += 1

        if result.intervention_requested:
            self.stats['interventions_requested'] += 1

        if len(self.operation_history) > 1000:
            # 清理旧记录
            self.operation_history = self.operation_history[-1000:]

    def get_intervention_requests(self) -> List[InterventionRequest]:
        """获取干预请求"""
        return self.current_requests.copy()

    def get_pending_requests(self) -> Dict[str, InterventionRequest]:
        """获取待处理请求"""
        return self.pending_requests.copy()

    def get_operation_history(self) -> List[OperationResult]:
        """获取操作历史"""
        return self.operation_history.copy()

    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        stats['current_mode'] = self.current_mode.value
        stats['session_active'] = self.session_active
        stats['total_scenarios'] = len(self.scenarios)
        stats['pending_requests_count'] = len(self.pending_requests)
        stats['completed_requests_count'] = len(self.completed_requests)
        return stats

    def add_callback(self, callback_name: str, callback: Callable):
        """添加回调函数"""
        if callback_name not in self.callbacks:
            self.callbacks[callback_name] = []
        self.callbacks[callback_name].append(callback)
        logger.info(f"添加回调函数: {callback_name}")

    def clear_cache(self):
        """清理缓存"""
        self.pending_requests.clear()
        self.completed_requests.clear()
        self.current_requests.clear()
        self.operation_history.clear()
        self.operation_results.clear()

        # 重置统计信息
        self.stats = {
            'total_operations': 0,
            'successful_operations': 0,
            'failed_operations': 0,
            'interventions_requested': 0,
            'interventions_completed': 0,
            'automatic_resolutions': 0,
            'manual_resolutions': 0,
            'average_resolution_time': 0.0
        }

        logger.info("手动干预控制器缓存已清理")

    async def export_session_data(self) -> Dict[str, Any]:
        """导出会话数据"""
        return {
            'session_info': {
                'start_time': self.session_start_time,
                'end_time': datetime.now().isoformat() if self.session_active else None,
                'current_mode': self.current_mode.value,
                'session_active': self.session_active
            },
            'intervention_requests': {
                'pending': [req.to_dict() for req in self.pending_requests.values()],
                'completed': [req.to_dict() for req in self.completed_requests.values()],
                'current': [req.to_dict() for req in self.current_requests]
            },
            'operation_history': [result.to_dict() for result in self.operation_history],
            'statistics': self.get_statistics(),
            'scenarios': {k: v.to_dict() for k, v in self.scenarios.items()},
            'export_timestamp': datetime.now().isoformat()
        }

# 使用示例
"""
async def example_usage():
    # 初始化手动干预控制器
    config = {
        'default_mode': OperationMode.HYBRID.value,
        'enable_automatic_resolution': True,
        'intervention_timeout': 60
    }

    intervention = ManualIntervention(config)

    # 设置回调函数
    async def on_intervention_triggered(request):
        print(f"触发干预: {request.scenario.name}")

    async def on_operation_performed(result):
        print(f"操作完成: {result.operation_type} - 成功: {result.success}")

    intervention.add_callback('intervention_triggered', on_intervention_triggered)
    intervention.add_callback('operation_performed', on_operation_performed)

    # 开始会话
    await intervention.start_session("https://example.com")

    # 执行操作
    result = await intervention.perform_operation(page, '#login-button', 'click')
    print(f"操作结果: {result.success}")

    # 如果需要干预，可以手动响应
    pending_requests = intervention.get_intervention_requests()
    for request in pending_requests:
        await intervention.respond_to_intervention(
            request.request_id,
            {'type': 'confirm', 'selector': '#submit-button'}
        )

    # 获取统计信息
    stats = intervention.get_statistics()
    print(f"统计信息: {stats}")

    # 导出会话数据
    session_data = await intervention.export_session_data()
    print(f"会话数据: {session_data}")

    # 结束会话
    await intervention.end_session()
"""