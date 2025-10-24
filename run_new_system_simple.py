#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
新一代页面知识图谱采集系统 - 简化版本

使用方法:
    python run_new_system_simple.py --url https://example.com
    python run_new_system_simple.py --platform sauce_demo
"""

import asyncio
import sys
import os
import json
import argparse
import yaml
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any

# 添加项目路径
sys.path.append(str(Path(__file__).parent))

# 设置简单的日志
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class SimpleGraphBuilder:
    """简化版页面知识图谱构建器"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.session_id = None
        self.start_url = None
        self.platform_name = None
        self.start_time = None
        self.end_time = None
        self.total_elements = 0
        self.total_relationships = 0
        self.browser = None
        self.page = None

    async def initialize(self):
        """初始化系统"""
        logger.info("正在初始化简化版页面知识图谱构建器...")

        try:
            # 初始化Playwright
            from playwright.async_api import async_playwright
            self.playwright = await async_playwright().start()

            # 启动浏览器
            browser_config = self.config.get('playwright', {})
            self.browser = await self.playwright.chromium.launch(
                headless=browser_config.get('headless', False)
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

            logger.info("初始化完成")
            return True

        except Exception as e:
            logger.error(f"初始化失败: {e}")
            return False

    async def build_graph(self, url: str, platform_name: str = None) -> Dict[str, Any]:
        """构建页面知识图谱"""
        self.start_url = url
        self.platform_name = platform_name
        self.start_time = datetime.now()

        logger.info(f"开始构建页面知识图谱: {url}")
        logger.info(f"平台名称: {platform_name}")

        try:
            # 导航到目标URL
            logger.info(f"正在导航到: {url}")
            await self.page.goto(url, timeout=30000, wait_until='domcontentloaded')

            # 等待页面加载
            await self.page.wait_for_timeout(3000)

            # 采集页面元素
            elements = await self._collect_elements()

            # 构建关系
            relationships = await self._build_relationships(elements)

            # 执行交互
            await self._perform_interactions()

            # 更新统计
            self.total_elements = len(elements)
            self.total_relationships = len(relationships)

            self.end_time = datetime.now()

            # 生成报告
            report = await self._generate_report(elements, relationships)

            logger.info("页面知识图谱构建完成")
            return report

        except Exception as e:
            logger.error(f"构建图谱失败: {e}")
            raise

    async def _collect_elements(self) -> List[Dict[str, Any]]:
        """采集页面所有元素"""
        try:
            elements = []

            # 获取页面标题
            title = await self.page.title()
            if title:
                elements.append({
                    'id': f"title_{hash(title)}",
                    'type': 'title',
                    'text': title,
                    'position': {'x': 0, 'y': 0},
                    'size': {'width': 100, 'height': 30},
                    'interactive': False
                })

            # 获取所有文本元素
            text_elements = await self.page.evaluate("""
                () => {
                    const texts = [];
                    const walker = document.createTreeWalker(
                        document.body,
                        NodeFilter.SHOW_TEXT,
                        null,
                        false
                    );

                    let node;
                    while (node = walker.nextNode()) {
                        const text = node.textContent.trim();
                        if (text.length > 5) {
                            const rect = node.parentElement?.getBoundingClientRect();
                            texts.push({
                                text: text,
                                position: rect ? {x: rect.left, y: rect.top} : {x: 0, y: 0},
                                size: rect ? {width: rect.width, height: rect.height} : {width: 0, height: 0},
                                interactive: false
                            });
                        }
                    }
                    return texts;
                }
            """)

            for i, text_data in enumerate(text_elements):
                elements.append({
                    'id': f"text_{i}_{hash(text_data['text'])}",
                    'type': 'text',
                    'text': text_data['text'],
                    'position': text_data['position'],
                    'size': text_data['size'],
                    'interactive': False
                })

            # 获取所有可交互元素
            interactive_elements = await self.page.query_selector_all("""
                button, input, select, textarea, a[href],
                [role="button"], [role="link"], [role="menuitem"],
                .btn, .button, .clickable, .link
            """)

            for i, element in enumerate(interactive_elements):
                try:
                    text = await element.inner_text()
                    tag_name = await element.get_attribute('tag_name')
                    element_type = tag_name or element.get_attribute('role') or 'unknown'

                    # 获取元素位置和大小
                    box = await element.bounding_box()
                    position = {'x': box['x'] if box else 0, 'y': box['y'] if box else 0}
                    size = {'width': box['width'] if box else 0, 'height': box['height'] if box else 0}

                    # 检查元素是否可见
                    is_visible = await self.page.evaluate("""
                        (element) => {
                            const rect = element.getBoundingClientRect();
                            const style = window.getComputedStyle(element);
                            return style.display !== 'none' &&
                                   style.visibility !== 'hidden' &&
                                   style.opacity !== '0' &&
                                   rect.width > 0 && rect.height > 0;
                        }
                    """, element)

                    if is_visible:
                        elements.append({
                            'id': f"interactive_{i}_{hash(text)}",
                            'type': element_type,
                            'text': text.strip() if text else f"按钮{i+1}",
                            'position': position,
                            'size': size,
                            'interactive': True
                        })
                except Exception as e:
                    logger.debug(f"交互元素收集失败: {e}")
                    continue

            logger.info(f"采集完成: {len(elements)} 个元素")
            return elements

        except Exception as e:
            logger.error(f"元素采集失败: {e}")
            return []

    async def _build_relationships(self, elements: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """构建关系"""
        try:
            relationships = []

            # 构建页面包含关系
            for element in elements:
                relationship = {
                    'from_id': f"page_{hash(self.start_url) % 10000}",
                    'to_id': element['id'],
                    'type': 'CONTAINS',
                    'properties': {
                        'element_type': element['type'],
                        'element_text': element['text'][:100],
                        'element_position': element['position'],
                        'element_size': element['size'],
                        'element_interactive': element['interactive'],
                        'page_url': self.start_url
                    }
                }
                relationships.append(relationship)

            # 构建交互关系
            interactive_elements = [e for e in elements if e['interactive']]
            for element in interactive_elements:
                relationship = {
                    'from_id': element['id'],
                    'to_id': f"target_{hash(element['text']) % 10000}",
                    'type': 'CLICK',
                    'properties': {
                        'element_type': element['type'],
                        'element_text': element['text'],
                        'target': element.get('href', '无链接')
                    }
                }
                relationships.append(relationship)

            logger.info(f"关系构建完成: {len(relationships)} 个关系")
            return relationships

        except Exception as e:
            logger.error(f"关系构建失败: {e}")
            return []

    async def _perform_interactions(self) -> int:
        """执行页面交互"""
        try:
            interactions_count = 0
            interactive_elements = await self.page.query_selector_all("""
                button, input, select, textarea, a[href],
                [role="button"], [role="link"], [role="menuitem"],
                .btn, .button, .clickable, .link
            """)

            # 限制交互数量以避免无限循环
            max_interactions = 5
            for i, element in enumerate(interactive_elements[:max_interactions]):
                try:
                    # 检查元素是否可见
                    is_visible = await self.page.evaluate("""
                        (element) => {
                            const rect = element.getBoundingClientRect();
                            const style = window.getComputedStyle(element);
                            return style.display !== 'none' &&
                                   style.visibility !== 'hidden' &&
                                   style.opacity !== '0' &&
                                   rect.width > 0 && rect.height > 0;
                        }
                    """, element)

                    if not is_visible:
                        logger.debug(f"元素不可见，跳过: {i}")
                        continue

                    text = await element.inner_text()
                    element_type = await element.get_attribute('tag_name')

                    logger.info(f"执行交互: {element_type} - {text}")

                    # 执行点击或悬停操作
                    await element.hover()
                    await element.click()

                    interactions_count += 1
                    logger.info(f"交互成功: {text}")

                    # 等待页面响应
                    await self.page.wait_for_timeout(2000)

                except Exception as e:
                    logger.warning(f"交互失败 {i}: {e}")
                    continue

            logger.info(f"交互完成: {interactions_count} 次交互")
            return interactions_count

        except Exception as e:
            logger.error(f"交互执行失败: {e}")
            return 0

    async def _generate_report(self, elements: List[Dict[str, Any]], relationships: List[Dict[str, Any]]) -> Dict[str, Any]:
        """生成报告"""
        try:
            duration = (self.end_time - self.start_time).total_seconds() if self.end_time else 0

            # 统计信息
            element_types = {}
            for element in elements:
                element_type = element['type']
                element_types[element_type] = element_types.get(element_type, 0) + 1

            relationship_types = {}
            for relationship in relationships:
                rel_type = relationship['type']
                relationship_types[rel_type] = relationship_types.get(rel_type, 0) + 1

            report = {
                'session_info': {
                    'session_id': f"session_{int(time.time())}",
                    'start_url': self.start_url,
                    'platform_name': self.platform_name,
                    'start_time': self.start_time.isoformat() if self.start_time else None,
                    'end_time': self.end_time.isoformat() if self.end_time else None,
                    'duration_seconds': duration
                },
                'collection_summary': {
                    'total_elements': len(elements),
                    'total_relationships': len(relationships),
                    'element_types': element_types,
                    'relationship_types': relationship_types
                },
                'elements': elements,
                'relationships': relationships,
                'generated_at': datetime.now().isoformat()
            }

            # 保存报告
            await self._save_report(report)

            return report

        except Exception as e:
            logger.error(f"生成报告失败: {e}")
            return {'error': str(e)}

    async def _save_report(self, report: Dict[str, Any]):
        """保存报告"""
        try:
            # 创建报告目录
            report_dir = Path("reports")
            report_dir.mkdir(exist_ok=True)

            # 生成文件名
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            report_filename = f"simple_graph_report_{timestamp}.json"
            report_path = report_dir / report_filename

            # 保存JSON报告
            with open(report_path, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False)

            logger.info(f"报告已保存: {report_path}")

            # 同时生成Markdown报告
            markdown_report = self._generate_markdown_report(report)
            markdown_path = report_dir / f"simple_graph_report_{timestamp}.md"
            with open(markdown_path, 'w', encoding='utf-8') as f:
                f.write(markdown_report)

            logger.info(f"Markdown报告已保存: {markdown_path}")

        except Exception as e:
            logger.error(f"保存报告失败: {e}")

    def _generate_markdown_report(self, report: Dict[str, Any]) -> str:
        """生成Markdown格式报告"""
        try:
            md_content = f"""# 简化版页面知识图谱采集报告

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

## 元素类型分布
"""
            for elem_type, count in report['collection_summary']['element_types'].items():
                md_content += f"- **{elem_type}**: {count}\n"

            md_content += "\n## 关系类型分布\n"
            for rel_type, count in report['collection_summary']['relationship_types'].items():
                md_content += f"- **{rel_type}**: {count}\n"

            md_content += f"\n## 报告生成时间\n{report['generated_at']}"

            return md_content

        except Exception as e:
            logger.error(f"生成Markdown报告失败: {e}")
            return f"报告生成失败: {e}"

    async def cleanup(self):
        """清理资源"""
        try:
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
        'playwright': {
            'headless': False,
            'timeout': 30000,
            'viewport': {'width': 1280, 'height': 720},
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
    }

async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='简化版页面知识图谱采集系统')
    parser.add_argument('--url', type=str, help='目标URL')
    parser.add_argument('--platform', type=str, help='平台名称')
    parser.add_argument('--config', type=str, help='配置文件路径')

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

    try:
        # 创建构建器
        builder = SimpleGraphBuilder(config)

        # 初始化
        if not await builder.initialize():
            logger.error("初始化失败")
            sys.exit(1)

        # 构建图谱
        result = await builder.build_graph(target_url, args.platform)

        # 输出结果摘要
        print("\n" + "="*50)
        print("简化版页面知识图谱构建完成!")
        print("="*50)
        print(f"目标URL: {target_url}")
        print(f"平台名称: {args.platform}")
        print(f"会话ID: {result['session_info']['session_id']}")
        print(f"元素数量: {result['collection_summary']['total_elements']}")
        print(f"关系数量: {result['collection_summary']['total_relationships']}")
        print(f"耗时: {result['session_info']['duration_seconds']:.2f}秒")
        print("="*50)
        print(f"详细报告已保存至: reports/simple_graph_report_*.json")

        # 清理资源
        await builder.cleanup()

    except Exception as e:
        logger.error(f"程序执行失败: {e}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())