"""
Web交互路径知识图谱系统 V3 - 主程序
DFS深度优先探索策略 - 记录完整操作序列
"""
import asyncio
import argparse
import sys
from pathlib import Path
import yaml
from playwright.async_api import async_playwright
from loguru import logger

# 添加项目根目录
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# 直接导入模块
import importlib.util

def load_module(name, path):
    """动态加载模块"""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

# 加载模块
neo4j_v3_module = load_module("neo4j_client_v3", project_root / "utils" / "neo4j_client_v3.py")
llm_vision_module = load_module("llm_vision_analyzer_improved", project_root / "utils" / "llm_vision_analyzer_improved.py")
login_manager_module = load_module("login_manager", project_root / "auth" / "login_manager.py")
input_matcher_module = load_module("input_value_matcher", project_root / "utils" / "input_value_matcher.py")
explorer_v3_module = load_module("explorer_v3", project_root / "core" / "explorer_v3.py")

Neo4jClient = neo4j_v3_module.Neo4jClient
LLMVisionAnalyzer = llm_vision_module.LLMVisionAnalyzer
LoginManager = login_manager_module.LoginManager
InputValueMatcher = input_matcher_module.InputValueMatcher
InteractionExplorer = explorer_v3_module.InteractionExplorer


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description="Web交互路径知识图谱系统 V3 - 操作序列链路模型"
    )
    parser.add_argument(
        "--url",
        type=str,
        help="起始URL"
    )
    parser.add_argument(
        "--platform",
        type=str,
        required=False,
        default="generic",
        help="平台名称 (sauce_demo | mssp_platform | generic)"
    )
    parser.add_argument(
        "--clear-db",
        action="store_true",
        help="清空数据库"
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="无头模式"
    )
    parser.add_argument(
        "--disable-llm",
        action="store_true",
        help="禁用LLM视觉分析"
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config/settings.yaml",
        help="配置文件路径 (默认: config/settings.yaml)"
    )
    return parser.parse_args()


