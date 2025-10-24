"""
测试用例分析系统 - 主程序
整合了用例解析、验证、图谱管理等所有功能

运行方式:
    python testcase_system/run_testcase_system.py --mode init        # 初始化用例图谱
    python testcase_system/run_testcase_system.py --mode test        # 测试用例解析
    python testcase_system/run_testcase_system.py --mode parse       # 解析指定用例文件

作者: Claude + 用户
版本: V1.0
日期: 2025-01-21
"""

import sys
import argparse
from pathlib import Path
import yaml
from loguru import logger

# 添加项目根目录
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 动态加载模块
import importlib.util

def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

# 加载核心模块
neo4j_module = load_module("neo4j_client_v3", project_root / "utils" / "neo4j_client_v3.py")
analyzer_module = load_module("testcase_analyzer", project_root / "testcase_system" / "testcase_analyzer.py")
graph_manager_module = load_module("testcase_graph_manager", project_root / "testcase_system" / "testcase_graph_manager.py")

Neo4jClient = neo4j_module.Neo4jClient
LLMClient = analyzer_module.LLMClient
TestCaseParser = analyzer_module.TestCaseParser
TestCaseGraphManager = graph_manager_module.TestCaseGraphManager


def init_testcase_graph(config: dict):
    """初始化用例图谱"""
    logger.info("=" * 70)
    logger.info("🔧 初始化用例图谱")
    logger.info("=" * 70)

    # 连接Neo4j
    neo4j = Neo4jClient(
        uri=config['neo4j']['uri'],
        user=config['neo4j']['user'],
        password=config['neo4j']['password']
    )

    if not neo4j.connect():
        logger.error("❌ Neo4j连接失败")
        return

    try:
        # 初始化Schema
        manager = TestCaseGraphManager(neo4j)
        manager.init_schema()

        # 创建示例用例
        logger.info("\n📝 创建示例测试用例...")

        # 创建用例节点
        manager.create_testcase(
            case_id="TC_SAMPLE_001",
            title="新增审核策略name为x",
            description="测试MSSP平台新增审核策略功能",
            category="功能测试",
            priority="高",
            platform="mssp_platform",
            tags=["审核策略", "新增"]
        )

        # 创建步骤节点
        steps = [
            {
                "step_id": "TS_SAMPLE_001_01",
                "sequence": 1,
                "description": "进入客户管理页面，点击客户A",
                "action": "click",
                "target_element": "客户A",
                "element_type": "link",
                "target_page": "客户管理页面",
                "expected_result": "成功进入客户A的客户管理页面"
            },
            {
                "step_id": "TS_SAMPLE_001_02",
                "sequence": 2,
                "description": "鼠标悬浮客户服务，点击审核策略",
                "action": "hover",
                "target_element": "客户服务",
                "element_type": "menu",
                "target_page": "审核策略页面",
                "expected_result": "成功进入审核策略页面"
            },
            {
                "step_id": "TS_SAMPLE_001_03",
                "sequence": 3,
                "description": "新增审核策略：名称为t1，策略为name=x",
                "action": "fill",
                "target_element": "名称",
                "element_type": "input_field",
                "input_value": "t1",
                "target_page": None,
                "expected_result": "成功新增策略t1"
            }
        ]

        for step in steps:
            manager.create_teststep(
                step_id=step['step_id'],
                case_id="TC_SAMPLE_001",
                sequence=step['sequence'],
                description=step['description'],
                action=step['action'],
                target_element=step['target_element'],
                element_type=step['element_type'],
                target_page=step.get('target_page'),
                input_value=step.get('input_value'),
                expected_result=step['expected_result']
            )

        # 建立步骤顺序关系
        for i in range(len(steps) - 1):
            manager.link_step_to_next(
                steps[i]['step_id'],
                steps[i + 1]['step_id'],
                steps[i + 1]['sequence']
            )

        # 记录示例执行结果
        manager.record_execution(
            execution_id="EXEC_SAMPLE_001",
            case_id="TC_SAMPLE_001",
            result="passed",
            duration=15.3,
            executor="系统",
            environment="测试环境"
        )

        # 显示统计
        stats = manager.get_statistics()
        logger.info("\n" + "=" * 70)
        logger.info("📊 用例图谱统计")
        logger.info("=" * 70)
        logger.info(f"测试用例数: {stats['total_testcases']}")
        logger.info(f"测试步骤数: {stats['total_steps']}")
        logger.info(f"执行记录数: {stats['total_executions']}")
        logger.info(f"活跃用例数: {stats['active_testcases']}")

        logger.info("\n✅ 初始化完成")
        logger.info("\n💡 提示: 使用 --mode test 运行测试示例")

    finally:
        neo4j.close()


