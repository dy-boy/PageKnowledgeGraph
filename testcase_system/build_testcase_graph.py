"""
测试用例图谱自动构建脚本
从文本文件中读取测试用例,自动解析并构建到Neo4j图谱中
"""
import sys
import io
from pathlib import Path
import yaml
import argparse
from typing import List, Dict

# 修复Windows控制台编码问题
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 添加项目根目录
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import importlib.util


def load_module(name, path):
    """动态加载模块"""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# 加载必要的模块
neo4j_v3_module = load_module("neo4j_client_v3", project_root / "utils" / "neo4j_client_v3.py")
Neo4jClient = neo4j_v3_module.Neo4jClient

testcase_analyzer_module = load_module("testcase_analyzer", project_root / "testcase_system" / "testcase_analyzer.py")
TestCaseParser = testcase_analyzer_module.TestCaseParser

testcase_graph_manager_module = load_module("testcase_graph_manager", project_root / "testcase_system" / "testcase_graph_manager.py")
TestCaseGraphManager = testcase_graph_manager_module.TestCaseGraphManager

embedding_client_module = load_module("embedding_client", project_root / "utils" / "embedding_client.py")
QwenEmbeddingClient = embedding_client_module.QwenEmbeddingClient


def parse_testcase_file(file_path: Path) -> List[Dict]:
    """
    解析测试用例文本文件 (支持步骤期望一一对应)

    格式示例:
    【用例1】
    标题: 购买背包商品
    前置条件: 进入Swag Labs商品列表页
    测试步骤:
      1. 点击Sauce Labs Backpack商品
      2. 点击Add to cart按钮
      3. 点击购物车图标
    期望结果:
      1. 进入商品详情页
      2. 商品加入购物车
      3. 购物车显示1件商品
    """
    # 检查是否为Excel文件
    if file_path.suffix.lower() in ['.xlsx', '.xls', '.csv']:
        # 使用Excel解析器
        excel_parser_module = load_module("excel_testcase_parser",
                                         project_root / "testcase_system" / "excel_testcase_parser.py")
        excel_parser = excel_parser_module.ExcelTestCaseParser()
        return excel_parser.parse_excel_file(file_path)

    # 解析文本文件
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    testcases = []
    current_case = None
    current_section = None
    step_expectations = []  # 临时存储期望结果

    for line in content.split('\n'):
        line = line.strip()

        # 跳过空行
        if not line:
            continue

        # 新用例开始
        if line.startswith('【用例'):
            if current_case:
                # 合并步骤和期望
                _merge_steps_and_expectations(current_case, step_expectations)
                testcases.append(current_case)
                step_expectations = []

            current_case = {
                'id': line.strip('【】'),
                'title': '',
                'preconditions': '',
                'steps': []
            }
            current_section = None

        # 标题
        elif line.startswith('标题:'):
            current_case['title'] = line.replace('标题:', '').strip()
            current_section = 'title'

        # 前置条件
        elif line.startswith('前置条件:'):
            current_case['preconditions'] = line.replace('前置条件:', '').strip()
            current_section = 'preconditions'

        # 测试步骤
        elif line.startswith('测试步骤:'):
            current_section = 'steps'

        # 期望结果
        elif line.startswith('期望结果:'):
            current_section = 'expected'

        # 步骤内容
        elif current_section == 'steps':
            # 去除步骤编号,获取步骤文本
            import re
            step_match = re.match(r'^\s*(\d+)[.、)]\s*(.+)$', line)
            if step_match:
                step_num = int(step_match.group(1))
                step_text = step_match.group(2).strip()
                current_case['steps'].append({
                    'num': step_num,
                    'action': step_text,
                    'expected': ''  # 稍后填充
                })

        # 期望结果内容
        elif current_section == 'expected':
            import re
            exp_match = re.match(r'^\s*(\d+)[.、)]\s*(.+)$', line)
            if exp_match:
                exp_num = int(exp_match.group(1))
                exp_text = exp_match.group(2).strip()
                step_expectations.append({
                    'num': exp_num,
                    'text': exp_text
                })

    # 添加最后一个用例
    if current_case:
        _merge_steps_and_expectations(current_case, step_expectations)
        testcases.append(current_case)

    return testcases


