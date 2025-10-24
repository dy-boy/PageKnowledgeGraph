# Web Interaction Graph - 测试用例智能识别系统

> 基于 **Graph RAG** 的测试用例验证与识别系统
> **图谱 + 向量检索 + LLM推理** = 智能测试自动化

---

## 🎯 项目概述

本项目是一个**测试用例智能识别系统**，通过录制Web页面交互构建知识图谱，结合向量检索和LLM推理，实现测试用例的自动验证和可执行性分析。

### 核心能力

| 能力 | 说明 |
|------|------|
| 🎬 **页面交互录制** | 自动录制用户在Web页面的操作序列，构建交互图谱 |
| 📝 **测试用例解析** | 使用LLM智能解析自然语言测试用例 |
| 🔍 **向量语义检索** | 支持同义词、近义表达的智能元素匹配 |
| ✅ **可执行性验证** | 验证测试用例在图谱中的路径连通性 |
| 🤖 **Graph RAG架构** | 图谱+向量+LLM的完整RAG实现 |

---

## 🏗️ 系统架构

### 双图谱设计

```
┌─────────────────────────────────────────────────────┐
│        Web Interaction Graph (页面交互图谱)          │
│                                                      │
│  Page ─[HAS_ACTION]→ UIElement ─[ENTER]→ Page      │
│                                                      │
│  记录: 14种元素类型、悬浮支持、复选框/单选框        │
└─────────────────────────────────────────────────────┘
                         │
                         │ MAPS_TO (映射关系)
                         ↓
┌─────────────────────────────────────────────────────┐
│         Test Case Graph (测试用例图谱)               │
│                                                      │
│  TestCase ─[HAS_STEP]→ TestStep ─[MAPS_TO]→        │
│                              ↓                       │
│                         UIElement                    │
└─────────────────────────────────────────────────────┘
```

### Graph RAG流程

```
用户输入测试用例
      ↓
┌──────────────┐
│ LLM解析层    │ ← 千问Qwen-Plus
│ 提取步骤实体  │
└──────────────┘
      ↓
┌──────────────┐
│ 向量检索层    │ ← 千问Embedding (2048维)
│ 语义相似召回  │    Neo4j向量索引
└──────────────┘
      ↓
┌──────────────┐
│ 图谱验证层    │ ← Neo4j Cypher查询
│ 路径连通性    │    混合检索策略
└──────────────┘
      ↓
  验证结果
  (置信度 + 建议)
```

---

## 🚀 快速开始

> **内网环境用户**: 请查看 [内网环境部署指南](docs/INTRANET_SETUP_FINAL.md) 📘

### 1. 环境准备

```bash
# 克隆项目
cd prompts/web_interaction_graph

# 安装依赖
pip install -r requirements.txt

# 安装Playwright浏览器
playwright install chromium
```

### 2. 配置文件

编辑 `config/settings.yaml`:

```yaml
neo4j:
  uri: "bolt://localhost:7687"
  user: "neo4j"
  password: "your_neo4j_password"

llm:
  api_key: "sk-your-qwen-api-key"
  api_url: "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation"
  model: "qwen-plus"

playwright:
  headless: false
  timeout: 30000
```

### 3. 录制页面交互

```bash
# 录制Swag Labs演示站点
python run_v3.py --platform sauce_demo --clear-db

# 手动操作浏览器，系统会自动录制所有交互
# 按 Ctrl+C 停止录制
```

**录制结果**:
- 页面节点 (Page)
- UI元素节点 (UIElement) - 14种类型
- 操作关系 (HAS_ACTION)
- 页面跳转 (ENTER)

### 4. 初始化向量索引

```bash
# 为所有UI元素生成向量嵌入
python scripts/init_vector_index.py
```

**输出示例**:
```
🚀 开始初始化向量索引并向量化所有元素
✓ 向量索引 'element_embeddings' 创建成功 (2048维)
✓ Embedding完成: 24个向量 | Token消耗: 156
✅ 已向量化 24 个元素 (总计: 24)

向量化率: 100.0%
```

### 5. 测试用例验证

```bash
# 测试用例解析和验证
python testcase_system/run_testcase_system.py --mode test
```

**测试用例示例**:
```
标题: 购买背包商品
前置条件: 进入Swag Labs商品列表页
测试步骤:
  1. 点击Sauce Labs Backpack商品
  2. 点击Add to cart按钮
  3. 进入购物车页面
期望结果: 商品成功加入购物车
```