async def main():
    """主函数"""
    args = parse_args()

    # 加载配置
    config_file = project_root / args.config
    with open(config_file, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    # 配置日志
    logger.remove()
    logger.add(
        sys.stdout,
        format=config['logging']['format'],
        level=config['logging']['level']
    )

    logger.info("=" * 70)
    logger.info("🎯 Web交互路径知识图谱系统 V3")
    logger.info("   操作序列链路模型 - 支持链路验证")
    logger.info("=" * 70)
    logger.info(f"平台: {args.platform}")
    logger.info(f"LLM视觉分析: {'禁用' if args.disable_llm else '启用'}")
    logger.info(f"模型版本: V3 (Page -> UIElement -> Page)")
    logger.info("=" * 70)

    # 1. 连接Neo4j
    logger.info("\n📊 连接Neo4j...")
    neo4j = Neo4jClient(
        uri=config['neo4j']['uri'],
        user=config['neo4j']['user'],
        password=config['neo4j']['password']
    )

    if not neo4j.connect():
        logger.error("❌ Neo4j连接失败")
        return

    # 清空数据库
    if args.clear_db:
        logger.info("🗑️  清空数据库...")
        neo4j.clear_database()

    # 2. 初始化LLM视觉分析器
    llm_vision = None
    enable_llm = not args.disable_llm and config['llm_vision']['enabled']
    page_zoom = config['crawler'].get('page_zoom', 1.0)

    if enable_llm:
        logger.info("\n🤖 初始化LLM视觉分析器...")
        # 兼容外网和内网配置结构
        llm_vision_config = config['llm_vision']
        provider = llm_vision_config.get('provider', 'qwen_vl')

        # 根据provider选择配置
        if provider == 'intranet_vision':
            vl_config = llm_vision_config['intranet_vision']
        elif 'qwen_vl' in llm_vision_config:
            vl_config = llm_vision_config['qwen_vl']
        else:
            # 默认使用第一个可用的配置
            for key in llm_vision_config:
                if isinstance(llm_vision_config[key], dict) and 'base_url' in llm_vision_config[key]:
                    vl_config = llm_vision_config[key]
                    break

        llm_vision = LLMVisionAnalyzer(
            api_url=vl_config['base_url'],
            api_key=vl_config['api_key'],
            model=vl_config['model_name'],
            page_zoom=page_zoom
        )
        logger.info(f"   模型: {vl_config['model_name']}")
        logger.info(f"   缩放: {int(page_zoom * 100)}%")

    # 3. 初始化登录管理器
    logger.info("\n🔐 初始化登录管理器...")
    login_config = project_root / "config" / "login_configs.json"
    login_manager = LoginManager(str(login_config))

    # 4. 初始化输入值匹配器
    logger.info("\n📝 初始化输入值匹配器...")
    input_config = project_root / "config" / "input_values.json"
    input_matcher = InputValueMatcher(str(input_config))

    # 5. 初始化V3探索引擎
    logger.info("\n🚀 初始化V3探索引擎...")
    explorer = InteractionExplorer(
        neo4j_client=neo4j,
        login_manager=login_manager,
        llm_vision_analyzer=llm_vision,
        input_value_matcher=input_matcher,
        max_links_per_page=config['crawler']['max_links_per_page'],
        platform=args.platform,
        page_zoom=page_zoom
    )

    # 6. 获取起始URL
    if args.url:
        start_url = args.url
        logger.info(f"📍 使用命令行指定URL: {start_url}")
    else:
        platform_config = login_manager.get_config(args.platform)
        if platform_config:
            start_url = platform_config['login_url']
            logger.info(f"📍 使用平台配置URL: {start_url}")
        else:
            logger.error(f"❌ 未找到平台配置: {args.platform}, 且未指定 --url 参数")
            logger.error(f"请使用: python run_v3.py --url https://example.com 或配置平台")
            return

    # 6. 启动浏览器并探索
    logger.info("\n🌐 启动浏览器...")
    async with async_playwright() as p:
        # 内网环境使用系统Chrome (无法下载playwright浏览器驱动)
        browser = await p.chromium.launch(
            headless=args.headless or config['crawler']['headless'],
            slow_mo=300 if not args.headless else 0,
            channel="chrome",  # 使用系统已安装的Chrome
            args=['--ignore-certificate-errors']  # 忽略SSL证书错误
        )
        context = await browser.new_context(
            viewport={
                'width': config['crawler']['viewport_width'],
                'height': config['crawler']['viewport_height']
            },
            ignore_https_errors=True  # 忽略HTTPS错误
        )
        page = await context.new_page()

        try:
            # 开始探索
            await explorer.explore(start_url, page, args.platform)

            # 显示统计
            stats = neo4j.get_statistics()
            logger.info("\n" + "=" * 70)
            logger.info("📊 图谱统计 (V3操作序列模型)")
            logger.info("=" * 70)
            logger.info(f"页面节点 (Page): {stats.get('pages', 0)}")
            logger.info(f"UI元素节点 (UIElement): {stats.get('ui_elements', 0)}")
            logger.info(f"文本内容: {stats.get('texts', 0)}")
            logger.info(f"图片内容: {stats.get('images', 0)}")
            logger.info(f"HAS_ACTION关系: {stats.get('has_action_rels', 0)}")
            logger.info(f"ENTER关系: {stats.get('enter_rels', 0)}")

            # 查看图谱提示
            logger.info("\n" + "=" * 70)
            logger.info("🔍 查看图谱 (V3操作序列模型)")
            logger.info("=" * 70)
            logger.info("打开Neo4j Browser: http://localhost:7474/")
            logger.info("用户名: neo4j | 密码: testneo4j")
            logger.info("\n📌 V3模型特点:")
            logger.info("   • 深度优先探索策略")
            logger.info("   • 记录完整操作序列链路")
            logger.info("   • 支持页面悬停和点击操作")
            logger.info("   • 智能页面变化检测")
            logger.info("\n🔍 推荐查询:")
            logger.info("\n1. 查看操作序列:")
            logger.info("   MATCH path = (p:Page)-[:HAS_ACTION]->(e:UIElement)-[:ENTER]->(target:Page)")
            logger.info("   RETURN path LIMIT 20")
            logger.info("\n2. 查看所有UI元素:")
            logger.info("   MATCH (e:UIElement)")
            logger.info("   RETURN e.text, e.element_type, e.selector")
            logger.info("   LIMIT 20")
            logger.info("\n3. 验证操作链路:")
            logger.info("   MATCH path = (start:Page)")
            logger.info("     -[:HAS_ACTION]-> (e1:UIElement {text: 'Sauce Labs Backpack'})")
            logger.info("     -[:ENTER]-> (target:Page)")
            logger.info("   RETURN count(path) > 0 as 链路存在")
            logger.info("\n4. 查找到达某元素的路径:")
            logger.info("   MATCH path = (p:Page)-[:HAS_ACTION*1..5]->(e:UIElement)")
            logger.info("   WHERE e.text CONTAINS 'Add to cart'")
            logger.info("   RETURN path")
            logger.info("   ORDER BY length(path)")
            logger.info("   LIMIT 5")

        except KeyboardInterrupt:
            logger.warning("\n⚠️  用户中断")
        except Exception as e:
            logger.error(f"\n❌ 错误: {e}")
            import traceback
            traceback.print_exc()
        finally:
            try:
                await browser.close()
            except Exception as e:
                logger.warning(f"关闭浏览器失败: {e}")

            try:
                neo4j.close()
            except Exception as e:
                logger.warning(f"关闭Neo4j连接失败: {e}")

            try:
                if llm_vision is not None:
                    llm_vision.close()
            except Exception as e:
                logger.warning(f"关闭LLM视觉分析器失败: {e}")

    logger.info("\n" + "=" * 70)
    logger.info("✅ 程序结束")
    logger.info("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
