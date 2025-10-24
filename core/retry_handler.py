"""
重试机制 - 超时和错误处理
"""

import asyncio
import time
import random
from typing import Dict, List, Optional, Any, Callable, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import uuid
import re

# 导入项目模块
from utils.logger import setup_logger

logger = setup_logger(__name__)

class ErrorType(Enum):
    """错误类型枚举"""
    TIMEOUT = "timeout"                # 超时错误
    ELEMENT_NOT_FOUND = "element_not_found"  # 元素未找到
    NETWORK_ERROR = "network_error"      # 网络错误
    NAVIGATION_ERROR = "navigation_error"  # 导航错误
    INTERACTION_ERROR = "interaction_error"  # 交互错误
    CONTENT_LOAD_ERROR = "content_load_error"  # 内容加载错误
    SCRIPT_ERROR = "script_error"        # 脚本错误
    VALIDATION_ERROR = "validation_error"  # 验证错误
    UNKNOWN_ERROR = "unknown_error"      # 未知错误

class RetryStrategy(Enum):
    """重试策略枚举"""
    FIXED_DELAY = "fixed_delay"         # 固定延迟
    EXPONENTIAL_BACKOFF = "exponential_backoff"  # 指数退避
    LINEAR_BACKOFF = "linear_backoff"     # 线性退避
    FIBONACCI_BACKOFF = "fibonacci_backoff"  # 斐波那契退避
    RANDOM_DELAY = "random_delay"       # 随机延迟
    IMMEDIATE_RETRY = "immediate_retry"   # 立即重试

@dataclass
class RetryConfig:
    """重试配置数据类"""
    max_attempts: int = 3
    base_delay: float = 1.0
    max_delay: float = 30.0
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL_BACKOFF
    jitter: bool = True
    timeout: float = 30.0
    retry_on_errors: List[ErrorType] = field(default_factory=lambda: [
        ErrorType.TIMEOUT,
        ErrorType.ELEMENT_NOT_FOUND,
        ErrorType.NETWORK_ERROR,
        ErrorType.CONTENT_LOAD_ERROR
    ])

@dataclass
class ErrorRecord:
    """错误记录数据类"""
    error_id: str
    error_type: ErrorType
    error_message: str
    operation: str
    timestamp: str
    attempt: int
    total_attempts: int
    duration: float
    stack_trace: Optional[str] = None
    context: Dict[str, Any] = field(default_factory=dict)

@dataclass
class RetryResult:
    """重试结果数据类"""
    success: bool
    attempts: int
    total_time: float
    final_result: Any = None
    errors: List[ErrorRecord] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

