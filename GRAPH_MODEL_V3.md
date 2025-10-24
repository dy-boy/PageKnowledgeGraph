# 📊 图谱模型 V3 - 操作序列链路模型

## 🎯 设计目标

**记录完整的操作序列，支持链路验证**

用例场景：
> 我写一个测试用例：在Page1中悬浮Element1后点击Element2进入Page2页面
> 通过查询图谱可知该链路是通的

## 🔄 模型演变

### V1 模型 (废弃)
```cypher
(Page) -[HAS_ACTION]-> (Action) -[LEADS_TO]-> (Page)
```
❌ Action作为节点，冗余且不符合语义

### V2 模型 (废弃)
```cypher
(Page1) -[HAS_ACTION {action:"click", element_text:"按钮"}]-> (Page2)
```
❌ 直接跳转，**丢失了中间操作步骤**

### V3 模型 (当前)
```cypher
(Page1) -[HAS_ACTION {action:"hover"}]-> (Element1:UIElement)
  -[HAS_ACTION {action:"click"}]-> (Element2:UIElement)
  -[ENTER]-> (Page2)
```
✅ **完整记录操作序列，支持链路验证**

## 📐 图谱结构

### 节点类型 (Nodes)

#### 1. Page (页面节点)
```json
{
  "url": "https://www.saucedemo.com/inventory.html",
  "title": "Swag Labs",
  "page_type": "normal"  // normal | modal
}
```

#### 2. UIElement (UI元素节点) - **核心改变!**
```json
{
  "element_id": "page1#hover#Menu",
  "element_type": "menu",      // button | link | icon | menu | product_name
  "text": "Open Menu",          // 元素文本
  "selector": "#menu-btn",      // CSS选择器
  "page_url": "https://..."     // 所属页面
}
```

#### 3. TextContent (文本内容节点)
```json
{
  "content": "carry.allTheThings()...",
  "selector": ".description"
}
```

#### 4. ImageContent (图片内容节点)
```json
{
  "url": "https://.../backpack.jpg",
  "alt": "Sauce Labs Backpack"
}
```

### 关系类型 (Relationships)

#### 1. CONTAINS_TEXT / CONTAINS_IMAGE
页面包含静态内容
```cypher
(Page) -[CONTAINS_TEXT]-> (TextContent)
(Page) -[CONTAINS_IMAGE]-> (ImageContent)
```

#### 2. HAS_ACTION - **操作序列关系** (核心!)
记录操作步骤，形成操作链

```cypher
// Page -> UIElement (页面上的元素可以被操作)
(Page) -[HAS_ACTION {
  action: "hover",           // hover | click | input | select
  sequence: 1,               // 操作序号
  timestamp: "2025-01-17"
}]-> (UIElement)

// UIElement -> UIElement (操作元素后触发另一个元素)
(Element1) -[HAS_ACTION {
  action: "click",
  sequence: 2
}]-> (Element2)
```

#### 3. ENTER - **进入页面关系**
操作序列的终点
```cypher
(UIElement) -[ENTER {
  sequence: 3
}]-> (Page)
```

## 🌟 完整示例

### 场景1: 简单点击跳转

**操作**: 在首页点击产品名称 "Sauce Labs Backpack"

**图谱**:
```cypher
(首页:Page {url: "/inventory.html"})
  -[HAS_ACTION {action: "click", sequence: 1}]->
(产品名称:UIElement {text: "Sauce Labs Backpack", element_type: "product_name"})
  -[ENTER {sequence: 2}]->
(详情页:Page {url: "/inventory-item.html?id=4"})
```

**验证查询**:
```cypher
MATCH path = (p1:Page {url: "/inventory.html"})
  -[a1:HAS_ACTION]-> (e:UIElement {text: "Sauce Labs Backpack"})
  -[enter:ENTER]-> (p2:Page)
WHERE a1.action = "click"
RETURN path
```
✅ 链路存在 → 操作可达!

### 场景2: 多步操作序列

