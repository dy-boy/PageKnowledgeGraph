# 图谱数据分析查询 - 实际构建数据

---

## 📊 实际构建数据分析

基于 Neo4j 数据库的实际构建数据，提供详细的分析查询。

### 1. 完整节点统计

```cypher
-- 统计所有节点类型和数量
MATCH (n)
RETURN labels(n) as node_type, count(n) as count
ORDER BY count DESC
```

**期望输出**:
```
node_type     | count
------------- | ----
["UIElement"] | 2
["Page"]      | 1
```

### 2. 详细节点信息

#### Page 节点详细信息
```cypher
-- 查看所有页面节点详情
MATCH (p:Page)
RETURN
    p.url as page_url,
    p.title as page_title,
    p.page_type as page_type,
    labels(p) as node_labels
```

**期望输出结构**:
```
page_url                                 | page_title | page_type | node_labels
---------------------------------------- | ---------- | --------- | ------------
https://www.saucedemo.com/inventory.html | Swag Labs  | normal    | ["Page"]
```

#### UIElement 节点详细信息
```cypher
-- 查看所有UI元素节点详情
MATCH (e:UIElement)
RETURN
    e.element_id as element_id,
    e.text as element_text,
    e.element_type as element_type,
    e.selector as selector,
    e.page_url as page_url,
    e.priority as priority,
    e.action as action
ORDER BY e.element_id
```

**期望输出结构**:
```
element_id                               | element_text | element_type | selector | page_url | priority | action
---------------------------------------- | ------------ | ------------ | -------- | -------- | -------- | ------
page#button#Open Menu                    | Open Menu    | button       | button   | page_url | 5        | click
page#button#Add to cart                  | Add to cart  | button       | button   | page_url | 5        | click
```

### 3. 关系详细分析

#### HAS_ACTION 关系详情
```cypher
-- 查看所有操作关系详情
MATCH (p:Page)-[r:HAS_ACTION]->(e:UIElement)
RETURN
    p.url as from_page_url,
    p.title as from_page_title,
    r.action as action,
    r.sequence as sequence,
    e.text as element_text,
    e.element_type as element_type,
    e.action as element_action
ORDER BY r.sequence
```

**期望输出结构**:
```
from_page_url                            | from_page_title | action | sequence | element_text | element_type | element_action
---------------------------------------- | --------------- | ------ | -------- | ------------ | ------------ | --------------
https://www.saucedemo.com/inventory.html | Swag Labs       | click  | 1        | Open Menu    | button       | click
https://www.saucedemo.com/inventory.html | Swag Labs       | click  | 2        | Add to cart  | button       | click
```

#### ENTER 关系详情（如果有页面跳转）
```cypher
-- 查看所有页面跳转关系
MATCH (e:UIElement)-[r:ENTER]->(target:Page)
RETURN
    e.text as element_text,
    e.element_type as element_type,
    r.sequence as sequence,
    target.url as target_url,
    target.title as target_title
ORDER BY r.sequence
```

**当前状态**: 无ENTER关系（说明没有页面跳转发生）

### 4. 操作序列分析

#### 操作序列完整性
```cypher
-- 检查操作序列的完整性
MATCH (p:Page)-[r:HAS_ACTION]->(e:UIElement)
RETURN
    p.title,
    count(r) as action_count,
    max(r.sequence) as max_sequence,
    min(r.sequence) as min_sequence
ORDER BY p.title
```

**期望输出**:
```
page_title | action_count | max_sequence | min_sequence
----------- | ------------ | ------------ | ------------
Swag Labs  | 2            | 2            | 1
```

#### 操作类型分布
```cypher
-- 分析操作类型分布
MATCH (p:Page)-[r:HAS_ACTION]->(e:UIElement)
RETURN
    r.action as action_type,
    count(r) as action_count,
    collect(e.text) as element_texts
ORDER BY action_count DESC
```

**期望输出**:
```
action_type | action_count | element_texts
----------- | ------------ | --------------
click       | 2            | ["Open Menu", "Add to cart"]
```

### 5. 元素类型分布

#### 元素类型统计
```cypher
-- 统计UI元素类型分布
MATCH (e:UIElement)
RETURN
    e.element_type as element_type,
    count(e) as element_count,
    collect(e.text) as element_texts
ORDER BY element_count DESC
```

**期望输出**:
```
element_type | element_count | element_texts
------------ | ------------- | --------------
button       | 2             | ["Open Menu", "Add to cart"]
```

### 6. 页面元素关联分析

#### 每页元素数量
```cypher
-- 分析每页包含的元素数量
MATCH (p:Page)-[r:HAS_ACTION]->(e:UIElement)
RETURN
    p.url as page_url,
    p.title as page_title,
    count(e) as element_count,
    collect(e.text) as element_texts
ORDER BY element_count DESC
```

