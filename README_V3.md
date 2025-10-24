# 🎯 Web交互路径知识图谱系统 V3

> **最新更新**: 🆕 测试用例分析系统 | ✨ 支持hover操作 | 🔄 二次识别机制 | 📋 14种交互元素类型 | ✍️ 输入框填充 | ☑️ 复选框/单选框

> **🆕 新增功能**: [测试用例分析系统](docs/TESTCASE_SYSTEM_GUIDE.md) - 用例解析、链路验证、双图谱架构

## 📖 项目概述

**V3操作序列链路模型** - 记录完整的Web操作序列，支持链路验证和测试用例生成

### 🆕 V3.1 新增特性

✅ **Hover操作支持** - 支持悬浮菜单触发
✅ **二次识别机制** - hover/click后自动分析展开内容
✅ **扩展元素类型** - 支持dropdown、hover_menu、tab、card、accordion等
✅ **智能操作判断** - 根据元素类型自动选择click或hover
✅ **展开内容探索** - 自动探索悬浮框和下拉框内的选项

### 🆕 V3.2 新增特性

✅ **输入框智能填充** - 自动匹配并填充输入框值
✅ **复选框/单选框支持** - 等待用户操作(10秒),记录勾选状态
✅ **筛选结果识别** - 勾选后自动识别新出现的元素
✅ **图谱记录输入值** - HAS_ACTION关系记录input_value
✅ **筛选关系记录** - SHOW_FILTERED关系连接筛选元素和结果

### 核心目标

回答问题: **"如何通过操作序列到达某个页面/元素？链路是否通畅？"**

示例场景:
> 测试用例: 在Page1中悬浮Element1后点击Element2进入Page2
>
> 通过查询图谱验证: 该操作序列是否存在？

## 🆕 V3模型特点

### 操作序列链路模型

**V3模型结构**:
```cypher
(Page1:Page)
  -[HAS_ACTION {action:"hover", sequence:1}]->
(Element1:UIElement)
  -[HAS_ACTION {action:"click", sequence:2}]->
(Element2:UIElement)
  -[ENTER {sequence:3}]->
(Page2:Page)
```

**与旧版本对比**:

| 版本 | 模型 | 问题 |
|------|------|------|
| V1 | `(Page)-[HAS_ACTION]->(Action节点)-[LEADS_TO]->(Page)` | Action作为节点冗余 |
| V2 | `(Page)-[HAS_ACTION {element_text:"..."}]->(Page)` | **丢失中间操作步骤** |
| **V3** | `(Page)-[HAS_ACTION]->(UIElement)-[ENTER]->(Page)` | ✅ **完整操作序列** |

### 核心优势

✅ **完整记录操作序列** - 不丢失任何中间步骤
✅ **支持链路验证** - 验证操作路径是否可达
✅ **支持测试用例生成** - 基于图谱生成Playwright测试代码
✅ **支持多步操作** - hover -> click -> input 等复杂交互
✅ **UIElement独立节点** - 元素信息完整保存

## 🎨 图谱模型

### 节点类型

#### 1. Page (页面节点)
```json
{
  "url": "https://www.saucedemo.com/inventory.html",
  "title": "Swag Labs",
  "page_type": "normal"
}
```

#### 2. UIElement (UI元素节点) - **核心!**
```json
{
  "element_id": "page1#click#ProductName",
  "element_type": "product_name",
  "text": "Sauce Labs Backpack",
  "selector": ".inventory_item_name",
  "page_url": "https://..."
}
```

#### 3. TextContent / ImageContent (静态内容)
页面包含的文本和图片内容

### 关系类型

#### 1. HAS_ACTION - **操作序列关系**
```cypher
(Page) -[HAS_ACTION {action:"click", sequence:1}]-> (UIElement)
(UIElement) -[HAS_ACTION {action:"hover", sequence:2}]-> (UIElement)
(UIElement) -[HAS_ACTION {action:"expand", sequence:3}]-> (UIElement)
```