class RetryHandler:
    """重试处理器"""

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or self._get_default_config()

        # 重试配置
        self.retry_config = RetryConfig(**self.config.get('retry', {}))

        # 错误记录
        self.error_records: Dict[str, List[ErrorRecord]] = {}
        self.total_attempts = 0
        self.total_retries = 0
        self.total_failures = 0

        # 性能监控
        self.performance_metrics = {
            'retry_durations': [],
            'error_counts': {},
            'success_rates': {},
            'average_retries': 0.0,
            'average_success_rate': 0.0
        }

        # 错误处理回调
        self.error_callbacks: Dict[ErrorType, List[Callable]] = {}

        # 重试统计
        self.operation_stats: Dict[str, Dict[str, Any]] = {}

        logger.info("重试处理器初始化完成")

    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            'retry': {
                'max_attempts': 3,
                'base_delay': 1.0,
                'max_delay': 30.0,
                'strategy': RetryStrategy.EXPONENTIAL_BACKOFF.value,
                'jitter': True,
                'timeout': 30.0,
                'retry_on_errors': [
                    ErrorType.TIMEOUT.value,
                    ErrorType.ELEMENT_NOT_FOUND.value,
                    ErrorType.NETWORK_ERROR.value,
                    ErrorType.CONTENT_LOAD_ERROR.value
                ]
            },
            'enable_error_recovery': True,
            'enable_performance_monitoring': True,
            'log_all_errors': True,
            'cache_error_records': True
        }

    async def execute_with_retry(self, operation: Callable, operation_name: str = None,
                                operation_args: tuple = None, operation_kwargs: Dict[str, Any] = None,
                                custom_config: RetryConfig = None) -> RetryResult:
        """执行操作并支持重试"""
        if operation_args is None:
            operation_args = ()
        if operation_kwargs is None:
            operation_kwargs = {}

        config = custom_config or self.retry_config
        result = RetryResult(success=False, attempts=0, total_time=0.0)

        start_time = time.time()
        attempt = 0

        while attempt < config.max_attempts:
            attempt += 1
            self.total_attempts += 1

            try:
                # 执行操作
                logger.debug(f"执行操作: {operation_name} (尝试 {attempt}/{config.max_attempts})")
                operation_result = await operation(*operation_args, **operation_kwargs)

                # 成功执行
                result.success = True
                result.attempts = attempt
                result.total_time = time.time() - start_time
                result.final_result = operation_result

                # 更新统计信息
                await self._update_operation_stats(operation_name, True, attempt, result.total_time)

                logger.info(f"操作成功: {operation_name} (尝试 {attempt} 次)")
                return result

            except Exception as e:
                error_type = self._classify_error(e)
                error_message = str(e)

                # 记录错误
                error_record = ErrorRecord(
                    error_id=f"error_{uuid.uuid4().hex[:8]}",
                    error_type=error_type,
                    error_message=error_message,
                    operation=operation_name or "unknown",
                    timestamp=datetime.now().isoformat(),
                    attempt=attempt,
                    total_attempts=config.max_attempts,
                    duration=time.time() - start_time,
                    stack_trace=str(e.__class__.__name__),
                    context={
                        'args': operation_args,
                        'kwargs': operation_kwargs,
                        'attempt': attempt,
                        'total_attempts': config.max_attempts
                    }
                )

                result.errors.append(error_record)
                self.total_retries += 1

                # 记录错误
                await self._record_error(error_record)

                # 触发错误回调
                await self._trigger_error_callback(error_type, error_record)

                # 检查是否需要重试
                if attempt >= config.max_attempts or error_type not in config.retry_on_errors:
                    logger.error(f"操作失败: {operation_name} (错误: {error_message})")
                    result.success = False
                    result.total_time = time.time() - start_time
                    self.total_failures += 1

                    await self._update_operation_stats(operation_name, False, attempt, result.total_time)
                    return result

                # 计算重试延迟
                delay = await self._calculate_retry_delay(config, attempt)
                logger.info(f"操作失败，{delay}秒后重试: {operation_name} (错误: {error_message})")

                # 等待延迟
                await asyncio.sleep(delay)

        return result

    async def execute_with_timeout(self, operation: Callable, operation_name: str = None,
                                 operation_args: tuple = None, operation_kwargs: Dict[str, Any] = None,
                                 timeout: float = None) -> RetryResult:
        """执行操作并支持超时"""
        if operation_args is None:
            operation_args = ()
        if operation_kwargs is None:
            operation_kwargs = {}

        timeout = timeout or self.retry_config.timeout
        result = RetryResult(success=False, attempts=1, total_time=0.0)

        try:
            start_time = time.time()

            # 使用asyncio.wait_for实现超时
            operation_result = await asyncio.wait_for(
                operation(*operation_args, **operation_kwargs),
                timeout=timeout
            )

            result.success = True
            result.final_result = operation_result
            result.total_time = time.time() - start_time

            logger.info(f"操作成功: {operation_name} (耗时: {result.total_time:.2f}秒)")
            return result

        except asyncio.TimeoutError:
            error_type = ErrorType.TIMEOUT
            error_message = f"操作超时: {timeout}秒"

            # 记录超时错误
            error_record = ErrorRecord(
                error_id=f"timeout_{uuid.uuid4().hex[:8]}",
                error_type=error_type,
                error_message=error_message,
                operation=operation_name or "unknown",
                timestamp=datetime.now().isoformat(),
                attempt=1,
                total_attempts=1,
                duration=timeout,
                context={
                    'timeout': timeout,
                    'operation_name': operation_name
                }
            )

            result.errors.append(error_record)
            self.total_failures += 1

            await self._record_error(error_record)
            await self._trigger_error_callback(error_type, error_record)

            logger.error(f"操作超时: {operation_name}")
            return result

        except Exception as e:
            error_type = self._classify_error(e)
            error_message = str(e)

            # 记录其他错误
            error_record = ErrorRecord(
                error_id=f"error_{uuid.uuid4().hex[:8]}",
                error_type=error_type,
                error_message=error_message,
                operation=operation_name or "unknown",
                timestamp=datetime.now().isoformat(),
                attempt=1,
                total_attempts=1,
                duration=time.time() - start_time,
                stack_trace=str(e.__class__.__name__)
            )

            result.errors.append(error_record)
            self.total_failures += 1

            await self._record_error(error_record)
            await self._trigger_error_callback(error_type, error_record)

            logger.error(f"操作失败: {operation_name} (错误: {error_message})")
            return result

    async def _calculate_retry_delay(self, config: RetryConfig, attempt: int) -> float:
        """计算重试延迟"""
        strategy = config.strategy
        base_delay = config.base_delay
        max_delay = config.max_delay
        jitter = config.jitter

        if strategy == RetryStrategy.FIXED_DELAY:
            delay = base_delay
        elif strategy == RetryStrategy.EXPONENTIAL_BACKOFF:
            delay = min(base_delay * (2 ** (attempt - 1)), max_delay)
        elif strategy == RetryStrategy.LINEAR_BACKOFF:
            delay = min(base_delay * attempt, max_delay)
        elif strategy == RetryStrategy.FIBONACCI_BACKOFF:
            delay = min(self._fibonacci(attempt) * base_delay, max_delay)
        elif strategy == RetryStrategy.RANDOM_DELAY:
            delay = random.uniform(1, 10)
        elif strategy == RetryStrategy.IMMEDIATE_RETRY:
            delay = 0
        else:
            delay = base_delay

        # 添加随机抖动
        if jitter and delay > 0:
            jitter_amount = delay * 0.1  # 10%的抖动
            delay += random.uniform(-jitter_amount, jitter_amount)

        # 确保延迟不为负数
        return max(0, delay)

    def _fibonacci(self, n: int) -> int:
        """计算斐波那契数列"""
        if n <= 1:
            return n
        a, b = 0, 1
        for _ in range(2, n + 1):
            a, b = b, a + b
        return b

    def _classify_error(self, error: Exception) -> ErrorType:
        """分类错误类型"""
        error_str = str(error).lower()
        error_class = error.__class__.__name__.lower()

        if any(keyword in error_str for keyword in ['timeout', 'timed out', 'time out']):
            return ErrorType.TIMEOUT
        elif any(keyword in error_str for keyword in ['not found', 'no such element', 'element not found']):
            return ErrorType.ELEMENT_NOT_FOUND
        elif any(keyword in error_str for keyword in ['network', 'connection', 'http', 'url']):
            return ErrorType.NETWORK_ERROR
        elif any(keyword in error_str for keyword in ['navigation', 'page load', 'document unloaded']):
            return ErrorType.NAVIGATION_ERROR
        elif any(keyword in error_str for keyword in ['interaction', 'click', 'button', 'element']):
            return ErrorType.INTERACTION_ERROR
        elif any(keyword in error_str for keyword in ['content load', 'page content', 'load']):
            return ErrorType.CONTENT_LOAD_ERROR
        elif any(keyword in error_str for keyword in ['script', 'javascript', 'eval']):
            return ErrorType.SCRIPT_ERROR
        elif any(keyword in error_str for keyword in ['validation', 'invalid', 'error']):
            return ErrorType.VALIDATION_ERROR
        else:
            return ErrorType.UNKNOWN_ERROR

    async def _record_error(self, error_record: ErrorRecord):
        """记录错误"""
        operation = error_record.operation

        if operation not in self.error_records:
            self.error_records[operation] = []

        self.error_records[operation].append(error_record)

        # 更新性能指标
        error_type = error_record.error_type.value
        if error_type not in self.performance_metrics['error_counts']:
            self.performance_metrics['error_counts'][error_type] = 0
        self.performance_metrics['error_counts'][error_type] += 1

        # 限制错误记录数量
        max_records = 1000
        if len(self.error_records[operation]) > max_records:
            self.error_records[operation] = self.error_records[operation][-max_records:]

        logger.debug(f"记录错误: {error_record.error_type.value} - {error_record.error_message}")

    async def _update_operation_stats(self, operation: str, success: bool, attempts: int, duration: float):
        """更新操作统计"""
        if operation not in self.operation_stats:
            self.operation_stats[operation] = {
                'total_attempts': 0,
                'successful_attempts': 0,
                'failed_attempts': 0,
                'total_duration': 0.0,
                'success_rate': 0.0,
                'average_retries': 0.0
            }

        stats = self.operation_stats[operation]
        stats['total_attempts'] += 1
        stats['total_duration'] += duration

        if success:
            stats['successful_attempts'] += 1
        else:
            stats['failed_attempts'] += 1

        # 计算成功率
        stats['success_rate'] = stats['successful_attempts'] / stats['total_attempts'] if stats['total_attempts'] > 0 else 0

        # 计算平均重试次数
        stats['average_retries'] = (stats['total_attempts'] - stats['successful_attempts']) / stats['total_attempts'] if stats['total_attempts'] > 0 else 0

        # 更新性能指标
        self.performance_metrics['retry_durations'].append(duration)
        if len(self.performance_metrics['retry_durations']) > 1000:
            self.performance_metrics['retry_durations'] = self.performance_metrics['retry_durations'][-1000:]

        # 计算总体成功率
        total_successful = sum(s['successful_attempts'] for s in self.operation_stats.values())
        total_failed = sum(s['failed_attempts'] for s in self.operation_stats.values())
        self.performance_metrics['average_success_rate'] = total_successful / (total_successful + total_failed) if (total_successful + total_failed) > 0 else 0

        logger.debug(f"更新操作统计: {operation} - 成功: {success}, 重试: {attempts}")

    async def _trigger_error_callback(self, error_type: ErrorType, error_record: ErrorRecord):
        """触发错误回调"""
        if error_type.value in self.error_callbacks:
            for callback in self.error_callbacks[error_type.value]:
                try:
                    await callback(error_record)
                except Exception as e:
                    logger.error(f"错误回调执行失败: {e}")

    def add_error_callback(self, error_type: ErrorType, callback: Callable):
        """添加错误回调"""
        if error_type.value not in self.error_callbacks:
            self.error_callbacks[error_type.value] = []
        self.error_callbacks[error_type.value].append(callback)
        logger.info(f"添加错误回调: {error_type.value}")

    async def smart_retry(self, operation: Callable, operation_name: str = None,
                         operation_args: tuple = None, operation_kwargs: Dict[str, Any] = None,
                         adaptive_config: bool = True) -> RetryResult:
        """智能重试，根据错误类型和频率调整策略"""
        if operation_args is None:
            operation_args = ()
        if operation_kwargs is None:
            operation_kwargs = {}

        # 分析历史错误数据
        if adaptive_config and self.operation_stats:
            adaptive_retry_config = await self._analyze_error_patterns()
            logger.info(f"使用自适应重试配置: {adaptive_retry_config}")
        else:
            adaptive_retry_config = self.retry_config

        # 执行重试
        result = await self.execute_with_retry(
            operation, operation_name, operation_args, operation_kwargs, adaptive_retry_config
        )

        return result

    async def _analyze_error_patterns(self) -> RetryConfig:
        """分析错误模式，调整重试配置"""
        config = RetryConfig(**self.config['retry'])

        # 分析高频错误类型
        error_frequencies = self.performance_metrics['error_counts']
        if error_frequencies:
            most_frequent_error = max(error_frequencies.items(), key=lambda x: x[1])
            logger.info(f"高频错误类型: {most_frequent_error[0]} ({most_frequent_error[1]}次)")

            # 如果超时错误频繁，增加超时时间
            if most_frequent_error[0] == ErrorType.TIMEOUT.value:
                config.timeout = min(config.timeout * 1.5, 120)  # 最大120秒
                logger.info(f"调整超时时间: {config.timeout}秒")

            # 如果网络错误频繁，增加重试次数
            if most_frequent_error[0] == ErrorType.NETWORK_ERROR.value:
                config.max_attempts = min(config.max_attempts + 1, 10)  # 最多10次
                logger.info(f"调整最大重试次数: {config.max_attempts}")

        # 分析成功率
        if self.performance_metrics['average_success_rate'] < 0.5:
            # 如果成功率低于50%，降低延迟并增加重试次数
            config.base_delay = max(config.base_delay * 0.8, 0.5)
            config.max_attempts = min(config.max_attempts + 1, 8)
            logger.info(f"低成功率下调整配置: 延迟={config.base_delay}, 重试={config.max_attempts}")

        return config

    async def cleanup_old_errors(self, days: int = 7):
        """清理旧错误记录"""
        cutoff_date = datetime.now() - timedelta(days=days)

        for operation in list(self.error_records.keys()):
            self.error_records[operation] = [
                error for error in self.error_records[operation]
                if datetime.fromisoformat(error.timestamp) > cutoff_date
            ]

            if not self.error_records[operation]:
                del self.error_records[operation]

        logger.info(f"清理 {days} 天前的错误记录")

    def get_error_statistics(self, operation: str = None) -> Dict[str, Any]:
        """获取错误统计信息"""
        if operation:
            if operation in self.operation_stats:
                return self.operation_stats[operation]
            else:
                return {}
        else:
            return {
                'total_operations': len(self.operation_stats),
                'total_attempts': self.total_attempts,
                'total_retries': self.total_retries,
                'total_failures': self.total_failures,
                'error_counts': self.performance_metrics['error_counts'],
                'success_rate': self.performance_metrics['average_success_rate'],
                'operation_stats': self.operation_stats
            }

    def get_error_records(self, operation: str = None, error_type: ErrorType = None,
                          limit: int = 100) -> List[ErrorRecord]:
        """获取错误记录"""
        records = []

        if operation:
            if operation in self.error_records:
                records.extend(self.error_records[operation])
        else:
            for operation_records in self.error_records.values():
                records.extend(operation_records)

        # 按错误类型过滤
        if error_type:
            records = [r for r in records if r.error_type == error_type]

        # 按时间排序
        records.sort(key=lambda x: x.timestamp, reverse=True)

        # 限制数量
        return records[:limit]

    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            'total_attempts': self.total_attempts,
            'total_retries': self.total_retries,
            'total_failures': self.total_failures,
            'success_rate': self.performance_metrics['average_success_rate'],
            'operation_stats': self.operation_stats,
            'error_counts': self.performance_metrics['error_counts'],
            'average_retries': self.performance_metrics['average_retries'],
            'error_records_count': sum(len(records) for records in self.error_records.values()),
            'retry_config': {
                'max_attempts': self.retry_config.max_attempts,
                'base_delay': self.retry_config.base_delay,
                'max_delay': self.retry_config.max_delay,
                'strategy': self.retry_config.strategy.value,
                'timeout': self.retry_config.timeout
            }
        }

    def clear_cache(self):
        """清理缓存"""
        self.error_records.clear()
        self.operation_stats.clear()
        self.performance_metrics = {
            'retry_durations': [],
            'error_counts': {},
            'success_rates': {},
            'average_retries': 0.0,
            'average_success_rate': 0.0
        }

        # 重置统计信息
        self.total_attempts = 0
        self.total_retries = 0
        self.total_failures = 0

        logger.info("重试处理器缓存已清理")