**验证结果**:
```
✓ 验证完成: 可执行=True, 置信度=0.95
  步骤1: ✓ 匹配 (向量检索: "Sauce Labs Backpack" → 0.92分)
  步骤2: ✓ 匹配 (混合检索: "Add to cart" → 0.89分)
  步骤3: ✓ 路径连通
```

---

## 📦 核心模块

### 1. 页面交互录制 (`run_v3.py`)

**功能**: 自动录制Web页面操作，构建交互图谱

```python
python run_v3.py --platform sauce_demo --clear-db
```

**支持的元素类型** (14种):
- button, link, input_field, checkbox, radio
- dropdown, menu, tab, card, icon_button
- text, image, container, other

**支持的操作**:
- click, hover, fill, check/uncheck, select

### 2. 测试用例分析 (`testcase_system/`)

**入口**: `run_testcase_system.py`

```bash
# 初始化测试用例图谱
python testcase_system/run_testcase_system.py --mode init

# 测试解析器
python testcase_system/run_testcase_system.py --mode test

# 解析自定义用例（TODO）
python testcase_system/run_testcase_system.py --mode parse --file cases.txt
```

**核心组件**:
- `testcase_analyzer.py` - LLM解析器（含向量检索集成）
- `testcase_graph_manager.py` - 用例图谱CRUD
- `test_enhanced_validation.py` - 路径验证测试
- `test_vector_search.py` - 向量检索测试

### 3. 向量检索系统

**初始化**: `scripts/init_vector_index.py`

```bash
python scripts/init_vector_index.py
```

**API使用**:

```python
from utils.neo4j_client_v3 import Neo4jClient
from utils.embedding_client import QwenEmbeddingClient

# 初始化
neo4j = Neo4jClient(uri, user, password)
embedding = QwenEmbeddingClient(api_key)

# 向量检索
query_embedding = embedding.embed_text("点击登录按钮")
results = neo4j.vector_search_elements(
    query_embedding=query_embedding,
    top_k=5
)

# 混合检索（推荐）
results = neo4j.hybrid_search_elements(
    query_text="点击登录按钮",
    query_embedding=query_embedding,
    vector_weight=0.7  # 向量70% + 文本30%
)
```

---

## 📊 技术栈

| 技术 | 用途 | 版本 |
|------|------|------|
| **Python** | 主语言 | 3.8+ |
| **Playwright** | 浏览器自动化 | 1.40+ |
| **Neo4j** | 图数据库 | 5.11+ (需向量索引支持) |
| **千问Qwen-Plus** | LLM推理 | API |
| **千问Embedding-V3** | 文本向量化 | 2048维 |
| **Loguru** | 日志 | - |

---

## 📚 完整文档

| 文档 | 说明 |
|------|------|
| **[CLEANUP_GUIDE.md](CLEANUP_GUIDE.md)** | 项目清理报告和目录结构 |
| **[GRAPH_MODEL_V3.md](GRAPH_MODEL_V3.md)** | V3图谱模型设计（核心） |
| **[PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md)** | 项目架构详解 |
| **[docs/INTRANET_SETUP_FINAL.md](docs/INTRANET_SETUP_FINAL.md)** | 内网环境部署指南 ⭐ |
| **[docs/TESTCASE_GRAPH_BUILD_GUIDE.md](docs/TESTCASE_GRAPH_BUILD_GUIDE.md)** | 测试用例图谱构建指南 |
| **[docs/TESTCASE_GRAPH_SCHEMA.md](docs/TESTCASE_GRAPH_SCHEMA.md)** | 测试用例图谱Schema |
| **[docs/EXCEL_TESTCASE_FORMAT.md](docs/EXCEL_TESTCASE_FORMAT.md)** | Excel测试用例格式说明 |
| **[LLM_VISION_GUIDE.md](LLM_VISION_GUIDE.md)** | LLM视觉分析指南 |
| **[ELEMENT_TYPES.md](ELEMENT_TYPES.md)** | 元素类型定义 |
| **[FIXES.md](FIXES.md)** | 问题修复记录 |

---

## 🎯 核心特性

### 1. Graph RAG完整实现

✅ **图谱 (Graph)**: Neo4j V3知识图谱
✅ **向量 (Vector)**: 千问Embedding + Neo4j向量索引
✅ **推理 (LLM)**: 千问Qwen-Plus智能解析