**支持的action类型**:
- `click` - 点击操作
- `hover` - 悬浮操作 ⭐V3.1
- `expand` - 展开操作(二次识别) ⭐V3.1
- `fill` - 填充输入框 ⭐V3.2 (附带`input_value`属性)
- `check` - 勾选复选框/单选框 ⭐V3.2 (附带`checked:true`属性)
- `uncheck` - 取消勾选 ⭐V3.2 (附带`checked:false`属性)
- `show_filtered` - 显示筛选结果 ⭐V3.2
- `available` - 元素可用但未操作(弹窗内容采集)

#### 2. ENTER - **进入页面关系**
```cypher
(UIElement) -[ENTER {sequence:3}]-> (Page)
```

#### 3. CONTAINS_TEXT / CONTAINS_IMAGE
```cypher
(Page) -[CONTAINS_TEXT]-> (TextContent)
(Page) -[CONTAINS_IMAGE]-> (ImageContent)
```

## 🚀 快速开始

### 1. 环境准备

```bash
cd prompts/web_interaction_graph

# 安装依赖
pip install -r requirements.txt
playwright install chromium

# 启动Neo4j
docker run -d --name neo4j -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/testneo4j neo4j:latest
```

### 2. 配置

**LLM视觉分析** ([config/settings.yaml](config/settings.yaml)):
```yaml
llm_vision:
  enabled: true
  qwen_vl:
    api_key: "sk-dc3c24db09fe4fd383c0a198dda84e0e"
    model_name: "qwen-vl-plus"
    base_url: "https://dashscope.aliyuncs.com/compatible-mode/v1"
```

**登录配置** ([config/login_configs.json](config/login_configs.json)):
```json
{
  "sauce_demo": {
    "login_url": "https://www.saucedemo.com/",
    "username": "standard_user",
    "password": "secret_sauce"
  }
}
```

### 3. 运行

```bash
# V3主程序 (操作序列模型)
python run_v3.py --platform sauce_demo --clear-db

# 参数说明:
# --platform: 平台名称 (sauce_demo | mssp_platform)
# --clear-db: 清空数据库
# --headless: 无头模式
# --disable-llm: 禁用LLM视觉分析
```

### 4. 查看图谱

访问 Neo4j Browser: http://localhost:7474/
- 用户名: `neo4j`
- 密码: `testneo4j`

## 📋 支持的交互元素

系统支持识别**14种**交互元素类型,详见 [ELEMENT_TYPES.md](ELEMENT_TYPES.md)

**核心元素类型**:
- `product_name` - 产品标题 (优先级8-9)
- `button` - 按钮 (优先级7-10)
- `link` - 链接 (优先级4-7)
- `icon_button` - 图标按钮 (优先级5-7)
- `dropdown` - 下拉框 ⭐V3.1 (需二次识别)
- `hover_menu` - 悬浮菜单 ⭐V3.1 (需hover+二次识别)
- `tab` - 标签页 ⭐V3.1
- `card` - 卡片 ⭐V3.1
- `accordion` - 折叠面板 ⭐V3.1
- `modal_trigger` - 弹窗触发器 ⭐V3.1
- `input_field` - 输入框 ⭐V3.2 (智能填充)
- `checkbox` - 复选框 ⭐V3.2 (等待用户操作)
- `radio` - 单选框 ⭐V3.2 (等待用户操作)

**二次识别机制**:
当元素包含 `requires_expansion: true` 时:
1. 执行hover/click操作
2. 等待0.5秒
3. 截图分析展开内容
4. 识别并探索展开的元素
5. 恢复原始状态

示例流程:
```
用户中心(hover_menu) -[hover]->
  ├─ 个人信息(link) -[click]-> 个人信息页
  ├─ 账号设置(link) -[click]-> 设置页
  └─ 退出登录(link) -[click]-> 登录页
```

**用户选择机制** ⭐V3.2:
当元素包含 `requires_user_choice: true` 时(checkbox/radio):
1. 显示提示,等待用户操作(默认10秒)
2. 检测勾选状态变化
3. 记录 `check` 或 `uncheck` 操作
4. 如果勾选,二次识别筛选结果
5. 记录 `SHOW_FILTERED` 关系