**期望输出**:
```
page_url                                 | page_title | element_count | element_texts
---------------------------------------- | ---------- | ------------- | --------------
https://www.saucedemo.com/inventory.html | Swag Labs   | 2             | ["Open Menu", "Add to cart"]
```

#### 元素操作优先级分析
```cypher
-- 分析元素优先级分布
MATCH (e:UIElement)
RETURN
    e.priority as priority,
    count(e) as element_count,
    collect(e.text) as element_texts
ORDER BY priority
```

**期望输出**:
```
priority | element_count | element_texts
--------- | ------------- | --------------
5        | 2             | ["Open Menu", "Add to cart"]
```

### 7. 链路验证查询

#### 测试用例路径验证
```cypher
-- 验证从当前页面通过特定操作是否能到达目标页面
MATCH path = (start:Page)-[:HAS_ACTION]-> (e:UIElement)
WHERE e.text CONTAINS 'Add to cart' AND start.title = 'Swag Labs'
RETURN
    start.title as start_page,
    e.text as action_element,
    length(path) as path_length,
    nodes(path) as path_nodes
```

#### 操作序列验证
```cypher
-- 验证操作序列的连续性
MATCH (p:Page)-[r1:HAS_ACTION]->(e1:UIElement)-[r2:HAS_ACTION]->(e2:UIElement)
WHERE p.title = 'Swag Labs'
RETURN
    r1.sequence as action1_sequence,
    e1.text as action1_element,
    r2.sequence as action2_sequence,
    e2.text as action2_element
ORDER BY r1.sequence
```

### 8. 质量检查查询

#### 重复操作检查
```cypher
-- 检查是否有重复的操作
MATCH (p:Page)-[r:HAS_ACTION]->(e:UIElement)
RETURN
    p.url,
    e.text,
    count(r) as operation_count
HAVING count(r) > 1
```

**期望输出**: 无重复操作（operation_count = 0）

#### 无效元素检查
```cypher
-- 检查是否有无效的元素（空文本或空选择器）
MATCH (e:UIElement)
WHERE e.text IS NULL OR e.text = '' OR e.selector IS NULL OR e.selector = ''
RETURN e.element_id, e.element_type
```

**期望输出**: 无无效元素（返回空结果）

### 9. Graph RAG 查询示例

#### 向量语义查询（假设已建立向量索引）
```cypher
-- 语义相似的元素查询
CALL {
    MATCH (e:UIElement)
    WHERE e.text CONTAINS 'menu' OR e.text CONTAINS 'button'
    RETURN e.element_id, e.text, e.element_type
    LIMIT 5
}
RETURN *
```

#### 测试用例匹配查询
```cypher
-- 模拟测试用例解析后的元素匹配
// 测试用例: "点击菜单按钮"
MATCH (p:Page)-[:HAS_ACTION]->(e:UIElement)
WHERE e.text CONTAINS 'Menu' AND e.element_type = 'button'
RETURN p.title, e.text, e.element_type
```

### 10. 元素可达性分析

#### 元素关联分析
```cypher
-- 分析哪些元素可以通过其他元素触发显示
MATCH (p1:Page)-[:HAS_ACTION]->(e1:UIElement),
      (p2:Page)-[:HAS_ACTION]->(e2:UIElement)
WHERE p1.url = p2.url
RETURN
    e1.text as trigger_element,
    e2.text as triggered_element,
    e1.element_type as trigger_type,
    e2.element_type as triggered_type
```

### 11. 构建质量评估

#### 操作覆盖率分析
```cypher
-- 分析已覆盖的操作类型
MATCH (p:Page)-[r:HAS_ACTION]->(e:UIElement)
RETURN
    r.action as action_type,
    count(r) as action_count,
    round(count(r) * 100.0 / count(*), 2) as percentage
ORDER BY action_count DESC
```

#### 元素类型覆盖率分析
```cypher
-- 分析已覆盖的元素类型
MATCH (e:UIElement)
RETURN
    e.element_type as element_type,
    count(e) as element_count,
    round(count(e) * 100.0 / count(*), 2) as percentage
ORDER BY element_count DESC
```

---

## 🔍 实际数据验证

将上述查询在 Neo4j Browser 中执行，可以验证以下实际数据：

### 预期数据结构
```
节点总数: 3 (1 Page + 2 UIElement)
关系总数: 2 (HAS_ACTION关系)
元素类型: button (2个)
操作类型: click (2个)
操作序列: 1 → 2
```

### 验证标准
- ✅ 页面节点数量正确
- ✅ UI元素节点数量正确
- ✅ 操作关系数量正确
- ✅ 操作序列完整
- ✅ 无重复操作
- ✅ 无无效元素

这些查询可以帮助验证Web交互图谱的构建质量和完整性。