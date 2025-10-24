"""
测试增强的图谱路径查询和链路验证功能
"""
import sys
import io
from pathlib import Path
import yaml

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

# 加载Neo4j客户端
neo4j_v3_module = load_module("neo4j_client_v3", project_root / "utils" / "neo4j_client_v3.py")
Neo4jClient = neo4j_v3_module.Neo4jClient


def test_enhanced_validation():
    """测试增强的验证方法"""

    # 加载配置
    config_file = project_root / "config" / "settings.yaml"
    with open(config_file, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    # 连接Neo4j
    print("=" * 70)
    print("📊 连接Neo4j...")
    neo4j = Neo4jClient(
        uri=config['neo4j']['uri'],
        user=config['neo4j']['user'],
        password=config['neo4j']['password']
    )

    if not neo4j.connect():
        print("❌ Neo4j连接失败")
        return

    print("✅ Neo4j连接成功\n")

    try:
        # 测试1: 验证完整路径
        print("=" * 70)
        print("🧪 测试1: 验证完整的用例路径 (verify_complete_path)")
        print("=" * 70)

        # 构造示例测试步骤
        test_steps = [
            {
                "step_num": 1,
                "action": "click",
                "target_element": "Sauce Labs Backpack",
                "element_type": "button"
            },
            {
                "step_num": 2,
                "action": "click",
                "target_element": "Add to cart",
                "element_type": "button"
            }
        ]

        result = neo4j.verify_complete_path(
            start_page="Swag Labs - Products",
            end_page="Swag Labs - Product Detail",
            steps=test_steps
        )

        print(f"\n✅ 路径验证结果:")
        print(f"   路径存在: {result.get('path_exists')}")
        print(f"   置信度: {result.get('confidence', 0):.2f}")
        print(f"   验证步骤数: {len(result.get('step_by_step_validation', []))}")

        if result.get('suggestions'):
            print(f"\n💡 改进建议:")
            for suggestion in result['suggestions']:
                print(f"   - {suggestion}")

        # 测试2: 查找最短路径
        print("\n" + "=" * 70)
        print("🧪 测试2: 查找两个元素间的最短路径 (get_shortest_path_between_elements)")
        print("=" * 70)

        result = neo4j.get_shortest_path_between_elements(
            start_element_text="Sauce Labs Backpack",
            end_element_text="Add to cart"
        )

        if result.get('path_found'):
            print(f"\n✅ 找到最短路径:")
            print(f"   路径长度: {result.get('path_length', 0)}")
            print(f"   操作序列: {' → '.join(result.get('operations', []))}")

            # 显示路径详情
            if result.get('path_details'):
                print(f"\n   路径详情:")
                for i, detail in enumerate(result['path_details'], 1):
                    print(f"   {i}. {detail}")
        else:
            print(f"❌ 未找到路径")
            if result.get('reason'):
                print(f"   原因: {result['reason']}")

        # 测试3: 分析路径覆盖率
        print("\n" + "=" * 70)
        print("🧪 测试3: 分析测试用例的路径覆盖情况 (analyze_path_coverage)")
        print("=" * 70)

        testcase_steps = [
            {
                "action": "click",
                "target_element": "Sauce Labs Backpack",
                "element_type": "button"
            },
            {
                "action": "click",
                "target_element": "Add to cart",
                "element_type": "button"
            },
            {
                "action": "click",
                "target_element": "不存在的元素",  # 故意添加一个不存在的
                "element_type": "button"
            }
        ]

        result = neo4j.analyze_path_coverage(testcase_steps)

        print(f"\n✅ 覆盖率分析:")
        print(f"   总步骤数: {result.get('total_steps', 0)}")
        print(f"   已覆盖步骤: {result.get('covered_steps', 0)}")
        print(f"   覆盖率: {result.get('coverage_rate', 0) * 100:.1f}%")
        print(f"   完全覆盖: {result.get('is_fully_covered', False)}")

        if result.get('uncovered_steps'):
            print(f"\n   未覆盖的步骤:")
            for step in result['uncovered_steps']:
                print(f"   - 步骤{step['step_num']}: {step['action']} {step['target_element']}")

        # 测试4: 分析元素可达性
        print("\n" + "=" * 70)
        print("🧪 测试4: 分析元素的可达性 (get_element_reachability)")
        print("=" * 70)

        # 测试从特定页面的可达性
        result = neo4j.get_element_reachability(
            element_text="Add to cart",
            from_page="Swag Labs - Products"
        )

        print(f"\n✅ 可达性分析:")
        print(f"   元素可达: {result.get('reachable', False)}")
        print(f"   最短路径长度: {result.get('shortest_path_length', 'N/A')}")

        if result.get('reachable_from'):
            print(f"\n   可从以下页面到达:")
            for page in result['reachable_from'][:5]:  # 只显示前5个
                print(f"   - {page}")
            if len(result.get('reachable_from', [])) > 5:
                print(f"   ... 还有 {len(result['reachable_from']) - 5} 个页面")

        # 最后显示整体统计
        print("\n" + "=" * 70)
        print("📊 图谱整体统计")
        print("=" * 70)
        stats = neo4j.get_statistics()
        print(f"页面节点: {stats.get('pages', 0)}")
        print(f"UI元素节点: {stats.get('ui_elements', 0)}")
        print(f"HAS_ACTION关系: {stats.get('has_action_rels', 0)}")
        print(f"ENTER关系: {stats.get('enter_rels', 0)}")

    except Exception as e:
        print(f"\n❌ 测试出错: {e}")
        import traceback
        traceback.print_exc()

    finally:
        neo4j.close()
        print("\n" + "=" * 70)
        print("✅ 测试完成")
        print("=" * 70)


if __name__ == "__main__":
    test_enhanced_validation()
