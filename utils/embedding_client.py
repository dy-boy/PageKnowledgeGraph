"""
千问Embedding客户端 - 用于文本向量化
支持阿里云DashScope API
"""
import requests
from typing import List, Union
from loguru import logger


class QwenEmbeddingClient:
    """
    通用Embedding客户端
    支持千问、BGE等多种Embedding模型
    """

    def __init__(
        self,
        api_key: str,
        model: str = "text-embedding-v3",
        base_url: str = None,
        dimensions: int = None
    ):
        """
        初始化Embedding客户端

        Args:
            api_key: API Key
            model: 模型名称，支持:
                   - text-embedding-v3 (阿里云, 2048维)
                   - text-embedding-v2 (阿里云, 1536维)
                   - bge-large-zh-v1.5 (BGE, 1024维)
                   - bge-m3 (BGE, 1024维)
            base_url: API基础URL (可选，默认使用阿里云)
            dimensions: 向量维度 (可选，自动推断)
        """
        self.api_key = api_key
        self.model = model

        # API URL配置
        if base_url:
            # 使用自定义base_url (内网环境或Xinference)
            self.api_url = f"{base_url.rstrip('/')}/embeddings"
            self.is_openai_compatible = True
        else:
            # 默认使用阿里云DashScope
            self.api_url = "https://dashscope.aliyuncs.com/api/v1/services/embeddings/text-embedding/text-embedding"
            self.is_openai_compatible = False

        # 模型维度配置
        self.dimension_map = {
            "text-embedding-v3": 2048,
            "text-embedding-v2": 1536,
            "bge-large-zh-v1.5": 1024,
            "bge-large-zh": 1024,
            "bge-m3": 1024,
            "bge-base-zh-v1.5": 768,
            "text2vec-large-chinese": 1024,
            "m3e-large": 1024
        }

        # 使用指定维度或自动推断
        if dimensions:
            self.dimensions = {model: dimensions}
        else:
            self.dimensions = self.dimension_map

        logger.info(f"✓ 初始化Embedding客户端: {model} ({self.get_dimension()}维)")
        if base_url:
            logger.info(f"  使用自定义API: {base_url}")

    def get_dimension(self) -> int:
        """获取当前模型的向量维度"""
        return self.dimensions.get(self.model, 1536)

    def embed_text(self, text: Union[str, List[str]]) -> Union[List[float], List[List[float]]]:
        """
        将文本转换为向量

        Args:
            text: 单个文本字符串或文本列表

        Returns:
            单个文本返回向量列表 [float]
            多个文本返回向量列表的列表 [[float], [float], ...]

        Raises:
            Exception: API调用失败时抛出异常
        """
        # 统一处理为列表
        is_single = isinstance(text, str)
        texts = [text] if is_single else text

        # 过滤空文本
        texts = [t.strip() for t in texts if t and t.strip()]
        if not texts:
            logger.warning("⚠ 输入文本为空，返回空向量")
            return [] if not is_single else [0.0] * self.get_dimension()

        # 构建请求
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        # 根据API类型构建不同的payload
        if self.is_openai_compatible:
            # OpenAI兼容格式 (Xinference, BGE等)
            payload = {
                "model": self.model,
                "input": texts
            }
        else:
            # 阿里云DashScope格式
            payload = {
                "model": self.model,
                "input": {
                    "texts": texts
                }
            }

        try:
            logger.debug(f"📤 发送Embedding请求: {len(texts)}个文本")
            response = requests.post(self.api_url, json=payload, headers=headers, timeout=30)
            response.raise_for_status()

            result = response.json()

            # 提取向量 (兼容两种格式)
            embeddings = []

            if self.is_openai_compatible:
                # OpenAI格式: {"data": [{"embedding": [...]}]}
                if "data" in result:
                    for item in result["data"]:
                        embeddings.append(item.get("embedding", []))
                else:
                    logger.error(f"❌ OpenAI格式响应解析失败: {result}")
                    raise Exception("OpenAI格式响应解析失败")
            else:
                # 阿里云格式: {"output": {"embeddings": [{"embedding": [...]}]}}
                if result.get("code"):
                    error_msg = result.get("message", "未知错误")
                    logger.error(f"❌ Embedding API错误: {error_msg}")
                    raise Exception(f"Embedding API错误: {error_msg}")

                output = result.get("output", {})
                if "embeddings" in output:
                    for emb_item in output["embeddings"]:
                        embeddings.append(emb_item.get("embedding", []))

            # 显示Token消耗
            usage = result.get("usage", {})
            total_tokens = usage.get("total_tokens", 0)
            if total_tokens > 0:
                logger.info(f"✓ Embedding完成: {len(embeddings)}个向量 | Token消耗: {total_tokens}")
            else:
                logger.info(f"✓ Embedding完成: {len(embeddings)}个向量")

            # 返回单个或多个向量
            if is_single:
                return embeddings[0] if embeddings else [0.0] * self.get_dimension()
            else:
                return embeddings

        except requests.RequestException as e:
            logger.error(f"❌ Embedding请求失败: {e}")
            raise Exception(f"Embedding请求失败: {e}")

    def embed_batch(self, texts: List[str], batch_size: int = 25) -> List[List[float]]:
        """
        批量处理文本向量化（自动分批）

        Args:
            texts: 文本列表
            batch_size: 每批处理的文本数量（千问API限制为25）

        Returns:
            向量列表 [[float], [float], ...]
        """
        if not texts:
            return []

        all_embeddings = []
        total_batches = (len(texts) + batch_size - 1) // batch_size

        logger.info(f"🔄 批量向量化: {len(texts)}个文本 → {total_batches}批")

        for i in range(0, len(texts), batch_size):
            batch_texts = texts[i:i + batch_size]
            batch_num = i // batch_size + 1

            logger.debug(f"  批次 {batch_num}/{total_batches}: 处理 {len(batch_texts)} 个文本")

            try:
                batch_embeddings = self.embed_text(batch_texts)
                all_embeddings.extend(batch_embeddings)
            except Exception as e:
                logger.error(f"❌ 批次 {batch_num} 处理失败: {e}")
                # 失败时填充零向量
                zero_vector = [0.0] * self.get_dimension()
                all_embeddings.extend([zero_vector] * len(batch_texts))

        logger.info(f"✓ 批量向量化完成: 共 {len(all_embeddings)} 个向量")
        return all_embeddings

    def compute_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """
        计算两个向量的余弦相似度

        Args:
            vec1: 向量1
            vec2: 向量2

        Returns:
            相似度分数 [-1, 1]，越接近1越相似
        """
        if not vec1 or not vec2 or len(vec1) != len(vec2):
            return 0.0

        # 计算余弦相似度
        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        magnitude1 = sum(a * a for a in vec1) ** 0.5
        magnitude2 = sum(b * b for b in vec2) ** 0.5

        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0

        return dot_product / (magnitude1 * magnitude2)


