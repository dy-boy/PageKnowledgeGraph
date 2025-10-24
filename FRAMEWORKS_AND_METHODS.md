# Web交互图谱系统 - 框架和方法详解

---

## 📚 目录

1. [核心技术框架](#核心技术框架)
2. [图谱构建方法](#图谱构建方法)
3. [页面分析方法](#页面分析方法)
4. [元素识别技术](#元素识别技术)
5. [交互录制方法](#交互录制方法)
6. [Graph RAG架构](#graph-rag架构)
7. [数据存储和查询](#数据存储和查询)

---

## 核心技术框架

### 1. 浏览器自动化框架：Playwright

#### 框架简介
```
Playwright 1.40+
├── 跨浏览器支持 (Chromium, Firefox, WebKit)
├── 异步API (async/await)
├── 完整的页面自动化能力
└── 精确的元素定位和操作
```

#### 在项目中的应用

**位置**: `core/explorer_v3.py`, `run_v3.py`

**核心功能**:

```python
# 1. 页面导航
await page.goto(url, wait_until='load')
await page.wait_for_load_state('networkidle', timeout=3000)

# 2. 元素定位和操作
await page.click(selector, timeout=5000)
await page.hover(selector, timeout=5000)
await page.fill(selector, value)

# 3. 页面内容分析
content = await page.content()
text = await page.get_text_content()
html = await page.locator(selector).get_attribute('class')

# 4. 事件监听
page.on("popup", lambda popup: ...)
page.on("dialog", lambda dialog: ...)
```

**关键特性**:
- ✅ 异步执行，提高效率
- ✅ 自动等待元素就绪
- ✅ 完整的网络监控
- ✅ 截图和录制支持
- ✅ 无需额外驱动（内置Chromium）

---

### 2. 图数据库框架：Neo4j

#### 框架简介
```
Neo4j 5.11+
├── 图数据存储和查询
├── Cypher查询语言
├── 向量索引支持
├── 高效的关系查询
└── 完整的事务支持
```

#### 在项目中的应用

**位置**: `utils/neo4j_client_v3.py`

**核心功能**:

```python
# 1. 连接和初始化
from neo4j import GraphDatabase
driver = GraphDatabase.driver(uri, auth=(user, password))

# 2. 节点创建
session.run("""
    CREATE (p:Page {url: $url, title: $title})
    """, url=url, title=title)

# 3. 关系创建
session.run("""
    MATCH (p:Page), (e:UIElement)
    WHERE p.url = $page_url AND e.element_id = $element_id
    CREATE (p)-[:HAS_ACTION {action: $action, sequence: $seq}]->(e)
    """)

# 4. 图谱查询
session.run("""
    MATCH path = (p:Page)-[:HAS_ACTION*1..5]->(e:UIElement)
    RETURN path
    """)

# 5. 向量搜索
session.run("""
    CALL db.index.vector.queryNodes($index, $k, $vector)
    YIELD node, score
    RETURN node, score
    """)
```

**关键特性**:
- ✅ 原生图存储，高效的关系查询
- ✅ 强大的Cypher查询语言
- ✅ 向量索引支持（5.11+）
- ✅ 事务一致性保证
- ✅ 完整的备份和恢复

---

### 3. 向量嵌入框架：千问Embedding

#### 框架简介
```
Qwen Embedding-V3
├── 2048维向量
├── 多语言支持
├── 低维度优化
└── 高精度语义相似度
```

#### 在项目中的应用

**位置**: `utils/embedding_client.py`

**核心功能**:

```python
from utils.embedding_client import QwenEmbeddingClient

# 1. 初始化
embedding_client = QwenEmbeddingClient(api_key=api_key)

# 2. 文本向量化
embedding = embedding_client.embed_text("点击登录按钮")
# 返回: [0.123, -0.456, ..., 0.789]  (2048维)

# 3. 批量向量化
embeddings = embedding_client.embed_texts([
    "点击登录",
    "点击登陆",
    "Sign in"
])

# 4. 相似度计算
similarity = embedding_client.compute_similarity(
    query_embedding,
    candidate_embedding
)
```

**关键特性**:
- ✅ 2048维高精度向量
- ✅ 支持中英文混合
- ✅ 语义级别的相似度匹配
- ✅ Token计费模式
- ✅ 批量处理效率高

---

### 4. LLM推理框架：千问Qwen

#### 框架简介
```
Qwen Series
├── Qwen-Plus (通用推理)
├── Qwen-VL-Plus (多模态视觉)
├── Qwen2.5-72B (深度推理)
└── Qwen3 (最新版本)
```

#### 在项目中的应用

**位置**: `utils/llm_vision_analyzer_improved.py`

**核心功能**:

```python
from utils.llm_vision_analyzer_improved import LLMVisionAnalyzer

# 1. 初始化
llm_analyzer = LLMVisionAnalyzer(
    api_key=api_key,
    model="qwen-plus",  # or "qwen-vl-plus" for vision
    temperature=0.7
)

# 2. 页面分析（视觉分析）
page_screenshot = await page.screenshot()
analysis = await llm_analyzer.analyze_page(page_screenshot)
# 返回: {
#   "clickable_elements": [...],
#   "text_content": [...],
#   "images": [...]
# }

# 3. 自然语言处理
response = await llm_analyzer.call_qwen(
    messages=[
        {"role": "user", "content": "分析这个测试步骤..."}
    ]
)
```

**关键特性**:
- ✅ 多模态理解（文本+图像）
- ✅ 强大的推理能力
- ✅ 支持上下文理解
- ✅ 可配置温度参数
- ✅ 流式响应支持

---

## 图谱构建方法

### 1. 深度优先搜索（DFS）策略

#### 方法原理

```
DFS探索策略
├── 初始化: start_url
├── 递归探索:
│   ├── 加载当前页面
│   ├── 提取所有可交互元素
│   ├── 对每个元素执行操作
│   ├── 记录操作前后的页面变化
│   ├── 递归探索新页面
│   └── 回退到当前页面
└── 终止条件:
    ├── 达到最大深度
    ├── 访问过该页面
    └── 操作次数超过阈值
```

#### 在项目中的实现

**位置**: `core/explorer_v3.py` - `InteractionExplorer.explore()` 方法

**核心代码**:

```python
async def explore(self, start_url: str, page: Page, platform: str = None):
    """
    DFS深度优先探索
    """
    # 初始化
    state = ExplorationState()
    state.visited_urls.add(start_url)

    # 主循环
    await self._explore_page(
        page=page,
        page_url=start_url,
        state=state,
        depth=0
    )

    return state

async def _explore_page(
    self,
    page: Page,
    page_url: str,
    state: ExplorationState,
    depth: int
):
    """
    递归探索单个页面
    """
    # 1. 加载页面
    await page.goto(page_url, wait_until='load')

    # 2. 提取元素
    elements = await self._analyze_page(page, page_url)

    # 3. 执行操作
    for element in elements:
        new_url = await self._perform_action(page, element, state)

        # 4. 递归探索新页面
        if new_url and new_url not in state.visited_urls:
            state.visited_urls.add(new_url)
            await self._explore_page(
                page=page,
                page_url=new_url,
                state=state,
                depth=depth + 1
            )

    # 5. 回退（由Playwright自动处理或显式导航）
    await page.go_back()
```

#### 优势
- ✅ **完整性**: 深入探索所有分支
- ✅ **序列记录**: 按操作顺序记录链路
- ✅ **内存效率**: 递归栈式存储
- ✅ **应用场景**: 单一流程的完整记录

---

### 2. 广度优先搜索（BFS）策略

#### 方法原理

```
BFS广度优先策略
├── 初始化: 队列[start_url]
├── 循环处理:
│   ├── 出队当前页面
│   ├── 提取所有可交互元素
│   ├── 分类: 导航菜单 vs 功能链接
│   ├── 点击功能链接
│   │   ├── 检测页面变化
│   │   ├── 入队新页面
│   │   └── 回退到当前页面
│   └── 标记页面为已访问
└── 终止条件: 队列为空
```

#### 应用场景
- 避免无限循环（导航菜单重复点击）
- 平衡覆盖率和效率
- 多层级页面探索

---

### 3. 页面指纹识别方法

#### 方法原理

```python
def _compute_page_fingerprint(page_content: str) -> str:
    """
    生成页面内容指纹，用于检测页面是否变化
    """
    # 1. 提取关键内容
    key_elements = extract_meaningful_content(page_content)

    # 2. 生成哈希
    content_hash = hashlib.md5(key_elements.encode()).hexdigest()

    # 3. 返回指纹
    return content_hash
```

#### 使用场景
- 检测SPA应用的页面变化
- 避免记录重复的页面状态
- 识别页面加载是否完成

---

## 页面分析方法

### 1. 传统DOM分析方法

#### 方法原理

```javascript
// 使用JavaScript提取页面元素信息
function analyzePageTraditional() {
    const elements = [];

    // 1. 遍历所有可交互元素
    const selectors = ['button', 'a', 'input', 'select', 'form'];

    for (const selector of selectors) {
        document.querySelectorAll(selector).forEach(elem => {
            if (isClickable(elem)) {  // 检查是否可点击
                elements.push({
                    type: elem.tagName.toLowerCase(),
                    text: elem.textContent.trim(),
                    selector: generateSelector(elem),
                    position: elem.getBoundingClientRect(),
                    visibility: isVisible(elem)
                });
            }
        });
    }

    // 2. 返回元素列表
    return elements;
}
```

#### 在项目中的实现

**位置**: `core/explorer_v3.py` - `_analyze_page_traditional()` 方法

**关键检查**:
- ✅ **可见性**: offsetParent !== null
- ✅ **可点击性**: clickable element types
- ✅ **文本内容**: 元素文本或占位符
- ✅ **选择器唯一性**: ID > Class > Tag

---

### 2. LLM视觉分析方法

#### 方法原理

```
LLM视觉分析流程:
1. 截取页面截图 (page.screenshot())
2. 转换为base64编码
3. 发送给LLM视觉模型
4. LLM识别:
   ├── 可点击的UI元素
   ├── 文本内容和标签
   ├── 图片和媒体
   └── 页面结构信息
5. 返回结构化数据
```

#### 在项目中的实现

**位置**: `utils/llm_vision_analyzer_improved.py`

**关键特性**:
- 支持多语言识别
- 深层次的页面理解
- 上下文感知分析
- 高准确率的元素定位

#### 对比表

| 方面 | 传统DOM分析 | LLM视觉分析 |
|------|-----------|-----------|
| **速度** | 快 (<100ms) | 慢 (1-3s) |
| **准确率** | 高 (DOM级别) | 很高 (语义级) |
| **覆盖率** | 完整 | 可能遗漏动态元素 |
| **成本** | 无 | Token消耗 |
| **适用场景** | 标准Web | 复杂UI/动态应用 |

---

## 元素识别技术

### 1. 元素分类系统（14种类型）

#### 分类体系

```
UIElement
├── 交互类
│   ├── button - 按钮
│   ├── link - 链接
│   ├── input_field - 输入框
│   ├── checkbox - 复选框
│   ├── radio - 单选框
│   ├── dropdown - 下拉框
│   ├── menu - 菜单
│   ├── tab - 标签页
│   └── card - 卡片
├── 视觉类
│   ├── image - 图片
│   ├── text - 文本
│   └── container - 容器
└── 其他
    └── other - 其他类型
```

#### 在项目中的实现

**位置**: `core/explorer_v3.py` - 元素类型检测

```python
def detect_element_type(element) -> str:
    """
    根据DOM属性识别元素类型
    """
    tag = element.tag_name.lower()
    role = element.get_attribute('role')
    elem_type = element.get_attribute('type')

    # 规则匹配
    if tag == 'button' or elem_type == 'button':
        return 'button'
    elif tag == 'a':
        return 'link'
    elif tag == 'input':
        if elem_type == 'checkbox':
            return 'checkbox'
        elif elem_type == 'radio':
            return 'radio'
        else:
            return 'input_field'
    elif tag == 'select':
        return 'dropdown'
    elif role == 'tablist':
        return 'tab'
    elif role == 'menuitem' or tag == 'menu':
        return 'menu'
    else:
        return 'other'
```

---

### 2. 元素选择器生成方法

#### 选择器优先级策略

```
选择器生成优先级:
1. ID选择器 (#id) - 最唯一
2. Class选择器 (.class)
3. 属性选择器 ([data-test])
4. Tag选择器 (div, button)
5. 复合选择器 (div.class)
6. XPath选择器 - 最后手段
```

#### 在项目中的实现

```python
def generate_selector(element) -> str:
    """
    为元素生成最优选择器
    """
    # 1. 尝试ID
    elem_id = element.get_attribute('id')
    if elem_id:
        return f"#{elem_id}"

    # 2. 尝试Class
    classes = element.get_attribute('class')
    if classes and is_unique_enough(classes):
        return f".{classes.split()[0]}"

    # 3. 尝试data属性
    data_test = element.get_attribute('data-test')
    if data_test:
        return f'[data-test="{data_test}"]'

    # 4. Tag选择器
    tag = element.tag_name.lower()
    if is_unique_in_page(tag):
        return tag

    # 5. 回退到CSS选择器
    return element.evaluate('el => el.className')
```

---

### 3. 优先级评分系统

#### 评分维度

```
优先级评分 = Σ 权重 × 维度分数

维度包括:
1. 可见性权重 (30%)
   ├── 完全可见: 100%
   ├── 部分可见: 50%
   └── 不可见: 0%

2. 可交互性权重 (30%)
   ├── 直接点击: 100%
   ├── 需要滚动: 70%
   └── 需要父操作: 30%

3. 文本清晰度权重 (20%)
   ├── 清晰标签: 100%
   ├── 图标: 50%
   └── 无标签: 10%

4. 位置权重 (20%)
   ├── 视口内: 100%
   ├── 需滚动: 70%
   └── 页面外: 0%
```

#### 实现示例

```python
def calculate_priority(element) -> int:
    """计算元素优先级 (1-10)"""
    priority = 0

    # 可见性
    if is_visible(element):
        priority += 3

    # 可交互性
    if is_clickable(element):
        priority += 3

    # 文本清晰度
    if has_clear_label(element):
        priority += 2

    # 位置
    if is_in_viewport(element):
        priority += 2

    return max(1, min(10, priority))
```

---

## 交互录制方法

### 1. 操作类型定义

#### 支持的操作类型

| 操作类型 | 代码 | 适用元素 | 实现方式 |
|---------|------|---------|---------|
| 点击 | click | button, link, menu, card | page.click(selector) |
| 悬浮 | hover | menu, tooltip | page.hover(selector) |
| 填充 | fill | input, textarea | page.fill(selector, value) |
| 勾选 | check | checkbox | page.check(selector) |
| 取消 | uncheck | checkbox | page.uncheck(selector) |
| 选择 | select | dropdown, radio | page.select_option(selector, value) |
| 滚动 | scroll | container | page.evaluate('() => window.scrollBy(...)') |
| 等待 | wait | - | page.wait_for(condition) |

---

### 2. 操作序列记录方法

#### 序列数据结构

```python
class ActionSequence:
    """操作序列记录"""
    def __init__(self):
        self.sequence_counter: int = 0
        self.actions: List[Action] = []

class Action:
    """单个操作"""
    def __init__(self):
        self.sequence: int          # 操作序号
        self.action_type: str       # 操作类型 (click, hover等)
        self.element_id: str        # UI元素ID
        self.element_text: str      # 元素文本
        self.element_type: str      # 元素类型
        self.page_url: str          # 操作所在页面
        self.timestamp: datetime    # 操作时间戳
        self.success: bool          # 操作是否成功
        self.duration_ms: int       # 操作耗时
        self.error_message: str     # 错误信息（如有）
```

#### 在项目中的实现

**位置**: `core/explorer_v3.py` - `_perform_action()` 方法

```python
async def _perform_action(
    self,
    page: Page,
    element_info: Dict,
    action_type: str = 'click',
    state: ExplorationState = None
):
    """
    执行操作并记录
    """
    start_time = datetime.now()

    try:
        # 1. 执行操作
        if action_type == 'click':
            await page.click(element_info['selector'], timeout=5000)
        elif action_type == 'hover':
            await page.hover(element_info['selector'], timeout=5000)
        elif action_type == 'fill':
            await page.fill(element_info['selector'], element_info['value'])

        # 2. 等待页面稳定
        await asyncio.sleep(2)
        try:
            await page.wait_for_load_state('networkidle', timeout=3000)
        except:
            pass

        # 3. 记录操作
        state.sequence_counter += 1
        action = Action(
            sequence=state.sequence_counter,
            action_type=action_type,
            element_id=element_info.get('element_id'),
            element_text=element_info.get('text'),
            element_type=element_info.get('type'),
            timestamp=datetime.now(),
            success=True,
            duration_ms=(datetime.now() - start_time).total_seconds() * 1000
        )

        # 4. 存储到Neo4j
        self.neo4j.record_action(action)

        return page.url

    except Exception as e:
        # 记录失败
        logger.error(f"操作失败: {e}")
        return None
```

---

## Graph RAG架构

### 1. 架构概览

```
Graph RAG 完整流程
│
├── Graph (图谱层)
│   ├── Neo4j数据库
│   ├── Page节点
│   ├── UIElement节点
│   ├── HAS_ACTION关系
│   └── ENTER关系
│
├── Vector (向量层)
│   ├── 千问Embedding
│   ├── 2048维向量
│   ├── Neo4j向量索引
│   └── 语义相似度搜索
│
└── LLM (推理层)
    ├── 千问Qwen系列
    ├── 测试用例解析
    ├── 元素匹配推理
    └── 路径验证推理
```

### 2. 混合检索策略

#### 三层检索策略

```
检索请求: "点击登录按钮"
    │
    ├── Layer 1: 向量检索 (70% 权重)
    │   ├── 文本向量化
    │   ├── Neo4j向量搜索
    │   └── 返回相似元素 (Top-K)
    │
    ├── Layer 2: 文本检索 (20% 权重)
    │   ├── 关键词提取
    │   ├── 模糊匹配
    │   └── 返回匹配元素
    │
    └── Layer 3: 图谱验证 (10% 权重)
        ├── 路径连通性检查
        ├── 上下文关系验证
        └── 返回最终结果
```

#### 在项目中的实现

**位置**: `utils/neo4j_client_v3.py`

```python
def hybrid_search_elements(
    self,
    query_text: str,
    query_embedding: List[float],
    vector_weight: float = 0.7
) -> List[Dict]:
    """
    混合检索: 向量 + 文本 + 图谱
    """
    # 1. 向量搜索
    vector_results = self._vector_search(query_embedding, top_k=10)
    vector_scores = {r['element_id']: r['score'] for r in vector_results}

    # 2. 文本搜索
    text_results = self._text_search(query_text, top_k=10)
    text_scores = {r['element_id']: r['score'] for r in text_results}

    # 3. 融合评分
    combined_scores = {}
    for element_id in set(list(vector_scores.keys()) + list(text_scores.keys())):
        v_score = vector_scores.get(element_id, 0) * vector_weight
        t_score = text_scores.get(element_id, 0) * (1 - vector_weight)
        combined_scores[element_id] = v_score + t_score

    # 4. 排序和返回
    sorted_results = sorted(
        combined_scores.items(),
        key=lambda x: x[1],
        reverse=True
    )

    return [self.get_element(eid) for eid, score in sorted_results[:5]]
```

---

### 3. 智能降级机制

#### 降级流程

```
尝试匹配 "Add to cart"
    │
    ├─ Step 1: 向量检索 (精确相似)
    │   ├─ 成功? ──→ 返回结果
    │   └─ 失败 ↓
    │
    ├─ Step 2: 模糊文本匹配
    │   ├─ 成功? ──→ 返回结果
    │   └─ 失败 ↓
    │
    ├─ Step 3: 部分词匹配
    │   ├─ "cart" 匹配? ──→ 返回结果
    │   └─ 失败 ↓
    │
    └─ Step 4: 路径推理
        ├─ 从上下文推断位置
        └─ 返回最可能的元素
```

---

## 数据存储和查询

### 1. Neo4j数据模型

#### 节点模型

```
Page节点:
{
  url: String (唯一),
  title: String,
  page_type: Enum [normal, modal, popup],
  visit_count: Integer,
  last_visited: DateTime,
  content_hash: String
}

UIElement节点:
{
  element_id: String (唯一),
  text: String,
  element_type: Enum [button, link, input...],
  selector: String,
  page_url: String (外键),
  priority: Integer (1-10),
  action: Enum [click, hover, fill...],
  position: String,
  is_visible: Boolean,
  xpath: String
}
```

#### 关系模型

```
HAS_ACTION关系:
(Page) -[:HAS_ACTION]-> (UIElement)
{
  action: String [click, hover, fill, check...],
  sequence: Integer,
  timestamp: DateTime,
  success: Boolean,
  duration_ms: Integer
}

ENTER关系:
(UIElement) -[:ENTER]-> (Page)
{
  sequence: Integer,
  timestamp: DateTime,
  page_load_time: Integer
}
```

### 2. Cypher查询示例

#### 基础查询

```cypher
-- 查询所有页面节点
MATCH (p:Page)
RETURN p.url, p.title
ORDER BY p.last_visited DESC

-- 查询特定页面的所有元素
MATCH (p:Page {url: $url})-[:HAS_ACTION]->(e:UIElement)
RETURN e.text, e.element_type, e.action
ORDER BY e.priority DESC

-- 查询操作序列
MATCH (p:Page)-[r:HAS_ACTION]->(e:UIElement)
WHERE p.url = $url
RETURN r.sequence, e.text, r.action
ORDER BY r.sequence
```

#### 复杂查询

```cypher
-- 查询从起点页面到终点页面的所有路径
MATCH path = (start:Page {url: $start_url})
  -[:HAS_ACTION*1..10]->
  (end:Page {url: $end_url})
RETURN path, length(path) as path_length
ORDER BY path_length

-- 查询包含特定操作的路径
MATCH path = (p1:Page)-[:HAS_ACTION]->(e:UIElement)-[:ENTER]->(p2:Page)
WHERE e.text CONTAINS $text AND e.element_type = $type
RETURN p1.title, e.text, p2.title
```

---

## 总结表

| 方面 | 框架/技术 | 功能 |
|------|---------|------|
| **浏览器自动化** | Playwright 1.40+ | 页面导航、元素操作、事件监听 |
| **图数据库** | Neo4j 5.11+ | 图存储、Cypher查询、向量索引 |
| **向量嵌入** | Qwen Embedding-V3 | 文本向量化、语义相似度 |
| **LLM推理** | Qwen系列 | 页面分析、用例解析、推理 |
| **页面分析** | DOM分析 + LLM视觉 | 元素识别、类型分类 |
| **图谱构建** | DFS/BFS | 深度优先/广度优先探索 |
| **检索策略** | 混合检索 | 向量70% + 文本30% |
| **元素分类** | 14种类型系统 | button, link, input等 |

---

## 核心优势

✅ **完整的自动化** - 从页面录制到用例验证的完整链条
✅ **高精度识别** - 传统DOM + LLM视觉分析双重保障
✅ **智能推理** - Graph RAG实现完整的语义理解
✅ **可扩展设计** - 支持多种元素类型和操作类型
✅ **高效查询** - Neo4j图数据库的高效关系查询
✅ **智能降级** - 多层次的检索和降级机制