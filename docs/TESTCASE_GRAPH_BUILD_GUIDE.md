# 测试用例图谱构建完整指南

> **核心问题**: 我的输入是什么？怎么构建测试用例图谱？

---

## 🎯 快速回答

### 你的输入是什么？

**自然语言的测试用例文本** - 就是你平时写的测试用例！

```
标题: 购买背包商品
前置条件:
  1. 进入Swag Labs商品列表页
测试步骤:
  1. 点击Sauce Labs Backpack商品
  2. 点击Add to cart按钮
  3. 进入购物车页面
期望结果:
  商品成功加入购物车
```

### 怎么构建？

**两种方式**:

1. **自动构建** - 系统自动解析你的测试用例并构建图谱（推荐）
2. **手动构建** - 通过API手动创建节点和关系（高级用法）

---

## 📋 方式1: 自动构建（推荐）

### Step 1: 准备测试用例

支持**文本格式**和**Excel格式**两种输入方式。

#### 选项A: 文本格式 (简单快捷)

创建一个测试用例文件 `testcases.txt`:

```
【用例1】
标题: 用户登录功能
前置条件: 打开登录页面
测试步骤:
  1. 在用户名输入框输入"standard_user"
  2. 在密码输入框输入"secret_sauce"
  3. 点击登录按钮
期望结果: 成功进入商品列表页

【用例2】
标题: 添加商品到购物车
前置条件: 用户已登录，在商品列表页
测试步骤:
  1. 点击"Sauce Labs Backpack"商品
  2. 点击"Add to cart"按钮
  3. 点击购物车图标
期望结果:
  1. 进入商品详情页
  2. 商品加入购物车
  3. 购物车显示1件商品，商品名称为"Sauce Labs Backpack"
```

**格式说明**:
- ✅ **步骤期望一一对应** - 每个步骤编号对应一个期望编号
- ✅ **自然语言描述** - 按照你平时写测试用例的方式即可
- ✅ **支持中文和英文**

---

#### 选项B: Excel格式 (适合批量管理)

创建Excel文件 `testcases.xlsx`,支持**3种格式**:

##### 格式1: 一行一步骤 (推荐)

| 用例ID | 用例标题 | 前置条件 | 步骤序号 | 测试步骤 | 期望结果 |
|--------|----------|----------|----------|----------|----------|
| TC001 | 用户登录 | 打开登录页 | 1 | 输入用户名"standard_user" | 用户名框显示文本 |
| TC001 | 用户登录 | 打开登录页 | 2 | 输入密码"secret_sauce" | 密码框显示掩码 |
| TC001 | 用户登录 | 打开登录页 | 3 | 点击"Login"按钮 | 进入商品列表页 |

##### 格式2: 合并单元格

| 用例ID | 用例标题 | 前置条件 | 测试步骤 | 期望结果 |
|--------|----------|----------|----------|----------|
| TC001 | 用户登录 | 打开登录页 | 1. 输入用户名<br>2. 输入密码<br>3. 点击登录 | 1. 显示文本<br>2. 显示掩码<br>3. 进入主页 |

##### 格式3: 分列格式

| 用例ID | 标题 | 前置条件 | 步骤1 | 期望1 | 步骤2 | 期望2 |
|--------|------|----------|-------|-------|-------|-------|
| TC001 | 登录 | 打开登录页 | 输入用户名 | 显示文本 | 点击登录 | 进入主页 |

**详细格式说明**: 参考 [Excel测试用例格式说明](EXCEL_TESTCASE_FORMAT.md)

---

### Step 2: 确保已录制页面交互图谱

**必须先有页面交互图谱！** 测试用例图谱依赖它。

```bash
# 如果还没录制，先运行这个
python run_v3.py --platform sauce_demo --clear-db
```

这会创建基础图谱：
```cypher
(Page)-[HAS_ACTION]->(UIElement)-[ENTER]->(Page)
```

---

### Step 3: 初始化向量索引