# 便捷函数
def create_embedding_client(api_key: str, model: str = "text-embedding-v3") -> QwenEmbeddingClient:
    """创建千问Embedding客户端的便捷函数"""
    return QwenEmbeddingClient(api_key=api_key, model=model)


if __name__ == "__main__":
    # 简单测试
    import yaml
    from pathlib import Path

    # 加载配置
    config_file = Path(__file__).parent.parent / "config" / "settings.yaml"
    with open(config_file, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    # 创建客户端
    client = create_embedding_client(
        api_key=config['llm']['api_key'],
        model="text-embedding-v3"
    )

    # 测试单个文本
    print("\n" + "=" * 70)
    print("测试1: 单个文本向量化")
    print("=" * 70)
    text = "点击登录按钮"
    embedding = client.embed_text(text)
    print(f"文本: {text}")
    print(f"向量维度: {len(embedding)}")
    print(f"向量前10维: {embedding[:10]}")

    # 测试多个文本
    print("\n" + "=" * 70)
    print("测试2: 批量文本向量化")
    print("=" * 70)
    texts = [
        "点击登录按钮",
        "输入用户名",
        "提交表单"
    ]
    embeddings = client.embed_text(texts)
    print(f"文本数量: {len(texts)}")
    print(f"向量数量: {len(embeddings)}")

    # 测试相似度计算
    print("\n" + "=" * 70)
    print("测试3: 相似度计算")
    print("=" * 70)
    text1 = "点击登录按钮"
    text2 = "点击登录"
    text3 = "输入密码"

    vec1 = client.embed_text(text1)
    vec2 = client.embed_text(text2)
    vec3 = client.embed_text(text3)

    sim_12 = client.compute_similarity(vec1, vec2)
    sim_13 = client.compute_similarity(vec1, vec3)

    print(f"'{text1}' vs '{text2}': {sim_12:.4f}")
    print(f"'{text1}' vs '{text3}': {sim_13:.4f}")
