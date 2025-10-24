"""
初始化向量索引并向量化所有UIElement
"""
import sys
from pathlib import Path
import yaml
from tqdm import tqdm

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


def init_vector_index_and_embed_all(config):
    """初始化向量索引并向量化所有元素"""

    print("=" * 70)
    print("🚀 开始初始化向量索引并向量化所有元素")
    print("=" * 70)

    # 1. 连接Neo4j
    print("\n📊 步骤1: 连接Neo4j...")
    neo4j = Neo4jClient(
        uri=config['neo4j']['uri'],
        user=config['neo4j']['user'],
        password=config['neo4j']['password']
    )

    if not neo4j.connect():
        print("❌ Neo4j连接失败")
        return

    print("✅ Neo4j连接成功")

    try:
        # 2. 创建向量索引
        print("\n📊 步骤2: 创建向量索引...")
        neo4j.create_vector_index(
            index_name="element_embeddings",
            dimension=2048  # 千问text-embedding-v3为2048维
        )
        print("✅ 向量索引创建成功")

        # 3. 初始化Embedding客户端
        print("\n📊 步骤3: 初始化Embedding客户端...")
        embedding_client = QwenEmbeddingClient(
            api_key=config['llm']['api_key'],
            model="text-embedding-v3"
        )
        print("✅ Embedding客户端初始化成功")

        # 4. 获取所有未向量化的元素
        print("\n📊 步骤4: 获取未向量化的元素...")
        batch_size = 25  # 千问API限制
        all_vectorized = 0

        while True:
            # 获取一批未向量化的元素
            elements = neo4j.get_elements_without_embeddings(limit=batch_size)

            if not elements:
                print(f"✅ 所有元素已向量化 (共 {all_vectorized} 个)")
                break

            print(f"\n🔄 处理批次: {len(elements)} 个元素")

            # 5. 为元素生成向量
            # 构建文本描述 (综合多个字段)
            texts = []
            for elem in elements:
                # 优先使用text，其次aria_label，最后placeholder
                text_parts = []

                if elem.get('text'):
                    text_parts.append(elem['text'])

                # 可以添加元素类型作为上下文
                if elem.get('element_type'):
                    text_parts.append(f"[{elem['element_type']}]")

                full_text = " ".join(text_parts) if text_parts else "未知元素"
                texts.append(full_text)

            # 批量生成向量
            try:
                embeddings = embedding_client.embed_batch(texts, batch_size=batch_size)

                # 6. 将向量写入Neo4j
                element_embeddings = [
                    {
                        "element_id": elem["element_id"],
                        "embedding": emb
                    }
                    for elem, emb in zip(elements, embeddings)
                ]

                count = neo4j.add_embeddings_to_elements(element_embeddings)
                all_vectorized += count
                print(f"✅ 已向量化 {count} 个元素 (总计: {all_vectorized})")

            except Exception as e:
                print(f"❌ 向量化失败: {e}")
                # 继续处理下一批
                continue

        # 7. 显示统计信息
        print("\n" + "=" * 70)
        print("📊 向量化统计")
        print("=" * 70)
        stats = neo4j.get_vector_statistics()
        print(f"总元素数: {stats.get('total_elements', 0)}")
        print(f"已向量化: {stats.get('vectorized_elements', 0)}")
        print(f"未向量化: {stats.get('unvectorized_elements', 0)}")
        print(f"向量化率: {stats.get('vectorization_rate', 0) * 100:.1f}%")

    except Exception as e:
        print(f"\n❌ 发生错误: {e}")
        import traceback
        traceback.print_exc()

    finally:
        neo4j.close()
        print("\n" + "=" * 70)
        print("✅ 向量索引初始化完成")
        print("=" * 70)


if __name__ == "__main__":
    # 加载配置
    config_file = project_root / "config" / "settings.yaml"
    with open(config_file, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    init_vector_index_and_embed_all(config)