**操作**: 悬浮菜单图标 → 点击"All Items" → 进入列表页

**图谱**:
```cypher
(首页:Page {url: "/inventory.html"})
  -[HAS_ACTION {action: "hover", sequence: 1}]->
(菜单图标:UIElement {element_type: "icon_button", selector: "#react-burger-menu-btn"})
  -[HAS_ACTION {action: "click", sequence: 2}]->
(AllItems链接:UIElement {text: "All Items", element_type: "link"})
  -[ENTER {sequence: 3}]->
(列表页:Page {url: "/inventory.html"})
```

**验证查询**:
```cypher
MATCH path = (p1:Page)
  -[:HAS_ACTION {action: "hover"}]-> (menu:UIElement)
  -[:HAS_ACTION {action: "click"}]-> (item:UIElement {text: "All Items"})
  -[:ENTER]-> (p2:Page)
RETURN path
```
✅ 链路通！验证成功！

### 场景3: 表单输入序列

**操作**: 填写用户名 → 填写密码 → 点击登录 → 进入主页

**图谱**:
```cypher
(登录页:Page {url: "/login"})
  -[HAS_ACTION {action: "input", sequence: 1}]->
(用户名框:UIElement {element_type: "input", selector: "#username"})
  -[HAS_ACTION {action: "input", sequence: 2}]->
(密码框:UIElement {element_type: "input", selector: "#password"})
  -[HAS_ACTION {action: "click", sequence: 3}]->
(登录按钮:UIElement {text: "Login", element_type: "button"})
  -[ENTER {sequence: 4}]->
(主页:Page {url: "/inventory.html"})
```

## 🔍 关键查询

### 查询1: 如何从Page1到达Page2？

```cypher
MATCH path = (p1:Page {url: $start_url})
  -[:HAS_ACTION|ENTER*1..10]->
  (p2:Page {url: $end_url})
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

结果示例:
```
steps: ["Swag Labs", "Open Menu", "All Items", "Swag Labs"]
actions: ["hover", "click", null]
```

### 查询2: 验证操作链路是否存在

```cypher
// 测试用例: 悬浮菜单 -> 点击About -> 进入About页面
MATCH path = (start:Page)
  -[:HAS_ACTION {action: "hover"}]-> (menu:UIElement)
  -[:HAS_ACTION {action: "click"}]-> (about:UIElement)
  -[:ENTER]-> (target:Page)
WHERE menu.element_type = "menu"
  AND about.text = "About"
RETURN count(path) > 0 as 链路存在
```

### 查询3: 查找某元素的所有操作序列

```cypher
MATCH path = (p:Page)
  -[:HAS_ACTION*]-> (e:UIElement {text: "Add to cart"})
RETURN path
ORDER BY length(path)
LIMIT 5
```

### 查询4: 查找最短操作路径

```cypher
MATCH path = shortestPath(
  (start:Page {url: "/inventory.html"})
  -[:HAS_ACTION|ENTER*]->
  (end:Page {url: "/cart.html"})
)
RETURN path
```

## 🎨 图谱可视化

在Neo4j Browser中执行:
```cypher
MATCH path = (p:Page)-[:HAS_ACTION*1..3]->(e:UIElement)
RETURN path
LIMIT 50
```

**节点颜色建议**:
- 🔵 Page节点 - 蓝色 (大圆)
- 🟢 UIElement节点 - 绿色 (中圆)
- 🟡 TextContent节点 - 黄色 (小圆)
- 🟠 ImageContent节点 - 橙色 (小圆)

**边样式建议**:
- HAS_ACTION - 粗实线 (带箭头标签显示操作类型)
- ENTER - 虚线箭头
- CONTAINS_* - 细灰线

## 🆚 新旧对比

### V2模型 (直接跳转)
```cypher
(Page1) -[HAS_ACTION {action:"click", element_text:"按钮"}]-> (Page2)
```

❌ **问题**:
- 无法记录多步操作 (hover -> click)
- 无法验证操作序列
- 丢失中间元素信息

### V3模型 (操作序列)
```cypher
(Page1) -[HAS_ACTION:hover]-> (Element1)
  -[HAS_ACTION:click]-> (Element2)
  -[ENTER]-> (Page2)