# 使用示例
"""
async def example_usage():
    # 初始化重试处理器
    config = {
        'retry': {
            'max_attempts': 5,
            'base_delay': 2.0,
            'max_delay': 60.0,
            'strategy': 'exponential_backoff',
            'jitter': True,
            'timeout': 45.0
        }
    }

    retry_handler = RetryHandler(config)

    # 添加错误回调
    async def on_timeout_error(error_record):
        print(f"超时错误: {error_record.error_message}")

    async def on_network_error(error_record):
        print(f"网络错误: {error_record.error_message}")

    retry_handler.add_error_callback(ErrorType.TIMEOUT, on_timeout_error)
    retry_handler.add_error_callback(ErrorType.NETWORK_ERROR, on_network_error)

    # 定义一个会失败的操作
    async def failing_operation():
        await asyncio.sleep(0.1)
        raise Exception("模拟网络错误")

    # 执行带重试的操作
    result = await retry_handler.execute_with_retry(
        failing_operation,
        "测试操作",
        operation_kwargs={}
    )

    print(f"操作结果: {result.success}")
    print(f"尝试次数: {result.attempts}")
    print(f"总时间: {result.total_time:.2f}秒")

    # 执行智能重试
    smart_result = await retry_handler.smart_retry(
        failing_operation,
        "智能重试测试"
    )

    print(f"智能重试结果: {smart_result.success}")

    # 获取统计信息
    stats = retry_handler.get_statistics()
    print(f"统计信息: {stats}")

    # 获取错误记录
    error_records = retry_handler.get_error_records(limit=10)
    print(f"错误记录: {len(error_records)}条")

    # 清理缓存
    retry_handler.clear_cache()
"""