def test_testcase_parser(config: dict):
    """测试用例解析器"""
    logger.info("=" * 70)
    logger.info("🧪 测试用例解析器")
    logger.info("=" * 70)

    # 连接Neo4j
    neo4j = Neo4jClient(
        uri=config['neo4j']['uri'],
        user=config['neo4j']['user'],
        password=config['neo4j']['password']
    )

    if not neo4j.connect():
        logger.error("❌ Neo4j连接失败")
        return

    # 初始化LLM客户端
    llm_client = None
    enable_llm = config['llm']['enabled']

    if enable_llm:
        logger.info("\n🤖 初始化LLM客户端...")
        llm_config = config['llm']['qwen']
        llm_client = LLMClient(
            api_url=llm_config['base_url'],
            api_key=llm_config['api_key'],
            model=llm_config['model_name'],
            temperature=llm_config['temperature'],
            max_tokens=llm_config['max_tokens']
        )

    # 初始化解析器
    parser = TestCaseParser(
        neo4j_client=neo4j,
        llm_client=llm_client,
        enable_llm=enable_llm
    )

    # 测试用例
    testcase_text = """
用例标题：新增审核策略name为x

前置
1. 成功进入安全托管平台

步骤
1. 进入客户管理页面，点击客户A的名称进入客户A的客户管理页面
2. 鼠标悬浮客户服务，进入审核策略页面
3. 新增审核策略：名称为t1，策略为name=x，保存策略

期望结果
1. 成功进入客户A的客户管理页面
2. 成功进入审核策略页面
3. 成功新增策略t1
"""

    logger.info("\n" + "=" * 70)
    logger.info("📋 测试用例:")
    logger.info("=" * 70)
    print(testcase_text)

    try:
        # 解析用例
        logger.info("\n" + "=" * 70)
        logger.info("🔍 解析用例...")
        logger.info("=" * 70)

        parsed = parser.parse_testcase(testcase_text)

        logger.info(f"\n✅ 解析结果:")
        logger.info(f"标题: {parsed.get('title')}")
        logger.info(f"前置条件: {len(parsed.get('preconditions', []))} 条")
        logger.info(f"测试步骤: {len(parsed.get('steps', []))} 步")
        logger.info(f"期望结果: {len(parsed.get('expected_results', []))} 条")

        logger.info("\n📝 详细步骤:")
        for step in parsed.get('steps', []):
            logger.info(f"\n步骤 {step['sequence']}: {step['description']}")
            for action in step.get('actions', []):
                logger.info(f"  - 操作: {action['action']}")
                if action.get('target_element'):
                    logger.info(f"    目标元素: {action['target_element']}")
                if action.get('element_type'):
                    logger.info(f"    元素类型: {action['element_type']}")
                if action.get('input_value'):
                    logger.info(f"    输入值: {action['input_value']}")

        # 验证用例
        logger.info("\n" + "=" * 70)
        logger.info("🔍 验证用例可执行性...")
        logger.info("=" * 70)

        verification = parser.verify_testcase(parsed)

        logger.info(f"\n✅ 验证结果:")
        logger.info(f"可执行: {verification['executable']}")
        logger.info(f"置信度: {verification['confidence']:.2%}")

        if verification['verification_details']:
            logger.info("\n📊 详细验证:")
            for detail in verification['verification_details']:
                status = "✓" if detail['matched'] else "✗"
                logger.info(
                    f"{status} 步骤{detail['step_sequence']}: "
                    f"置信度={detail['confidence']:.2%}"
                )

        if verification.get('suggestions'):
            logger.info("\n💡 改进建议:")
            for suggestion in verification['suggestions']:
                logger.info(f"  • {suggestion}")

        logger.info("\n✅ 测试完成")

    finally:
        neo4j.close()
        if llm_client:
            llm_client.close()


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="测试用例分析系统"
    )
    parser.add_argument(
        "--mode",
        type=str,
        required=True,
        choices=["init", "test", "parse"],
        help="运行模式: init(初始化) | test(测试) | parse(解析)"
    )
    parser.add_argument(
        "--file",
        type=str,
        help="用例文件路径(仅parse模式)"
    )

    args = parser.parse_args()

    # 配置日志
    logger.remove()
    logger.add(
        sys.stdout,
        format="{time:HH:mm:ss} | {level} | {message}",
        level="INFO"
    )

    # 加载配置
    config_file = project_root / "config" / "settings.yaml"
    with open(config_file, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    # 根据模式执行
    if args.mode == "init":
        init_testcase_graph(config)
    elif args.mode == "test":
        test_testcase_parser(config)
    elif args.mode == "parse":
        if not args.file:
            logger.error("❌ parse模式需要指定 --file 参数")
            return
        # TODO: 实现文件解析
        logger.warning("⚠️  parse模式暂未实现")


if __name__ == "__main__":
    main()
