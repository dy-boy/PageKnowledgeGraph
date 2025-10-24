#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
新一代页面知识图谱采集系统 - 主执行程序

使用方法:
    python run_new_system.py --url <目标URL> [--config <配置文件路径>]
    python run_new_system.py --platform <平台名称> [--config <配置文件路径>]

示例:
    python run_new_system.py --url https://example.com
    python run_new_system.py --platform sauce_demo --config config/new_system_config.yaml
"""

import asyncio
import sys
import os
import argparse
import json
import yaml
import time
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime

# 添加项目路径
sys.path.append(str(Path(__file__).parent))

from utils.neo4j_client_v3 import Neo4jClient
from utils.logger import setup_logger
from core.session_manager import SessionManager
from core.relationship_builder import RelationshipBuilder, ElementInfo
from core.page_deduplicator import PageDeduplicator
from core.dynamic_monitor import DynamicMonitor
from core.manual_intervention import ManualIntervention
from core.iframe_handler import IframeHandler
from core.retry_handler import RetryHandler
from core.phase_collector import PhaseCollector

logger = setup_logger(__name__)

class PageGraphBuilder:
    """页面知识图谱主构��器"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.neo4j_client = None
        self.session_manager = None
        self.relationship_builder = None
        self.page_deduplicator = None
        self.dynamic_monitor = None
        self.manual_intervention = None
        self.iframe_handler = None
        self.retry_handler = None
        self.phase_collector = None

        # Playwright
        self.browser = None
        self.page = None

        # 会话信息
        self.session_id = None
        self.start_url = None
        self.platform_name = None

        # 统计信息
        self.start_time = None
        self.end_time = None
        self.total_pages = 0
        self.total_elements = 0
        self.total_relationships = 0

    async def initialize(self):
        """初始化所有组件"""
        logger.info("正在初始化页面知识图谱构建器...")

        try:
            # 初始化Neo4j客户端
            neo4j_config = self.config.get('neo4j', {})
            self.neo4j_client = Neo4jClient(
                uri=neo4j_config.get('uri', 'bolt://localhost:7687'),
                user=neo4j_config.get('user', 'neo4j'),
                password=neo4j_config.get('password', 'password'),
                database=neo4j_config.get('database', 'page_graphs')
            )

            # 等待Neo4j连接
            await asyncio.sleep(1)

            # 初始化会话管理器
            self.session_manager = SessionManager(self.neo4j_client, self.config.get('session', {}))

            # 初始化关系构建器
            self.relationship_builder = RelationshipBuilder(self.neo4j_client)

            # 初始化页面去重器
            self.page_deduplicator = PageDeduplicator(self.config.get('page_deduplication', {}))

            # 初始化动态监控器
            self.dynamic_monitor = DynamicMonitor(self.config.get('dynamic_monitor', {}))

            # 初始化手动干预控制器
            self.manual_intervention = ManualIntervention(self.config.get('manual_intervention', {}))

            # 初始化Iframe处理器
            self.iframe_handler = IframeHandler(self.config.get('iframe_handler', {}))

            # 初始化重试处理器
            self.retry_handler = RetryHandler(self.config.get('retry', {}))

            # 初始化分阶段采集器
            self.phase_collector = PhaseCollector(self.config.get('phase_collection', {}))

            # 初始化Playwright
            from playwright.async_api import async_playwright
            self.playwright = await async_playwright().start()

            # 启动浏览器
            browser_config = self.config.get('playwright', {})
            self.browser = await self.playwright.chromium.launch(
                headless=browser_config.get('headless', False),
                timeout=browser_config.get('timeout', 30000)
            )

            # 创建页面
            self.page = await self.browser.new_page()

            # 设置视口大小
            viewport = browser_config.get('viewport', {'width': 1280, 'height': 720})
            await self.page.set_viewport_size({
                "width": viewport['width'],
                "height": viewport['height']
            })

            # 设置用户代理
            user_agent = browser_config.get('user_agent')
            if user_agent:
                await self.page.set_extra_http_headers({'User-Agent': user_agent})

            logger.info("所有组件初始化完成")

        except Exception as e:
            logger.error(f"初始化失败: {e}")
            raise

    async def build_graph(self, url: str, platform_name: str = None) -> Dict[str, Any]:
        """构建页面知识图谱"""
        self.start_url = url
        self.platform_name = platform_name
        self.start_time = datetime.now()

        logger.info(f"开始构建页面知识图谱: {url}")
        logger.info(f"平台名称: {platform_name}")

        try:
            # 创建会话
            session_name = f"{platform_name}_graph" if platform_name else f"graph_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            self.session_id = await self.session_manager.create_session(
                name=session_name,
                start_url=url,
                session_type=SessionManager.SessionType.HYBRID_EXPLORATION
            )

            # 启动会话
            await self.session_manager.start_session(self.session_id)

            # 开始采集
            collection_results = await self._collect_page_content(url)

            # 构建关系
            await self._build_relationships(collection_results)

            # 完成会话
            await self.session_manager.complete_session(self.session_id)

            self.end_time = datetime.now()

            # 生成报告
            report = await self._generate_report(collection_results)

            logger.info("页面知识图谱构建完成")
            return report

        except Exception as e:
            logger.error(f"构建图谱失败: {e}")
            await self._handle_error(e)
            raise

    async def _collect_page_content(self, url: str) -> Dict[str, Any]:
        """采集页面内容"""
        try:
            # 导航到目标URL
            await self.page.goto(url, timeout=30000, wait_until='networkidle')

            # 等待页面加载
            await self.page.wait_for_timeout(3000)

            # 开始动态监控
            monitor_session_id = await self.dynamic_monitor.start_monitoring(self.page, url)

            # 分阶段采集
            phase_results = await self.phase_collector.collect_all_phases(self.page)

            # 处理Iframe
            iframes = await self.iframe_handler.detect_iframes(self.page)
            iframe_elements = []
            for iframe_info in iframes:
                await self.iframe_handler.process_iframe_content(self.page, iframe_info)
                iframe_elements.extend(iframe_info.elements)

            # 合并所有采集结果
            all_elements = []
            all_relationships = []

            for phase_result in phase_results.values():
                all_elements.extend(phase_result.elements)
                all_relationships.extend(phase_result.relationships)

            # 添加Iframe元素
            all_elements.extend(iframe_elements)

            # 去重
            unique_elements = self._deduplicate_elements(all_elements)
            unique_relationships = self._deduplicate_relationships(all_relationships)

            # 更新统计信息
            self.total_elements = len(unique_elements)
            self.total_relationships = len(unique_relationships)

            # 保存到会话
            page_node = {
                'node_id': f"page_{hash(url) % 10000}_{int(time.time())}",
                'url': url,
                'title': await self.page.title(),
                'timestamp': datetime.now().isoformat(),
                'depth': 0,
                'elements': unique_elements,
                'relationships': unique_relationships
            }

            await self.session_manager.add_page_to_session(self.session_id, page_node)

            # 停止动态监控
            await self.dynamic_monitor.stop_monitoring()

            return {
                'elements': unique_elements,
                'relationships': unique_relationships,
                'iframes': [iframe_info.to_dict() for iframe_info in iframes],
                'phase_results': {k: v.to_dict() for k, v in phase_results.items()},
                'monitoring_data': await self.dynamic_monitor.get_session_data()
            }

        except Exception as e:
            logger.error(f"采集页面内容失败: {e}")
            raise

    def _deduplicate_elements(self, elements: List[Any]) -> List[Any]:
        """去重元素"""
        seen_ids = set()
        unique_elements = []

        for element in elements:
            if hasattr(element, 'id') and element.id not in seen_ids:
                seen_ids.add(element.id)
                unique_elements.append(element)

        return unique_elements

    def _deduplicate_relationships(self, relationships: List[Any]) -> List[Any]:
        """去重关系"""
        seen_keys = set()
        unique_relationships = []

        for rel in relationships:
            if hasattr(rel, 'from_id') and hasattr(rel, 'to_id') and hasattr(rel, 'type'):
                key = (rel.from_id, rel.to_id, rel.type.value)
                if key not in seen_keys:
                    seen_keys.add(key)
                    unique_relationships.append(rel)

        return unique_relationships

    async def _build_relationships(self, collection_results: Dict[str, Any]):
        """构建关系"""
        try:
            # 构建包含关系
            await self.relationship_builder.build_contains_relationships(
                self.start_url,
                collection_results['elements']
            )

            # 构建交互关系
            await self.relationship_builder.build_action_relationships(
                collection_results.get('interactions', [])
            )

            # 构建层级关系
            await self.relationship_builder.build_hierarchy_relationships(
                collection_results['elements']
            )

            # 保存所有关系到Neo4j
            await self.relationship_builder.save_all_relationships()

        except Exception as e:
            logger.error(f"构建关系失败: {e}")
            raise

    async def _handle_error(self, error: Exception):
        """处理错误"""
        try:
            if self.session_id:
                await self.session_manager.cancel_session(self.session_id)
        except Exception as cancel_error:
            logger.error(f"取消会话失败: {cancel_error}")

    async def _generate_report(self, collection_results: Dict[str, Any]) -> Dict[str, Any]:
        """生成报告"""
        try:
            duration = (self.end_time - self.start_time).total_seconds() if self.end_time else 0

            # 获取会话统计
            session_stats = await self.session_manager.get_session_metrics(self.session_id)

            # 获取关系构建统计
            relationship_stats = await self.relationship_builder.get_relationship_statistics()

            # 获取分阶段采集统计
            phase_stats = self.phase_collector.get_statistics()

            report = {
                'session_info': {
                    'session_id': self.session_id,
                    'start_url': self.start_url,
                    'platform_name': self.platform_name,
                    'start_time': self.start_time.isoformat() if self.start_time else None,
                    'end_time': self.end_time.isoformat() if self.end_time else None,
                    'duration_seconds': duration
                },
                'collection_summary': {
                    'total_elements': self.total_elements,
                    'total_relationships': self.total_relationships,
                    'total_iframes': len(collection_results.get('iframes', [])),
                    'phase_results_count': len(collection_results.get('phase_results', {}))
                },
                'detailed_statistics': {
                    'session': session_stats.metrics if session_stats else {},
                    'relationships': relationship_stats,
                    'phases': phase_stats,
                    'monitoring': collection_results.get('monitoring_data', {})
                },
                'configuration': self.config,
                'generated_at': datetime.now().isoformat()
            }

            # 保存报告
            await self._save_report(report)

            return report

        except Exception as e:
            logger.error(f"生成报告失败: {e}")
            return {
                'error': str(e),
                'session_info': {
                    'session_id': self.session_id,
                    'start_url': self.start_url,
                    'platform_name': self.platform_name
                }
            }

    async def _save_report(self, report: Dict[str, Any]):
        """保存报告"""
        try:
            # 创建报告目录
            report_dir = Path(self.config.get('output', {}).get('report_dir', 'reports'))
            report_dir.mkdir(parents=True, exist_ok=True)

            # 生成文件名
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            report_filename = f"page_graph_report_{timestamp}.json"
            report_path = report_dir / report_filename

            # 保存JSON报告
            with open(report_path, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False)

            logger.info(f"报告已保存: {report_path}")

            # 同时生成Markdown报告
            markdown_report = self._generate_markdown_report(report)
            markdown_path = report_dir / f"page_graph_report_{timestamp}.md"
            with open(markdown_path, 'w', encoding='utf-8') as f:
                f.write(markdown_report)

            logger.info(f"Markdown报告已保存: {markdown_path}")

        except Exception as e:
            logger.error(f"保存报告失败: {e}")

    def _generate_markdown_report(self, report: Dict[str, Any]) -> str:
        """生成Markdown格式报告"""
        try:
            md_content = f"""# 页面知识图谱采集报告

## 基本信息
- **会话ID**: {report['session_info']['session_id']}
- **目标URL**: {report['session_info']['start_url']}
- **平台名称**: {report['session_info']['platform_name']}
- **开始时间**: {report['session_info']['start_time']}
- **结束时间**: {report['session_info']['end_time']}
- **耗时**: {report['session_info']['duration_seconds']:.2f}秒

## 采集摘要
- **元素总数**: {report['collection_summary']['total_elements']}
- **关系总数**: {report['collection_summary']['total_relationships']}
- **Iframe数量**: {report['collection_summary']['total_iframes']}
- **阶段结果数**: {report['collection_summary']['phase_results_count']}

## 详细统计

### 会话统计
"""
            if report['detailed_statistics']['session']:
                for key, value in report['detailed_statistics']['session'].items():
                    md_content += f"- **{key}**: {value}\n"

            md_content += "\n### 关系统计\n"
            if report['detailed_statistics']['relationships']:
                md_content += f"- **总关系数**: {report['detailed_statistics']['relationships']['total_relationships']}\n"
                md_content += f"- **元素类型数**: {report['detailed_statistics']['relationships']['total_elements']}\n"
                md_content += f"- **页面数**: {report['detailed_statistics']['relationships']['total_pages']}\n"

            md_content += "\n### 关系类型分布\n"
            if report['detailed_statistics']['relationships']['relationship_types']:
                for rel_type, count in report['detailed_statistics']['relationships']['relationship_types'].items():
                    md_content += f"- **{rel_type}**: {count}\n"

            md_content += "\n### 元素类型分布\n"
            if report['detailed_statistics']['relationships']['element_types']:
                for elem_type, count in report['detailed_statistics']['relationships']['element_types'].items():
                    md_content += f"- **{elem_type}**: {count}\n"

            md_content += f"\n## 监控数据\n"
            if report['detailed_statistics']['monitoring']:
                monitoring_data = report['detailed_statistics']['monitoring']
                md_content += f"- **监控会话ID**: {monitoring_data.get('session_id', 'N/A')}\n"
                md_content += f"- **元素数量**: {monitoring_data.get('element_count', 0)}\n"
                md_content += f"- **变更数量**: {monitoring_data.get('mutation_count', 0)}\n"
                md_content += f"- **可见性变更**: {monitoring_data.get('intersection_count', 0)}\n"

            md_content += f"\n## 报告生成时间\n{report['generated_at']}"

            return md_content

        except Exception as e:
            logger.error(f"生成Markdown报告失败: {e}")
            return f"报告生成失败: {e}"

    async def cleanup(self):
        """清理资源"""
        try:
            # 清理各个组件
            if self.relationship_builder:
                self.relationship_builder.clear_cache()
            if self.page_deduplicator:
                self.page_deduplicator.clear_cache()
            if self.dynamic_monitor:
                self.dynamic_monitor.clear_cache()
            if self.manual_intervention:
                self.manual_intervention.clear_cache()
            if self.iframe_handler:
                self.iframe_handler.clear_cache()
            if self.retry_handler:
                self.retry_handler.clear_cache()
            if self.phase_collector:
                self.phase_collector.clear_cache()
            if self.session_manager:
                self.session_manager.clear_cache()

            # 清理Playwright资源
            if self.page:
                await self.page.close()
            if self.browser:
                await self.browser.close()
            if hasattr(self, 'playwright'):
                await self.playwright.stop()

            logger.info("资源清理完成")

        except Exception as e:
            logger.error(f"清理资源失败: {e}")