```bash
# 为UI元素添加向量嵌入，支持语义匹配
python scripts/init_vector_index.py
```

**输出示例**:
```
🚀 开始初始化向量索引并向量化所有元素
✓ 向量索引创建成功 (2048维)
✓ 已向量化 24 个元素
向量化率: 100.0%
```

---

### Step 4: 运行自动构建

使用 `build_testcase_graph.py` 脚本自动构建测试用例图谱。

#### 文本格式

```bash
python testcase_system/build_testcase_graph.py --file testcases.txt
```

#### Excel格式

```bash
# 使用默认工作表
python testcase_system/build_testcase_graph.py --file testcases.xlsx

# 指定工作表名称
python testcase_system/build_testcase_graph.py --file testcases.xlsx --sheet "测试用例"

# 支持CSV格式
python testcase_system/build_testcase_graph.py --file testcases.csv
```

```python
"""
自动构建测试用例图谱
从测试用例文本文件自动构建图谱
"""
import sys
from pathlib import Path
import yaml
from datetime import datetime

# 添加项目根目录
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import importlib.util

def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

# 加载模块
analyzer_module = load_module("testcase_analyzer", project_root / "testcase_system" / "testcase_analyzer.py")
graph_mgr_module = load_module("testcase_graph_manager", project_root / "testcase_system" / "testcase_graph_manager.py")
neo4j_module = load_module("neo4j_client_v3", project_root / "utils" / "neo4j_client_v3.py")
embedding_module = load_module("embedding_client", project_root / "utils" / "embedding_client.py")

TestCaseParser = analyzer_module.TestCaseParser
LLMClient = analyzer_module.LLMClient
TestCaseGraphManager = graph_mgr_module.TestCaseGraphManager
Neo4jClient = neo4j_module.Neo4jClient
QwenEmbeddingClient = embedding_module.QwenEmbeddingClient


def parse_testcase_file(file_path):
    """解析测试用例文件"""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 按【用例N】分割
    testcases = []
    parts = content.split('【用例')

    for part in parts[1:]:  # 跳过第一个空部分
        # 提取用例编号和内容
        lines = part.strip().split('\n', 1)
        if len(lines) < 2:
            continue

        case_num = lines[0].strip('】')
        case_text = lines[1].strip()

        testcases.append({
            'case_num': case_num,
            'text': case_text
        })

    return testcases


def build_testcase_graph(config, testcase_file):
    """构建测试用例图谱"""

    print("=" * 70)
    print("🚀 开始构建测试用例图谱")
    print("=" * 70)

    # 1. 初始化客户端
    print("\n📊 步骤1: 初始化客户端...")
    neo4j = Neo4jClient(
        uri=config['neo4j']['uri'],
        user=config['neo4j']['user'],
        password=config['neo4j']['password']
    )

    if not neo4j.connect():
        print("❌ Neo4j连接失败")
        return

    llm = LLMClient(
        api_url=config['llm']['api_url'],
        api_key=config['llm']['api_key'],
        model=config['llm']['model']
    )

    embedding = QwenEmbeddingClient(
        api_key=config['llm']['api_key'],
        model="text-embedding-v3"
    )

    parser = TestCaseParser(
        neo4j_client=neo4j,
        llm_client=llm,
        embedding_client=embedding,
        enable_llm=True,
        enable_vector_search=True
    )

    graph_manager = TestCaseGraphManager(neo4j)

    print("✅ 客户端初始化完成")

    # 2. 初始化Schema
    print("\n📊 步骤2: 初始化测试用例图谱Schema...")
    graph_manager.init_schema()
    print("✅ Schema初始化完成")

    # 3. 解析测试用例文件
    print(f"\n📊 步骤3: 解析测试用例文件: {testcase_file}")
    testcases = parse_testcase_file(testcase_file)
    print(f"✅ 找到 {len(testcases)} 个测试用例")

    # 4. 逐个处理测试用例
    print("\n📊 步骤4: 构建图谱...")

    for idx, testcase in enumerate(testcases, 1):
        case_num = testcase['case_num']
        case_text = testcase['text']

        print(f"\n{'=' * 70}")
        print(f"处理用例 {idx}/{len(testcases)}: 用例{case_num}")
        print(f"{'=' * 70}")

        try:
            # 4.1 LLM解析用例
            print("  🤖 LLM解析用例...")
            parsed = parser.parse_testcase(case_text)

            print(f"  ✓ 标题: {parsed.get('title', 'N/A')}")
            print(f"  ✓ 步骤数: {len(parsed.get('steps', []))}")

            # 4.2 验证可执行性
            print("  🔍 验证可执行性...")
            verification = parser.verify_testcase(parsed)

            print(f"  ✓ 可执行: {verification['executable']}")
            print(f"  ✓ 置信度: {verification['confidence']:.2f}")

            # 4.3 创建图谱节点
            print("  📝 创建图谱节点...")

            # 创建TestCase节点
            case_id = f"TC{case_num.zfill(3)}"
            graph_manager.create_testcase(
                case_id=case_id,
                title=parsed.get('title', f'用例{case_num}'),
                description=case_text[:200],
                priority='medium',
                preconditions=parsed.get('preconditions', []),
                expected_results=parsed.get('expected_results', [])
            )

            # 创建TestStep节点并映射到UIElement
            for step in parsed.get('steps', []):
                step_id = f"{case_id}_STEP{step['sequence']}"

                # 创建步骤节点
                graph_manager.create_teststep(
                    step_id=step_id,
                    case_id=case_id,
                    sequence=step['sequence'],
                    description=step['description'],
                    action=step.get('actions', [{}])[0].get('action', 'click') if step.get('actions') else 'click',
                    target_element=step.get('actions', [{}])[0].get('target_element', '') if step.get('actions') else ''
                )

                # 映射到UIElement（从验证结果中获取）
                for detail in verification.get('verification_details', []):
                    if detail['step_sequence'] == step['sequence']:
                        matched_elements = detail.get('matched_elements', [])
                        if matched_elements and isinstance(matched_elements, list):
                            # 取第一个匹配的元素
                            element = matched_elements[0] if matched_elements else None
                            if element and isinstance(element, dict):
                                element_id = element.get('element_id')
                                if element_id:
                                    graph_manager.map_step_to_element(
                                        step_id=step_id,
                                        element_id=element_id,
                                        confidence=detail.get('confidence', 0.8),
                                        mapping_method='vector_search'
                                    )

            print(f"  ✓ 用例图谱创建完成")

            # 4.4 记录执行结果（如果验证通过）
            if verification['executable']:
                execution_id = f"{case_id}_EXE_{datetime.now().strftime('%Y%m%d%H%M%S')}"
                graph_manager.record_execution(
                    execution_id=execution_id,
                    case_id=case_id,
                    result='not_executed',  # 尚未真正执行
                    executed_at=datetime.now(),
                    notes=f"自动构建时验证通过，置信度: {verification['confidence']:.2f}"
                )

        except Exception as e:
            print(f"  ❌ 处理失败: {e}")
            import traceback
            traceback.print_exc()
            continue

    # 5. 显示统计
    print("\n" + "=" * 70)
    print("📊 构建完成统计")
    print("=" * 70)

    try:
        # 查询统计信息
        with neo4j.driver.session(database=neo4j.database) as session:
            # 统计TestCase
            result = session.run("MATCH (tc:TestCase) RETURN count(tc) AS count")
            tc_count = result.single()['count']

            # 统计TestStep
            result = session.run("MATCH (ts:TestStep) RETURN count(ts) AS count")
            ts_count = result.single()['count']

            # 统计MAPS_TO关系
            result = session.run("MATCH ()-[r:MAPS_TO]->() RETURN count(r) AS count")
            maps_count = result.single()['count']

            print(f"测试用例数: {tc_count}")
            print(f"测试步骤数: {ts_count}")
            print(f"映射关系数: {maps_count}")

            if ts_count > 0:
                print(f"平均映射率: {maps_count / ts_count * 100:.1f}%")

    except Exception as e:
        print(f"统计查询失败: {e}")

    finally:
        neo4j.close()

    print("\n" + "=" * 70)
    print("✅ 测试用例图谱构建完成！")
    print("=" * 70)
    print("\n访问 http://localhost:7474/ 查看图谱")
    print("Cypher查询示例:")
    print("  MATCH (tc:TestCase)-[:HAS_STEP]->(ts:TestStep)-[:MAPS_TO]->(e:UIElement)")
    print("  RETURN tc, ts, e LIMIT 50")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="构建测试用例图谱")
    parser.add_argument("--file", required=True, help="测试用例文件路径")
    parser.add_argument("--config", default="config/settings.yaml", help="配置文件路径")

    args = parser.parse_args()

    # 加载配置
    with open(args.config, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    # 构建图谱
    build_testcase_graph(config, args.file)
```

