#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
新一代页面知识图谱采集系统 - 测试脚本

使用方法:
    python test_system.py
    python test_system.py --platform sauce_demo
    python test_system.py --test basic
"""

import asyncio
import sys
import os
import argparse
import json
from pathlib import Path
from datetime import datetime

# 添加项目路径
sys.path.append(str(Path(__file__).parent))

from utils.logger import setup_logger
from core.session_manager import SessionManager
from core.relationship_builder import RelationshipBuilder
from core.page_deduplicator import PageDeduplicator
from core.dynamic_monitor import DynamicMonitor
from core.manual_intervention import ManualIntervention
from core.iframe_handler import IframeHandler
from core.retry_handler import RetryHandler
from core.phase_collector import PhaseCollector

logger = setup_logger(__name__)

class SystemTester:
    """系统测试器"""

    def __init__(self):
        self.test_results = {}
        self.test_start_time = None
        self.test_end_time = None

    async def run_all_tests(self):
        """运行所有测试"""
        self.test_start_time = datetime.now()
        logger.info("开始系统测试...")

        tests = [
            ("basic_imports", self.test_basic_imports),
            ("neo4j_connection", self.test_neo4j_connection),
            ("session_manager", self.test_session_manager),
            ("relationship_builder", self.test_relationship_builder),
            ("page_deduplicator", self.test_page_deduplicator),
            ("dynamic_monitor", self.test_dynamic_monitor),
            ("manual_intervention", self.test_manual_intervention),
            ("iframe_handler", self.test_iframe_handler),
            ("retry_handler", self.test_retry_handler),
            ("phase_collector", self.test_phase_collector),
            ("integration_test", self.test_integration),
        ]

        for test_name, test_func in tests:
            try:
                logger.info(f"正在运行测试: {test_name}")
                result = await test_func()
                self.test_results[test_name] = {
                    "status": "passed" if result else "failed",
                    "result": result,
                    "timestamp": datetime.now().isoformat()
                }
                logger.info(f"测试 {test_name}: {'通过' if result else '失败'}")
            except Exception as e:
                self.test_results[test_name] = {
                    "status": "error",
                    "error": str(e),
                    "timestamp": datetime.now().isoformat()
                }
                logger.error(f"测试 {test_name} 出错: {e}")

        self.test_end_time = datetime.now()
        await self.generate_test_report()

    async def test_basic_imports(self):
        """测试基本导入"""
        try:
            # 测试核心模块导入
            from core.relationship_builder import RelationshipBuilder
            from core.page_deduplicator import PageDeduplicator
            from core.dynamic_monitor import DynamicMonitor
            from core.manual_intervention import ManualIntervention
            from core.iframe_handler import IframeHandler
            from core.retry_handler import RetryHandler
            from core.phase_collector import PhaseCollector
            from core.session_manager import SessionManager

            # 测试工具模块导入
            from utils.neo4j_client_v3 import Neo4jClient
            from utils.logger import setup_logger

            return True
        except Exception as e:
            logger.error(f"基本导入测试失败: {e}")
            return False

    async def test_neo4j_connection(self):
        """测试Neo4j连接"""
        try:
            from utils.neo4j_client_v3 import Neo4jClient

            # 创建测试连接
            neo4j_client = Neo4jClient(
                uri="bolt://localhost:7687",
                user="neo4j",
                password="password",
                database="test"
            )

            # 测试简单查询
            result = await neo4j_client.execute_query("RETURN 1 as test")
            return len(result) > 0 and result[0].get('test') == 1
        except Exception as e:
            logger.warning(f"Neo4j连接测试失败（可能Neo4j未运行）: {e}")
            return False

    async def test_session_manager(self):
        """测试会话管理器"""
        try:
            from utils.neo4j_client_v3 import Neo4jClient
            from core.session_manager import SessionManager

            # 创建模拟Neo4j客户端
            neo4j_client = None  # 如果没有Neo4j，使用None测试

            config = {
                'max_concurrent_sessions': 3,
                'session_timeout': 60
            }

            session_manager = SessionManager(neo4j_client, config)

            # 测试创建会话
            session_id = await session_manager.create_session(
                name="测试会话",
                start_url="https://example.com",
                session_type=SessionManager.SessionType.STATIC_EXPLORATION
            )

            if session_id:
                await session_manager.start_session(session_id)
                await session_manager.cancel_session(session_id)
                return True
            else:
                return False
        except Exception as e:
            logger.error(f"会话管理器测试失败: {e}")
            return False

    async def test_relationship_builder(self):
        """测试关系构建器"""
        try:
            from utils.neo4j_client_v3 import Neo4jClient
            from core.relationship_builder import RelationshipBuilder, ElementInfo

            neo4j_client = None  # 模拟客户端

            relationship_builder = RelationshipBuilder(neo4j_client)

            # 测试创建元素
            element = ElementInfo(
                id="test_element",
                type="button",
                text="测试按钮",
                position={"x": 100, "y": 200},
                size={"width": 100, "height": 40},
                interactive=True
            )

            # 测试构建关系
            await relationship_builder.build_contains_relationships(
                "https://example.com",
                [element]
            )

            return True
        except Exception as e:
            logger.error(f"关系构建器测试失败: {e}")
            return False

    async def test_page_deduplicator(self):
        """测试页面去重器"""
        try:
            from core.page_deduplicator import PageDeduplicator, PageFingerprint, FingerprintType

            config = {
                'max_depth': 3,
                'max_pages': 10,
                'fingerprint_type': FingerprintType.HASH_SUMMARY.value
            }

            deduplicator = PageDeduplicator(config)

            # 测试页面处理
            result = await deduplicator.process_page(None, "https://example.com", 0)
            return True
        except Exception as e:
            logger.error(f"页面去重器测试失败: {e}")
            return False

    async def test_dynamic_monitor(self):
        """测试动态监控器"""
        try:
            from core.dynamic_monitor import DynamicMonitor

            config = {
                'enabled': True,
                'monitoring_interval': 1
            }

            monitor = DynamicMonitor(config)

            # 测试启动监控（使用模拟页面）
            session_id = await monitor.start_monitoring(None, "https://example.com")

            if session_id:
                await monitor.stop_monitoring()
                return True
            else:
                return False
        except Exception as e:
            logger.error(f"动态监控器测试失败: {e}")
            return False

    async def test_manual_intervention(self):
        """测试手动干预控制器"""
        try:
            from core.manual_intervention import ManualIntervention

            config = {
                'default_mode': 'fully_automatic',
                'enable_automatic_resolution': True
            }

            intervention = ManualIntervention(config)

            # 测试设置操作模式
            await intervention.set_operation_mode(ManualIntervention.OperationMode.FULLY_AUTOMATIC)

            return True
        except Exception as e:
            logger.error(f"手动干预控制器测试失败: {e}")
            return False

    async def test_iframe_handler(self):
        """测试Iframe处理器"""
        try:
            from core.iframe_handler import IframeHandler

            config = {
                'enable_auto_detection': True,
                'max_iframes_per_page': 10
            }

            iframe_handler = IframeHandler(config)

            # 测试开始会话
            session_id = await iframe_handler.start_session("https://example.com")

            if session_id:
                await iframe_handler.end_session()
                return True
            else:
                return False
        except Exception as e:
            logger.error(f"Iframe处理器测试失败: {e}")
            return False

    async def test_retry_handler(self):
        """测试重试处理器"""
        try:
            from core.retry_handler import RetryHandler

            config = {
                'retry': {
                    'max_attempts': 3,
                    'base_delay': 1.0,
                    'strategy': 'fixed_delay'
                }
            }

            retry_handler = RetryHandler(config)

            # 测试执行重试操作
            async def test_operation():
                return "success"

            result = await retry_handler.execute_with_retry(
                test_operation,
                "test_operation"
            )

            return result.success
        except Exception as e:
            logger.error(f"重试处理器测试失败: {e}")
            return False

    async def test_phase_collector(self):
        """测试分阶段采集器"""
        try:
            from core.phase_collector import PhaseCollector, CollectionPhase

            config = {
                'phases': {
                    'static_analysis': {
                        'enabled': True,
                        'timeout': 10.0,
                        'max_elements': 100
                    },
                    'interactive_exploration': {
                        'enabled': False,  # 交互式需要真实浏览器
                        'timeout': 10.0,
                        'max_elements': 50
                    }
                }
            }

            collector = PhaseCollector(config)

            # 测试获取统计信息
            stats = collector.get_statistics()

            return stats['total_collections'] >= 0
        except Exception as e:
            logger.error(f"分阶段采集器测试失败: {e}")
            return False

    async def test_integration(self):
        """集成测试"""
        try:
            from utils.neo4j_client_v3 import Neo4jClient
            from core.relationship_builder import RelationshipBuilder
            from core.page_deduplicator import PageDeduplicator

            # 测试组件间协作
            neo4j_client = None  # 模拟客户端

            relationship_builder = RelationshipBuilder(neo4j_client)
            deduplicator = PageDeduplicator()

            # 测试基本功能集成
            test_elements = [
                {
                    "id": "element1",
                    "type": "button",
                    "text": "按钮1",
                    "position": {"x": 0, "y": 0},
                    "size": {"width": 100, "height": 40}
                }
            ]

            await relationship_builder.build_contains_relationships(
                "https://example.com",
                test_elements
            )

            return True
        except Exception as e:
            logger.error(f"集成测试失败: {e}")
            return False

    async def generate_test_report(self):
        """生成测试报告"""
        try:
            # 计算测试结果
            total_tests = len(self.test_results)
            passed_tests = len([r for r in self.test_results.values() if r['status'] == 'passed'])
            failed_tests = len([r for r in self.test_results.values() if r['status'] == 'failed'])
            error_tests = len([r for r in self.test_results.values() if r['status'] == 'error'])

            duration = (self.test_end_time - self.test_start_time).total_seconds() if self.test_end_time else 0

            # 生成测试报告
            report = {
                "test_summary": {
                    "total_tests": total_tests,
                    "passed_tests": passed_tests,
                    "failed_tests": failed_tests,
                    "error_tests": error_tests,
                    "success_rate": (passed_tests / total_tests * 100) if total_tests > 0 else 0,
                    "duration_seconds": duration
                },
                "test_details": self.test_results,
                "timestamp": datetime.now().isoformat()
            }

            # 保存测试报告
            report_dir = Path("test_reports")
            report_dir.mkdir(exist_ok=True)

            report_filename = f"test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            report_path = report_dir / report_filename

            with open(report_path, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False)

            # 输出测试结果
            print("\n" + "="*60)
            print("系统测试完成!")
            print("="*60)
            print(f"总测试数: {total_tests}")
            print(f"通过: {passed_tests}")
            print(f"失败: {failed_tests}")
            print(f"错误: {error_tests}")
            print(f"成功率: {report['test_summary']['success_rate']:.1f}%")
            print(f"耗时: {duration:.2f}秒")
            print("="*60)
            print(f"详细报告已保存至: {report_path}")

            # 显示失败的测试
            if failed_tests > 0 or error_tests > 0:
                print("\n失败的测试:")
                for test_name, result in self.test_results.items():
                    if result['status'] != 'passed':
                        print(f"  - {test_name}: {result.get('error', result['status'])}")

            return report

        except Exception as e:
            logger.error(f"生成测试报告失败: {e}")
            return None

async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='新一代页面知识图谱采集系统 - 测试脚本')
    parser.add_argument('--test', type=str, help='运行指定测试 (basic, neo4j, all)')
    parser.add_argument('--platform', type=str, help='使用预配置平台测试')
    parser.add_argument('--verbose', action='store_true', help='详细输出')

    args = parser.parse_args()

    if args.verbose:
        import utils.logger
        utils.logger.set_level('DEBUG')

    tester = SystemTester()

    try:
        if args.test:
            # 运行指定测试
            test_map = {
                'basic': tester.test_basic_imports,
                'neo4j': tester.test_neo4j_connection,
                'session': tester.test_session_manager,
                'all': tester.run_all_tests
            }

            if args.test in test_map:
                result = await test_map[args.test]()
                print(f"测试 {args.test}: {'通过' if result else '失败'}")
            else:
                print(f"未知的测试: {args.test}")
        else:
            # 运行所有测试
            await tester.run_all_tests()

    except KeyboardInterrupt:
        print("\n测试被用户中断")
    except Exception as e:
        logger.error(f"测试运行失败: {e}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())