def load_config(config_path: str) -> Dict[str, Any]:
    """加载配置文件"""
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            if config_path.endswith('.yaml') or config_path.endswith('.yml'):
                return yaml.safe_load(f)
            else:
                return json.load(f)
    except FileNotFoundError:
        logger.error(f"配置文件不存在: {config_path}")
        return {}
    except Exception as e:
        logger.error(f"加载配置文件失败: {e}")
        return {}

def get_default_config() -> Dict[str, Any]:
    """获取默认配置"""
    return {
        'neo4j': {
            'uri': 'bolt://localhost:7687',
            'user': 'neo4j',
            'password': 'password',
            'database': 'page_graphs'
        },
        'playwright': {
            'headless': False,
            'timeout': 30000,
            'viewport': {'width': 1280, 'height': 720},
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        },
        'session': {
            'max_concurrent_sessions': 5,
            'session_timeout': 3600,
            'enable_auto_cleanup': True
        },
        'page_deduplication': {
            'max_depth': 5,
            'max_pages': 100,
            'fingerprint_type': 'hash_summary',
            'duplicate_threshold': 0.95
        },
        'dynamic_monitor': {
            'enabled': True,
            'mutation_observer': True,
            'intersection_observer': True,
            'monitoring_interval': 2
        },
        'manual_intervention': {
            'default_mode': 'hybrid',
            'enable_automatic_resolution': True,
            'intervention_timeout': 120
        },
        'iframe_handler': {
            'enable_auto_detection': True,
            'enable_dynamic_loading': True,
            'max_iframes_per_page': 50
        },
        'retry': {
            'max_attempts': 3,
            'base_delay': 1.0,
            'max_delay': 30.0,
            'strategy': 'exponential_backoff'
        },
        'phase_collection': {
            'phases': {
                'static_analysis': {'enabled': True, 'timeout': 30.0, 'max_elements': 1000},
                'interactive_exploration': {'enabled': True, 'timeout': 60.0, 'max_elements': 500},
                'dynamic_monitoring': {'enabled': True, 'timeout': 120.0}
            }
        },
        'output': {
            'report_dir': 'reports'
        }
    }