---

### Step 5: 运行自动构建

```bash
# 构建测试用例图谱
python testcase_system/build_testcase_graph.py --file testcases.txt
```

**输出示例**:
```
🚀 开始构建测试用例图谱
======================================================================
📊 步骤1: 初始化客户端...
✅ 客户端初始化完成

📊 步骤2: 初始化测试用例图谱Schema...
✅ Schema初始化完成

📊 步骤3: 解析测试用例文件: testcases.txt
✅ 找到 2 个测试用例

📊 步骤4: 构建图谱...
======================================================================
处理用例 1/2: 用例1
======================================================================
  🤖 LLM解析用例...
  ✓ 标题: 用户登录功能
  ✓ 步骤数: 3
  🔍 验证可执行性...
  ✓ 可执行: True
  ✓ 置信度: 0.95
  📝 创建图谱节点...
  ✓ 用例图谱创建完成

======================================================================
处理用例 2/2: 用例2
======================================================================
  🤖 LLM解析用例...
  ✓ 标题: 添加商品到购物车
  ✓ 步骤数: 3
  🔍 验证可执行性...
  ✓ 可执行: True
  ✓ 置信度: 0.92
  📝 创建图谱节点...
  ✓ 用例图谱创建完成

======================================================================
📊 构建完成统计
======================================================================
测试用例数: 2
测试步骤数: 6
映射关系数: 5
平均映射率: 83.3%

✅ 测试用例图谱构建完成！

访问 http://localhost:7474/ 查看图谱
```