示例流程:
```
包邮(checkbox) -[check]->
  ├─ [SHOW_FILTERED]-> 商品A
  ├─ [SHOW_FILTERED]-> 商品B
  └─ [SHOW_FILTERED]-> 商品C
```

## 🔍 图谱查询

### 查询1: 查看操作序列

```cypher
MATCH path = (p:Page)-[:HAS_ACTION]->(e:UIElement)-[:ENTER]->(target:Page)
RETURN path
LIMIT 20
```

### 查询2: 验证操作链路

验证: "点击产品名称'Sauce Labs Backpack'能否进入详情页"

```cypher
MATCH path = (start:Page)
  -[:HAS_ACTION]-> (e:UIElement {text: "Sauce Labs Backpack"})
  -[:ENTER]-> (target:Page)
RETURN count(path) > 0 as 链路存在
```

结果: `链路存在: true` ✅

### 查询3: 查找到达某元素的所有路径

```cypher
MATCH path = (p:Page)-[:HAS_ACTION*1..5]->(e:UIElement)
WHERE e.text CONTAINS "Add to cart"
RETURN path
ORDER BY length(path)
LIMIT 5
```

### 查询4: 查询两页面间的操作路径

```cypher
MATCH path = (p1:Page {url: "/inventory.html"})
  -[:HAS_ACTION|ENTER*1..10]->
  (p2:Page {url: "/cart.html"})
RETURN
  [node in nodes(path) |
    CASE
      WHEN 'Page' IN labels(node) THEN node.title
      WHEN 'UIElement' IN labels(node) THEN node.text
    END
  ] as steps,
  [rel in relationships(path) | rel.action] as actions
ORDER BY length(path)
LIMIT 1
```

结果:
```
steps: ["Swag Labs", "Add to cart", "Cart Page"]
actions: ["click", null]
```

## 🤖 LLM视觉分析

### 智能元素检测

使用 **Qwen3-VL-Plus** 视觉模型智能识别可交互元素:

**识别能力**:
- ✅ 产品名称 (传统方法容易遗漏!)
- ✅ 图标按钮 (无文字)
- ✅ 隐藏菜单
- ✅ 优先级排序

**示例输出**:
```json
{
  "clickable_elements": [
    {
      "type": "product_name",
      "text": "Sauce Labs Backpack",
      "selector_hint": ".inventory_item_name",
      "priority": 9
    },
    {
      "type": "icon_button",
      "text": "ICON_ONLY",
      "selector_hint": "#react-burger-menu-btn",
      "description": "汉堡菜单",
      "priority": 7
    }
  ]
}
```

详见: [LLM_VISION_GUIDE.md](LLM_VISION_GUIDE.md)

## 📊 使用场景

### 场景1: 测试用例验证

**需求**: 验证"点击产品名称 -> 点击Add to cart"的操作序列是否可达

**查询**:
```cypher
MATCH path = (start:Page)
  -[:HAS_ACTION]-> (product:UIElement)
  -[:ENTER]-> (detail:Page)
  -[:HAS_ACTION]-> (cart_btn:UIElement {text: "Add to cart"})
WHERE product.element_type = "product_name"
RETURN count(path) > 0 as 链路通畅
```

### 场景2: 自动生成测试代码

基于图谱查询结果生成Playwright测试:

```python
# 查询操作路径
path = neo4j.get_path_between_pages("/inventory.html", "/cart.html")

# 生成测试代码
async def test_add_to_cart(page):
    await page.goto('/inventory.html')
    await page.click('.inventory_item_name')  # Step 1
    await page.click('button:has-text("Add to cart")')  # Step 2
    await page.click('.shopping_cart_link')  # Step 3
    assert '/cart.html' in page.url
```

### 场景3: 回归测试

**需求**: 检查之前的操作路径是否仍然有效