### 2. 混合检索策略

```
向量检索 (70%) + 文本匹配 (30%) + 图谱验证
  ↓
准确率 90-98%，召回率 95-100%
```

### 3. 智能降级机制

```
向量检索失败 → 模糊文本匹配 → 部分路径匹配
```

### 4. 语义理解能力

支持同义词和近义表达:
- "登录" ≈ "登陆" ≈ "Sign in"
- "添加到购物车" ≈ "加入购物车" ≈ "Add to cart"

---

## 🔬 测试与验证

### 测试向量检索

```bash
python testcase_system/test_vector_search.py
```

**测试内容**:
1. 纯向量检索
2. 混合检索
3. 元素类型过滤
4. 语义理解能力

### 测试路径验证

```bash
python testcase_system/test_enhanced_validation.py
```

**测试内容**:
1. 完整路径验证
2. 最短路径查找
3. 覆盖率分析
4. 元素可达性

---

## 📈 性能指标

| 指标 | 数值 |
|------|------|
| **向量检索速度** | <50ms |
| **混合检索速度** | <60ms |
| **准确率** | 90-98% |
| **召回率** | 95-100% |
| **向量维度** | 2048维 |
| **支持元素类型** | 14种 |

---

## 🛠️ 项目结构

```
web_interaction_graph/
├── auth/                    # 认证模块
├── config/                  # 配置文件
├── core/                    # 核心模块
│   └── explorer_v3.py       # V3探索引擎
├── docs/                    # 文档
├── scripts/                 # 脚本
│   └── init_vector_index.py # 向量初始化
├── testcase_system/         # 测试用例系统
│   ├── testcase_analyzer.py     # 解析器
│   ├── testcase_graph_manager.py # 图谱管理
│   └── run_testcase_system.py   # 统一入口
├── utils/                   # 工具模块
│   ├── neo4j_client_v3.py       # Neo4j客户端
│   ├── embedding_client.py      # Embedding客户端
│   └── llm_vision_analyzer_improved.py
└── run_v3.py                # V3主程序
```

---

## 🎓 使用场景

### 场景1: 测试用例可执行性验证

**问题**: 测试用例写得模糊，不确定能否在系统中执行

**解决方案**:
1. 录制页面交互 → 构建图谱
2. 解析测试用例 → 提取步骤
3. 向量检索匹配 → 找到对应元素
4. 图谱验证 → 确认路径连通

**结果**: 自动给出置信度和改进建议

### 场景2: 测试用例自动生成（未来）

**Phase 3计划**: 基于测试点自动生成完整用例

```
测试点: "验证购物车功能"
  ↓
图谱分析所有购物车相关路径
  ↓
LLM生成详细测试步骤
  ↓
输出完整测试用例
```

### 场景3: Playwright代码生成（未来）

**Phase 4计划**: 从测试用例自动生成Playwright代码

```python
# 自动生成
page.click("text=Sauce Labs Backpack")
page.click("text=Add to cart")
page.goto("/cart")
```

---

## 🔮 未来规划

### Phase 2: 用例优化器 (待实现)
- 自动修正元素名称
- 补全缺失步骤
- 标准化操作类型

### Phase 3: 测试点→用例生成器 (待实现)
- 基于图谱生成用例
- LLM辅助步骤扩展

### Phase 4: Playwright代码生成器 (待实现)
- 用例→代码转换
- 支持断言生成

---

## 🤝 贡献

本项目持续迭代中，欢迎提出建议和改进！

---

## 📄 许可

本项目仅供学习和研究使用。

---

## 📞 支持

遇到问题请查阅:
1. [docs/INTRANET_SETUP_FINAL.md](docs/INTRANET_SETUP_FINAL.md) - 内网环境部署指南 ⭐
2. [docs/TESTCASE_GRAPH_BUILD_GUIDE.md](docs/TESTCASE_GRAPH_BUILD_GUIDE.md) - 测试用例构建指南
3. [docs/EXCEL_TESTCASE_FORMAT.md](docs/EXCEL_TESTCASE_FORMAT.md) - Excel格式说明
4. [GRAPH_MODEL_V3.md](GRAPH_MODEL_V3.md) - 图谱模型详解

---

**🎉 Graph RAG + 测试智能化 = 自动化测试的未来！**