---

## 📊 方式2: 手动构建（高级用法）

### 使用Python API手动构建

```python
from testcase_system.testcase_graph_manager import TestCaseGraphManager
from utils.neo4j_client_v3 import Neo4jClient

# 1. 连接Neo4j
neo4j = Neo4jClient(uri, user, password)
neo4j.connect()

# 2. 创建图谱管理器
manager = TestCaseGraphManager(neo4j)

# 3. 初始化Schema（首次运行）
manager.init_schema()

# 4. 创建测试用例
manager.create_testcase(
    case_id="TC001",
    title="用户登录功能",
    description="验证用户能够成功登录系统",
    priority="high",
    preconditions=["打开登录页面"],
    expected_results=["成功进入商品列表页"]
)

# 5. 创建测试步骤
manager.create_teststep(
    step_id="TC001_STEP1",
    case_id="TC001",
    sequence=1,
    description="在用户名输入框输入standard_user",
    action="fill",
    target_element="用户名"
)

manager.create_teststep(
    step_id="TC001_STEP2",
    case_id="TC001",
    sequence=2,
    description="在密码输入框输入密码",
    action="fill",
    target_element="密码"
)

manager.create_teststep(
    step_id="TC001_STEP3",
    case_id="TC001",
    sequence=3,
    description="点击登录按钮",
    action="click",
    target_element="登录"
)

# 6. 映射步骤到UI元素（需要知道element_id）
# 方法A: 手动指定element_id
manager.map_step_to_element(
    step_id="TC001_STEP1",
    element_id="input_username",  # 从页面交互图谱中查询
    confidence=1.0,
    mapping_method="manual"
)

# 方法B: 使用向量检索自动匹配
from utils.embedding_client import QwenEmbeddingClient

embedding = QwenEmbeddingClient(api_key)
query_vector = embedding.embed_text("用户名输入框")
results = neo4j.hybrid_search_elements(
    query_text="用户名",
    query_embedding=query_vector,
    element_type="input_field",
    top_k=1
)

if results:
    best_match = results[0]
    manager.map_step_to_element(
        step_id="TC001_STEP1",
        element_id=best_match['element_id'],
        confidence=best_match.get('hybrid_score', 0.8),
        mapping_method="vector_search"
    )

# 7. 记录执行结果
from datetime import datetime

manager.record_execution(
    execution_id="EXE001",
    case_id="TC001",
    result="passed",
    executed_at=datetime.now(),
    executed_by="张三",
    environment="测试环境",
    notes="所有步骤执行成功"
)
```

