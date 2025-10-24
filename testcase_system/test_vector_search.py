"""
测试向量检索功能 - Graph RAG完整流程验证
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


def test_vector_search():
    """测试向量检索功能"""

    # 加载配置
    config_file = project_root / "config" / "settings.yaml"
    with open(config_file, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    print("=" * 70)
    print("🧪 Graph RAG 向量检索功能测试")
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
        # 2. 检查向量化状态
        print("\n📊 步骤2: 检查向量化状态...")
        stats = neo4j.get_vector_statistics()

        print(f"总元素数: {stats.get('total_elements', 0)}")
        print(f"已向量化: {stats.get('vectorized_elements', 0)}")
        print(f"未向量化: {stats.get('unvectorized_elements', 0)}")
        print(f"向量化率: {stats.get('vectorization_rate', 0) * 100:.1f}%")

        if stats.get('vectorization_rate', 0) < 0.1:
            print("\n⚠ 警告: 向量化率过低，请先运行 scripts/init_vector_index.py 进行向量化")
            print("   或者使用以下命令:")
            print("   python scripts/init_vector_index.py")
            return

        # 3. 初始化Embedding客户端
        print("\n📊 步骤3: 初始化Embedding客户端...")
        embedding = QwenEmbeddingClient(
            api_key=config['llm']['api_key'],
            model="text-embedding-v3"
        )
        print("✅ Embedding客户端初始化成功")

        # 4. 测试向量检索
        print("\n" + "=" * 70)
        print("🔍 测试1: 纯向量检索 (vector_search_elements)")
        print("=" * 70)

        query_text = "点击登录按钮"
        print(f"\n查询: '{query_text}'")
        print("正在向量化查询文本...")

        query_embedding = embedding.embed_text(query_text)
        print(f"✓ 查询向量维度: {len(query_embedding)}")

        results = neo4j.vector_search_elements(
            query_embedding=query_embedding,
            top_k=5,
            min_score=0.0
        )

        if results:
            print(f"\n✅ 找到 {len(results)} 个相似元素:")
            for i, elem in enumerate(results, 1):
                print(f"\n{i}. {elem['text']}")
                print(f"   类型: {elem['element_type']}")
                print(f"   相似度: {elem['score']:.4f}")
                print(f"   所在页面: {', '.join(elem.get('pages', ['未知']))}")
        else:
            print("❌ 未找到相似元素")

        # 5. 测试混合检索
        print("\n" + "=" * 70)
        print("🔍 测试2: 混合检索 (hybrid_search_elements)")
        print("=" * 70)

        test_queries = [
            "点击背包商品",
            "购物车按钮",
            "提交订单"
        ]

        for query in test_queries:
            print(f"\n查询: '{query}'")
            query_embedding = embedding.embed_text(query)

            results = neo4j.hybrid_search_elements(
                query_text=query,
                query_embedding=query_embedding,
                top_k=3,
                vector_weight=0.7
            )

            if results:
                print(f"✅ 找到 {len(results)} 个结果:")
                for i, elem in enumerate(results, 1):
                    print(
                        f"  {i}. {elem['text']} "
                        f"[混合分数: {elem.get('hybrid_score', 0):.3f}, "
                        f"向量: {elem.get('vector_score', 0):.3f}, "
                        f"文本: {elem.get('text_score', 0):.3f}]"
                    )
            else:
                print("❌ 未找到结果")

        # 6. 测试不同元素类型的检索
        print("\n" + "=" * 70)
        print("🔍 测试3: 按元素类型过滤")
        print("=" * 70)

        query = "点击"
        query_embedding = embedding.embed_text(query)

        for elem_type in ["button", "link"]:
            print(f"\n查询: '{query}' (类型: {elem_type})")

            results = neo4j.vector_search_elements(
                query_embedding=query_embedding,
                top_k=3,
                element_type=elem_type,
                min_score=0.0
            )

            if results:
                print(f"✅ 找到 {len(results)} 个 {elem_type}:")
                for i, elem in enumerate(results, 1):
                    print(f"  {i}. {elem['text']} (分数: {elem['score']:.3f})")
            else:
                print(f"❌ 未找到 {elem_type}")

        # 7. 测试语义理解能力
        print("\n" + "=" * 70)
        print("🔍 测试4: 语义理解 (同义词/近义表达)")
        print("=" * 70)

        synonym_tests = [
            ("添加到购物车", "加入购物车"),
            ("登陆", "登录"),
            ("下单", "提交订单")
        ]

        for query1, query2 in synonym_tests:
            print(f"\n比较: '{query1}' vs '{query2}'")

            emb1 = embedding.embed_text(query1)
            emb2 = embedding.embed_text(query2)

            similarity = embedding.compute_similarity(emb1, emb2)
            print(f"语义相似度: {similarity:.4f}")

            results1 = neo4j.vector_search_elements(emb1, top_k=1)
            results2 = neo4j.vector_search_elements(emb2, top_k=1)

            if results1 and results2:
                if results1[0]['element_id'] == results2[0]['element_id']:
                    print(f"✅ 两个查询都匹配到同一元素: {results1[0]['text']}")
                else:
                    print(f"⚠ 匹配到不同元素:")
                    print(f"  '{query1}' → {results1[0]['text']}")
                    print(f"  '{query2}' → {results2[0]['text']}")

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
    test_vector_search()