**查询**:
```cypher
// 历史操作序列
MATCH path = (p1:Page)-[:HAS_ACTION]->(e1)-[:HAS_ACTION]->(e2)-[:ENTER]->(p2)
WHERE e1.text = "Open Menu" AND e2.text = "About"
RETURN count(path) as 路径存在数量
```

如果返回 0，说明该操作路径已失效（页面改版）。

## 📁 项目结构

```
web_interaction_graph/
├── core/
│   └── explorer_v3.py              # V3探索引擎
├── utils/
│   ├── neo4j_client_v3.py          # V3 Neo4j客户端
│   └── llm_vision_analyzer_improved.py  # 改进版LLM分析器
├── auth/
│   └── login_manager.py            # 登录管理器
├── config/
│   ├── settings.yaml               # 系统配置
│   └── login_configs.json          # 登录配置
├── run_v3.py                       # V3主程序 ⭐
├── requirements.txt                # 依赖包
├── GRAPH_MODEL_V3.md               # V3模型详细文档
├── LLM_VISION_GUIDE.md             # LLM视觉分析指南
├── FIXES.md                        # 问题修复说明
├── CLEANUP_GUIDE.md                # 清理废弃文件指南
└── README_V3.md                    # 本文档
```

## 🔧 配置说明

### Neo4j配置
```yaml
neo4j:
  uri: "bolt://localhost:7687"
  user: "neo4j"
  password: "testneo4j"
```

### LLM视觉分析
```yaml
llm_vision:
  enabled: true                    # 启用LLM (推荐!)
  options:
    min_priority: 5                # 最低优先级阈值
    max_elements_per_page: 20      # 每页最多元素数
```

### 探索策略
```yaml
exploration:
  strategy: "dfs"                  # 深度优先搜索
  max_depth: null                  # 无深度限制
  loop_threshold: 2                # 循环检测阈值
```

## 🐛 问题排查

### 问题1: 图标元素匹配失败

**现象**: 日志显示 "未找到精确选择器: Menu Icon"

**原因**: LLM返回了描述性文字而非准确文本

**解决**: 已在 V3 中修复，LLM现在返回 `"ICON_ONLY"` 并提供 `selector_hint`

详见: [FIXES.md](FIXES.md)

### 问题2: 产品名称点击无效

**原因**: 选择器不够精确

**解决**: LLM提供 `selector_hint: ".inventory_item_name"`，优先使用精确选择器

### 问题3: 图谱中没有UIElement节点

**原因**: 使用了旧版本 (V1/V2)

**解决**: 使用 `run_v3.py` 运行V3版本

---

## 🆕 测试用例分析系统

### 功能概述

基于V3页面交互图谱构建的智能用例验证工具:

✅ **用例文本智能解析** - 将自然语言用例转换为结构化数据
✅ **链路可执行性验证** - 验证用例步骤在图谱中是否连通
✅ **混合方案匹配** - 图谱模糊查询 + LLM语义理解
✅ **双图谱架构** - 页面交互图谱 + 用例图谱

### 快速开始

```bash
# 1. 初始化用例图谱
python testcase_system/run_testcase_system.py --mode init

# 2. 测试用例解析器
python testcase_system/run_testcase_system.py --mode test
```

### 使用示例

```python
from testcase_system.testcase_analyzer import TestCaseParser, LLMClient

# 初始化
llm = LLMClient(api_url, api_key, model="qwen-plus")
parser = TestCaseParser(neo4j_client, llm, enable_llm=True)

# 解析用例
testcase_text = """
用例标题：新增审核策略name为x
前置
1. 成功进入安全托管平台
步骤
1. 进入客户管理页面，点击客户A
2. 鼠标悬浮客户服务，进入审核策略页面
...
"""

parsed = parser.parse_testcase(testcase_text)
result = parser.verify_testcase(parsed)

print(f"可执行: {result['executable']}")
print(f"置信度: {result['confidence']:.2%}")
```

### 详细文档