---

## 🔍 构建后查看图谱

### 方法1: Neo4j Browser

访问 http://localhost:7474/

**Cypher查询示例**:

```cypher
// 1. 查看所有测试用例
MATCH (tc:TestCase)
RETURN tc

// 2. 查看完整的用例结构
MATCH (tc:TestCase)-[:HAS_STEP]->(ts:TestStep)-[:MAPS_TO]->(e:UIElement)
RETURN tc, ts, e
LIMIT 50

// 3. 查看用例执行历史
MATCH (tc:TestCase)-[:HAS_EXECUTION]->(ex:ExecutionRecord)
RETURN tc.title, ex.result, ex.executed_at
ORDER BY ex.executed_at DESC

// 4. 查找高置信度的映射
MATCH (ts:TestStep)-[r:MAPS_TO]->(e:UIElement)
WHERE r.confidence > 0.9
RETURN ts.description, e.text, r.confidence
ORDER BY r.confidence DESC

// 5. 查看用例依赖关系
MATCH (tc1:TestCase)-[:DEPENDS_ON]->(tc2:TestCase)
RETURN tc1.title AS 依赖者, tc2.title AS 被依赖者
```

### 方法2: Python查询

```python
from utils.neo4j_client_v3 import Neo4jClient

neo4j = Neo4jClient(uri, user, password)
neo4j.connect()

# 查询所有测试用例
with neo4j.driver.session() as session:
    result = session.run("""
        MATCH (tc:TestCase)
        RETURN tc.case_id, tc.title, tc.priority
        ORDER BY tc.case_id
    """)

    for record in result:
        print(f"用例: {record['tc.case_id']} - {record['tc.title']}")
```

---

## 📋 完整示例：从零开始构建

### 示例场景：Swag Labs购物流程

#### 1. 准备测试用例文件 `swag_labs_tests.txt`

```
【用例1】
标题: 用户登录
前置条件:
  1. 打开 https://www.saucedemo.com/
测试步骤:
  1. 在用户名输入框输入 "standard_user"
  2. 在密码输入框输入 "secret_sauce"
  3. 点击 "Login" 按钮
期望结果:
  1. 成功进入商品列表页
  2. 页面显示 "Products" 标题

【用例2】
标题: 添加商品到购物车
前置条件:
  1. 用户已登录
  2. 在商品列表页
测试步骤:
  1. 点击 "Sauce Labs Backpack" 商品
  2. 点击 "Add to cart" 按钮
  3. 点击购物车图标
期望结果:
  1. 购物车显示 1 件商品
  2. 商品名称为 "Sauce Labs Backpack"

【用例3】
标题: 完成购买流程
前置条件:
  1. 购物车中有商品
测试步骤:
  1. 点击 "Checkout" 按钮
  2. 填写 First Name: "John"
  3. 填写 Last Name: "Doe"
  4. 填写 Zip Code: "12345"
  5. 点击 "Continue" 按钮
  6. 点击 "Finish" 按钮
期望结果:
  1. 显示 "Thank you for your order!" 消息
  2. 订单完成
```