async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='新一代页面知识图谱采集系统')
    parser.add_argument('--url', type=str, help='目标URL')
    parser.add_argument('--platform', type=str, help='平台名称')
    parser.add_argument('--config', type=str, help='配置文件路径')
    parser.add_argument('--output', type=str, help='输出报告路径')

    args = parser.parse_args()

    # 获取目标URL
    if args.url:
        target_url = args.url
    elif args.platform:
        # 从配置文件中获取平台URL
        config_data = load_config(args.config) if args.config else get_default_config()
        platform_urls = config_data.get('platforms', {})
        target_url = platform_urls.get(args.platform)
        if not target_url:
            logger.error(f"未找到平台 '{args.platform}' 的URL配置")
            sys.exit(1)
    else:
        logger.error("请指定 --url 或 --platform 参数")
        sys.exit(1)

    # 加载配置
    if args.config:
        config = load_config(args.config)
        # 如果配置不完整，使用默认配置补充
        default_config = get_default_config()
        for key, value in default_config.items():
            if key not in config:
                config[key] = value
    else:
        config = get_default_config()

    # 设置输出目录
    if args.output:
        config['output']['report_dir'] = args.output

    try:
        # 创建构建器
        builder = PageGraphBuilder(config)

        # 初始化
        await builder.initialize()

        # 构建图谱
        result = await builder.build_graph(target_url, args.platform)

        # 输出结果摘要
        print("\n" + "="*50)
        print("页面知识图谱构建完成!")
        print("="*50)
        print(f"目标URL: {target_url}")
        print(f"平台名称: {args.platform}")
        print(f"会话ID: {result['session_info']['session_id']}")
        print(f"元素数量: {result['collection_summary']['total_elements']}")
        print(f"关系数量: {result['collection_summary']['total_relationships']}")
        print(f"耗时: {result['session_info']['duration_seconds']:.2f}秒")
        print("="*50)

        # 清理资源
        await builder.cleanup()

    except Exception as e:
        logger.error(f"程序执行失败: {e}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())