def _merge_steps_and_expectations(testcase: Dict, expectations: List[Dict]):
    """合并步骤和对应的期望结果"""
    # 构建期望字典 (编号 -> 期望文本)
    exp_dict = {exp['num']: exp['text'] for exp in expectations}

    # 填充每个步骤的期望
    for step in testcase['steps']:
        step_num = step['num']
        step['expected'] = exp_dict.get(step_num, '')


def build_testcase_graph(config_path: Path, testcase_file: Path, verbose: bool = True):
    """
    自动构建测试用例图谱

    Args:
        config_path: 配置文件路径
        testcase_file: 测试用例文件路径
        verbose: 是否显示详细信息
    """

    # 加载配置
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    # 初始化客户端
    if verbose:
        print("=" * 70)
        print("🚀 初始化系统组件...")
        print("=" * 70)

    # Neo4j客户端
    neo4j = Neo4jClient(
        uri=config['neo4j']['uri'],
        user=config['neo4j']['user'],
        password=config['neo4j']['password']
    )

    if not neo4j.connect():
        print("❌ Neo4j连接失败")
        return False

    if verbose:
        print("✅ Neo4j连接成功")

    # Embedding客户端
    embedding = None
    if 'llm' in config and 'api_key' in config['llm']:
        embedding = QwenEmbeddingClient(
            api_key=config['llm']['api_key'],
            model="text-embedding-v3"
        )
        if verbose:
            print("✅ Embedding客户端初始化成功")

    # 测试用例解析器
    parser = TestCaseParser(
        neo4j_client=neo4j,
        llm_client=None,  # 使用内置LLM客户端
        embedding_client=embedding,
        enable_llm=True,
        enable_vector_search=(embedding is not None)
    )

    if verbose:
        print("✅ 测试用例解析器初始化成功")

    # 图谱管理器
    graph_manager = TestCaseGraphManager(neo4j)

    if verbose:
        print("✅ 图谱管理器初始化成功\n")

    try:
        # 解析测试用例文件
        if verbose:
            print("=" * 70)
            print(f"📖 解析测试用例文件: {testcase_file.name}")
            print("=" * 70)

        testcases = parse_testcase_file(testcase_file)

        if verbose:
            print(f"✅ 成功解析 {len(testcases)} 个测试用例\n")

        # 统计信息
        stats = {
            'total_cases': len(testcases),
            'successful_cases': 0,
            'failed_cases': 0,
            'total_steps': 0,
            'verified_steps': 0
        }

        # 处理每个测试用例
        for i, testcase in enumerate(testcases, 1):
            if verbose:
                print("=" * 70)
                print(f"🔄 处理用例 {i}/{len(testcases)}: {testcase['title']}")
                print("=" * 70)

            try:
                # 构造用例文本 (支持步骤期望一一对应)
                case_text = f"""
标题: {testcase['title']}
前置条件: {testcase['preconditions']}
测试步骤:
"""
                for j, step in enumerate(testcase['steps'], 1):
                    if isinstance(step, dict):
                        # 新格式: {'action': '...', 'expected': '...'}
                        case_text += f"  {j}. {step['action']}\n"
                    else:
                        # 旧格式兼容
                        case_text += f"  {j}. {step}\n"

                case_text += "期望结果:\n"
                for j, step in enumerate(testcase['steps'], 1):
                    if isinstance(step, dict) and step.get('expected'):
                        case_text += f"  {j}. {step['expected']}\n"

                # LLM解析用例
                if verbose:
                    print("🤖 LLM解析用例结构...")

                parsed_result = parser.parse_testcase(case_text)

                if not parsed_result.get('success'):
                    print(f"❌ 解析失败: {parsed_result.get('error', '未知错误')}")
                    stats['failed_cases'] += 1
                    continue

                if verbose:
                    print(f"✅ 解析成功: {len(parsed_result['parsed']['actions'])} 个步骤")

                # 验证用例可执行性
                if verbose:
                    print("🔍 验证用例可执行性...")

                verification = parser.verify_testcase(parsed_result['parsed'])

                stats['total_steps'] += verification.get('total_steps', 0)
                stats['verified_steps'] += verification.get('verified_steps', 0)

                if verbose:
                    print(f"✅ 验证完成: {verification.get('verified_steps', 0)}/{verification.get('total_steps', 0)} 步骤可执行")
                    if verification.get('confidence', 0) < 0.8:
                        print(f"⚠️  置信度较低: {verification.get('confidence', 0):.2%}")

                # 创建测试用例节点
                if verbose:
                    print("📝 创建测试用例节点...")

                testcase_id = graph_manager.create_testcase(
                    testcase_id=testcase.get('id', f"TC_{i:03d}"),
                    title=testcase['title'],
                    description=case_text,
                    priority=verification.get('priority', 'medium'),
                    status='pending',
                    tags=['auto_generated']
                )

                # 创建测试步骤并映射到元素
                if verbose:
                    print("📌 创建测试步骤并映射到图谱元素...")

                for step_num, action in enumerate(parsed_result['parsed']['actions'], 1):
                    # 获取该步骤的期望结果
                    step_expected = ''
                    if isinstance(testcase['steps'][step_num - 1], dict):
                        step_expected = testcase['steps'][step_num - 1].get('expected', '')

                    # 创建步骤节点
                    step_id = graph_manager.create_teststep(
                        testcase_id=testcase_id,
                        step_num=step_num,
                        action=action['action'],
                        target_element=action['target_element'],
                        input_value=action.get('input_value'),
                        expected_result=step_expected or action.get('expected_result'),
                        element_type=action.get('element_type')
                    )

                    # 映射到UI元素
                    if action.get('matched_element_id'):
                        graph_manager.map_step_to_element(
                            step_id=step_id,
                            element_id=action['matched_element_id'],
                            confidence=action.get('match_confidence', 0.9)
                        )

                stats['successful_cases'] += 1

                if verbose:
                    print(f"✅ 用例 '{testcase['title']}' 构建完成\n")

            except Exception as e:
                print(f"❌ 用例 '{testcase['title']}' 处理失败: {e}")
                stats['failed_cases'] += 1
                if verbose:
                    import traceback
                    traceback.print_exc()

        # 显示最终统计
        print("\n" + "=" * 70)
        print("📊 构建统计")
        print("=" * 70)
        print(f"总用例数: {stats['total_cases']}")
        print(f"成功构建: {stats['successful_cases']} ✅")
        print(f"构建失败: {stats['failed_cases']} ❌")
        print(f"总步骤数: {stats['total_steps']}")
        print(f"已验证步骤: {stats['verified_steps']}")
        if stats['total_steps'] > 0:
            coverage = stats['verified_steps'] / stats['total_steps'] * 100
            print(f"验证覆盖率: {coverage:.1f}%")
        print("=" * 70)

        return True

    except Exception as e:
        print(f"\n❌ 构建过程出错: {e}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        neo4j.close()
        if verbose:
            print("\n✅ 图谱构建完成")


def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(
        description='自动构建测试用例图谱',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 从文件构建测试用例图谱
  python build_testcase_graph.py --file testcases.txt

  # 指定配置文件
  python build_testcase_graph.py --file testcases.txt --config ../config/settings.yaml

  # 静默模式
  python build_testcase_graph.py --file testcases.txt --quiet
        """
    )

    parser.add_argument(
        '--file', '-f',
        required=True,
        type=Path,
        help='测试用例文本文件路径'
    )

    parser.add_argument(
        '--config', '-c',
        type=Path,
        default=project_root / 'config' / 'settings.yaml',
        help='配置文件路径 (默认: config/settings.yaml)'
    )

    parser.add_argument(
        '--quiet', '-q',
        action='store_true',
        help='静默模式,只显示关键信息'
    )

    args = parser.parse_args()

    # 检查文件是否存在
    if not args.file.exists():
        print(f"❌ 测试用例文件不存在: {args.file}")
        return 1

    if not args.config.exists():
        print(f"❌ 配置文件不存在: {args.config}")
        return 1

    # 执行构建
    success = build_testcase_graph(
        config_path=args.config,
        testcase_file=args.file,
        verbose=not args.quiet
    )

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