#### 2. 录制页面交互

```bash
python run_v3.py --platform sauce_demo --clear-db
# 手动操作浏览器，录制完整流程
```

#### 3. 初始化向量索引

```bash
python scripts/init_vector_index.py
```

#### 4. 构建测试用例图谱

```bash
python testcase_system/build_testcase_graph.py --file swag_labs_tests.txt
```

#### 5. 查看结果

访问 http://localhost:7474/ 并运行：

```cypher
MATCH path = (tc:TestCase)-[:HAS_STEP]->(ts:TestStep)-[:MAPS_TO]->(e:UIElement)
WHERE tc.case_id = 'TC001'
RETURN path
```

**可视化结果**:
```
(TestCase {title: "用户登录"})
    -[:HAS_STEP]->
(TestStep {description: "在用户名输入框输入..."})
    -[:MAPS_TO {confidence: 0.98}]->
(UIElement {text: "Username", type: "input_field"})
```

---

## 🔧 常见问题

### Q1: 映射失败怎么办？

**问题**: 部分步骤没有映射到UI元素

**原因**:
- 页面交互图谱中不存在该元素
- 元素名称差异太大（如测试用例写"用户名"，实际是"Username"）

**解决方案**:

1. **重新录制页面** - 确保所有元素都被录制
2. **检查向量化** - 运行 `python scripts/init_vector_index.py`
3. **降低匹配阈值** - 在代码中调整 `min_score`
4. **手动映射** - 使用 `map_step_to_element()` 手动指定

### Q2: 置信度很低怎么办？

**解决方案**:
- 确保测试用例描述准确
- 使用元素的实际文本（如"Add to cart"而不是"添加"）
- 检查元素类型是否正确

### Q3: 如何更新已存在的用例？

```python
# 删除旧用例
manager.delete_testcase("TC001")

# 重新创建
manager.create_testcase(...)
```

---

## 🎯 最佳实践

### 1. 测试用例编写规范

✅ **好的写法**:
```
步骤1: 点击 "Add to cart" 按钮
步骤2: 在用户名输入框输入 "admin"
```

❌ **不好的写法**:
```
步骤1: 点击那个蓝色的按钮
步骤2: 输入用户名
```

### 2. 构建顺序

```
1. 录制页面交互 (run_v3.py)
   ↓
2. 初始化向量索引 (init_vector_index.py)
   ↓
3. 构建测试用例图谱 (build_testcase_graph.py)
```

### 3. 增量更新

```bash
# 只添加新用例，不删除旧的
python testcase_system/build_testcase_graph.py --file new_cases.txt
```

---

## 📈 进阶用法

### 用例依赖关系

```python
# 创建依赖关系
manager.create_dependency(
    from_case_id="TC002",  # 添加商品
    to_case_id="TC001",    # 依赖登录
    dependency_type="prerequisite"
)
```

### 用例标签

```python
manager.add_tags(
    case_id="TC001",
    tags=["登录", "P0", "冒烟测试"]
)
```

---

## 🎉 总结

### 你的输入

**自然语言测试用例文本** - 就是你日常写的测试用例！

### 构建方法

| 方法 | 难度 | 推荐度 | 适用场景 |
|------|------|--------|---------|
| **自动构建** | ⭐ 简单 | ⭐⭐⭐⭐⭐ | 批量导入测试用例 |
| **手动API** | ⭐⭐⭐ 中等 | ⭐⭐⭐ | 精细控制，集成到CI/CD |

### 核心步骤

```
1. 录制页面交互 → 构建基础图谱
2. 初始化向量索引 → 支持语义匹配
3. 准备测试用例文本 → 自然语言描述
4. 运行自动构建 → 一键生成图谱
5. 查看和验证 → Neo4j Browser
```

就这么简单！🎊