- [测试用例分析系统指南](docs/TESTCASE_SYSTEM_GUIDE.md) - 完整使用说明
- [用例图谱Schema设计](docs/TESTCASE_GRAPH_SCHEMA.md) - 数据模型

---

## 🚀 未来计划

### 已完成 ✅

- [x] V3页面交互图谱系统 (操作序列链路模型)
- [x] 14种交互元素类型支持
- [x] Hover操作 + 二次识别机制
- [x] 输入框填充 + Checkbox/Radio支持
- [x] 测试用例解析器 (混合方案: LLM + 图谱查询)
- [x] 用例图谱Schema设计
- [x] 链路可执行性验证

### 规划中 📋

#### **阶段2: 用例优化器** (待实现)

**目标**: 自动优化用例,提升可执行性

功能:
- 自动修正元素名称 (如"客户管理" → "客户管理系统")
- 补全缺失步骤 (根据图谱推荐中间步骤)
- 标准化用例格式
- 生成改进建议

**预期效果**:
```
输入: 用例(置信度60%)
输出: 优化后用例(置信度95%)
```

#### **阶段3: 测试点 → 用例生成器** (待实现)

**目标**: 从测试点自动生成完整测试用例

功能:
- 输入测试点: "测试新增审核策略功能"
- 查询图谱: 查找相关操作路径
- 生成用例: 自动生成步骤序列
- LLM润色: 生成符合规范的用例文本

**预期效果**:
```
输入: "测试新增客户功能"
输出:
  用例标题: 新增客户
  步骤:
    1. 进入客户管理页面
    2. 点击新增按钮
    3. 填写客户信息
    ...
```

#### **阶段4: Playwright代码生成** (待实现)

**目标**: 生成可执行的自动化测试脚本

功能:
- 输入: 验证通过的用例
- 解析: 提取操作序列和选择器
- 生成: Playwright测试代码
- 优化: 添加断言和异常处理

**预期输出**:
```python
async def test_add_customer(page):
    # 步骤1: 进入客户管理页面
    await page.click("text=客户管理")
    await expect(page).to_have_url(/.*customer/)

    # 步骤2: 点击新增按钮
    await page.click("button:has-text('新增')")
    ...
```

### 高级功能 🚀

- **向量检索层** - Graph RAG完整版 (Embedding + 相似度搜索)
- **交互文档解析器** - 从Figma/Axure自动更新图谱
- **用例智能推荐** - 基于图谱推荐测试场景
- **回归测试优先级** - 影响分析 + 优先级排序

---

## 📚 相关文档

### 页面交互图谱 (V3)
- [GRAPH_MODEL_V3.md](GRAPH_MODEL_V3.md) - V3图谱模型详细设计
- [LLM_VISION_GUIDE.md](LLM_VISION_GUIDE.md) - LLM视觉分析使用指南
- [ELEMENT_TYPES.md](ELEMENT_TYPES.md) - 14种元素类型定义

### 测试用例分析系统
- [测试用例分析系统指南](docs/TESTCASE_SYSTEM_GUIDE.md) - 完整使用说明
- [用例图谱Schema设计](docs/TESTCASE_GRAPH_SCHEMA.md) - 数据模型设计

### 项目架构
- [PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md) - 项目目录结构和架构说明
- [FIXES.md](FIXES.md) - 已修复问题说明
- [CLEANUP_GUIDE.md](CLEANUP_GUIDE.md) - 清理废弃文件指南

## 🚀 下一步

1. **测试V3版本**:
```bash
python run_v3.py --platform sauce_demo --clear-db
```

2. **查看图谱**:
   - 访问 http://localhost:7474/
   - 验证是否有 `UIElement` 节点
   - 执行示例查询

3. **清理旧文件** (可选):
   - 参考 [CLEANUP_GUIDE.md](CLEANUP_GUIDE.md)
   - 删除 V1/V2 废弃文件

4. **集成测试用例生成**:
   - 基于图谱查询自动生成测试代码
   - 验证操作路径的有效性

---

**V3操作序列链路模型 - 完整记录Web交互路径！** 🎉
