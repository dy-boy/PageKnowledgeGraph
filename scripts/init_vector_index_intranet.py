"""
内网环境 - 向量索引初始化脚本
适用于使用BGE模型(1024维)的内网环境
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


# 加载模块
neo4j_module = load_module("neo4j_client_v3", project_root / "utils" / "neo4j_client_v3.py")
embedding_module = load_module("embedding_client", project_root / "utils" / "embedding_client.py")

Neo4jClient = neo4j_module.Neo4jClient
QwenEmbeddingClient = embedding_module.QwenEmbeddingClient


def init_vector_index_intranet(config_path: Path = None):
    """
    初始化内网环境的向量索引

    内网环境特点:
    1. 使用BGE模型(1024维,而非千问的2048维)
    2. Embedding服务通过Xinference部署
    3. 需要重新创建向量索引
    """

    # 加载配置
    if not config_path:
        config_path = project_root / "config" / "settings_intranet.yaml"

    print("=" * 70)
    print("🚀 内网环境 - 初始化向量索引")
    print("=" * 70)
    print(f"配置文件: {config_path}\n")

    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    # 1. 连接Neo4j
    print("📊 步骤1: 连接Neo4j...")
    neo4j = Neo4jClient(
        uri=config['neo4j']['uri'],
        user=config['neo4j']['user'],
        password=config['neo4j']['password']
    )

    if not neo4j.connect():
        print("❌ Neo4j连接失败")
        return False

    print("✅ Neo4j连接成功\n")

    # 2. 初始化Embedding客户端
    print("📊 步骤2: 初始化Embedding客户端...")

    embedding_config = config.get('embedding', {})
    provider = embedding_config.get('provider', 'bge')

    if provider == 'bge':
        bge_config = embedding_config['bge']
        embedding = QwenEmbeddingClient(
            api_key=bge_config['api_key'],
            model=bge_config['model_name'],
            base_url=bge_config['base_url'],
            dimensions=bge_config['dimensions']
        )
        dimension = bge_config['dimensions']
    else:
        print(f"⚠️  未识别的Embedding提供商: {provider}")
        print("   使用默认BGE配置")
        embedding = QwenEmbeddingClient(
            api_key="dummy",
            model="bge-large-zh-v1.5",
            base_url="http://localhost:9997/v1",
            dimensions=1024
        )
        dimension = 1024

    print(f"✅ Embedding客户端初始化成功 (维度: {dimension})\n")

    # 3. 检查并删除旧索引
    print("📊 步骤3: 检查现有向量索引...")

    try:
        # 查询现有索引
        query = "SHOW INDEXES YIELD name, type WHERE type = 'VECTOR'"
        result = neo4j.execute_read(query)

        if result:
            print(f"⚠️  发现 {len(result)} 个现有向量索引:")
            for idx in result:
                index_name = idx.get('name')
                print(f"   - {index_name}")

            # 删除旧索引
            for idx in result:
                index_name = idx.get('name')
                drop_query = f"DROP INDEX {index_name} IF EXISTS"
                neo4j.execute_write(drop_query)
                print(f"   ✓ 已删除索引: {index_name}")
            print()
        else:
            print("✓ 未发现现有向量索引\n")
    except Exception as e:
        print(f"⚠️  检查索引时出错: {e}\n")

    # 4. 创建新的向量索引
    print(f"📊 步骤4: 创建向量索引 ({dimension}维)...")

    try:
        neo4j.create_vector_index(
            index_name="element_embeddings",
            dimension=dimension
        )
        print(f"✅ 向量索引创建成功 ({dimension}维)\n")
    except Exception as e:
        print(f"❌ 创建索引失败: {e}")
        return False

    # 5. 获取所有UIElement节点
    print("📊 步骤5: 查询待向量化的元素...")

    elements = neo4j.get_elements_without_embeddings()
    total_elements = len(elements)

    print(f"✅ 找到 {total_elements} 个待向量化的元素\n")

    if total_elements == 0:
        print("✓ 所有元素已完成向量化")
        neo4j.close()
        return True

    # 6. 批量向量化
    print("📊 步骤6: 批量向量化元素...")
    print(f"   使用模型: {embedding.model}")
    print(f"   向量维度: {dimension}")
    print(f"   批次大小: 25\n")

    try:
        success_count = neo4j.add_embeddings_to_elements(
            embedding_client=embedding,
            batch_size=25
        )

        print(f"\n✅ 向量化完成: {success_count}/{total_elements} 个元素")

        # 7. 显示统计信息
        print("\n" + "=" * 70)
        print("📊 向量化统计")
        print("=" * 70)

        stats = neo4j.get_vector_statistics()

        print(f"总元素数: {stats['total_elements']}")
        print(f"已向量化: {stats['vectorized_elements']} ✅")
        print(f"未向量化: {stats['non_vectorized_elements']}")
        print(f"向量化率: {stats['vectorization_rate']:.1f}%")
        print(f"向量维度: {dimension}")
        print("=" * 70)

        return True

    except Exception as e:
        print(f"\n❌ 向量化过程出错: {e}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        neo4j.close()


def main():
    """命令行入口"""
    import argparse

    parser = argparse.ArgumentParser(
        description='内网环境 - 初始化向量索引',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 使用默认内网配置
  python scripts/init_vector_index_intranet.py

  # 指定配置文件
  python scripts/init_vector_index_intranet.py --config config/settings_intranet.yaml

注意:
  1. 内网环境使用BGE模型(1024维),需要先启动Xinference服务
  2. 如果之前使用过2048维的千问Embedding,旧索引会被自动删除
  3. 需要重新向量化所有元素
        """
    )

    parser.add_argument(
        '--config', '-c',
        type=Path,
        default=project_root / 'config' / 'settings_intranet.yaml',
        help='配置文件路径 (默认: config/settings_intranet.yaml)'
    )

    args = parser.parse_args()

    # 检查配置文件
    if not args.config.exists():
        print(f"❌ 配置文件不存在: {args.config}")
        print(f"\n提示: 请先创建内网配置文件")
        print(f"参考: config/settings_intranet.yaml")
        return 1

    # 执行初始化
    success = init_vector_index_intranet(args.config)

    if success:
        print("\n✅ 向量索引初始化完成!")
        print("\n📝 后续步骤:")
        print("   1. 运行页面录制: python run_v3.py --platform your_platform")
        print("   2. 构建测试用例图谱: python testcase_system/build_testcase_graph.py --file testcases.txt")
        return 0
    else:
        print("\n❌ 向量索引初始化失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