```

✅ **优势**:
- ✅ 记录完整操作序列
- ✅ 支持链路验证 (测试用例生成)
- ✅ 保留中间元素信息
- ✅ 支持复杂交互 (hover后再click)

## 📝 实现要点

### 1. UIElement节点创建

```python
def create_ui_element(page_url, action_type, element_info):
    element_id = f"{page_url}#{action_type}#{element_info['text']}"

    neo4j.create_ui_element(
        element_id=element_id,
        element_type=element_info['type'],
        text=element_info['text'],
        selector=element_info['selector'],
        page_url=page_url
    )
    return element_id
```

### 2. 操作序列记录

```python
# 场景: 点击产品名称进入详情
sequence = 1

# 步骤1: Page -> UIElement (HAS_ACTION)
element_id = create_ui_element(current_url, "click", element_info)
neo4j.link_with_action(
    from_type="Page",
    from_id=current_url,
    to_type="UIElement",
    to_id=element_id,
    action="click",
    sequence=sequence
)

# 步骤2: UIElement -> Page (ENTER)
sequence += 1
neo4j.link_element_to_page(
    element_id=element_id,
    page_url=new_url,
    sequence=sequence
)
```

### 3. 多步操作记录

```python
# 场景: hover菜单 -> click子项
sequence = 1

# 步骤1: Page -[HAS_ACTION:hover]-> MenuIcon
menu_id = create_ui_element(current_url, "hover", menu_icon_info)
neo4j.link_with_action(..., action="hover", sequence=sequence)

# 步骤2: MenuIcon -[HAS_ACTION:click]-> MenuItem
sequence += 1
item_id = create_ui_element(current_url, "click", menu_item_info)
neo4j.link_element_to_element(
    from_element_id=menu_id,
    to_element_id=item_id,
    action="click",
    sequence=sequence
)

# 步骤3: MenuItem -[ENTER]-> TargetPage
sequence += 1
neo4j.link_element_to_page(item_id, target_url, sequence)
```

## 🚀 测试用例生成

基于图谱自动生成测试代码:

```python
# 查询操作路径
path = neo4j.get_path_between_pages(
    start_url="/inventory.html",
    end_url="/cart.html"
)

# 生成Playwright测试代码
def generate_test(path):
    code = ["async def test_navigation(page):"]
    code.append(f"    await page.goto('{path.start_url}')")

    for step in path.steps:
        if step.action == "hover":
            code.append(f"    await page.hover('{step.selector}')")
        elif step.action == "click":
            code.append(f"    await page.click('{step.selector}')")
        elif step.action == "input":
            code.append(f"    await page.fill('{step.selector}', '{step.value}')")

    code.append(f"    assert page.url == '{path.end_url}'")
    return "\n".join(code)
```

生成结果:
```python
async def test_navigation(page):
    await page.goto('/inventory.html')
    await page.hover('#react-burger-menu-btn')
    await page.click('a:has-text("All Items")')
    assert page.url == '/inventory.html'
```

## 📊 性能优化

### 1. 使用序号优化查询

```cypher
// 按sequence排序获取操作顺序
MATCH path = (p:Page)-[r:HAS_ACTION*]->(e)
RETURN path
ORDER BY r[0].sequence, r[1].sequence
```

### 2. 限制操作链长度

```cypher
// 最多查找5步操作
MATCH path = (p1:Page)-[:HAS_ACTION|ENTER*1..5]->(p2:Page)
```

### 3. 索引优化

```cypher
CREATE INDEX page_url FOR (p:Page) ON (p.url);
CREATE INDEX element_id FOR (e:UIElement) ON (e.element_id);
CREATE INDEX element_text FOR (e:UIElement) ON (e.text);
```

---

**V3模型完整支持操作序列链路验证！** 🎉
