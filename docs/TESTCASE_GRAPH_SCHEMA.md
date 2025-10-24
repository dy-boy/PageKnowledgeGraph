# 用例图谱 Schema 设计文档

## 概述

用例图谱用于记录历史测试用例及其执行结果,作为Graph RAG的知识来源,增强用例可执行性验证的准确度。

## 图谱模型

```
┌─────────────────────────────────────────────────────┐
│                   用例图谱模型                        │
│                                                       │
│  (TestCase) -[HAS_STEP]-> (TestStep)                │
│     │                         │                      │
│     │                         │                      │
│     ▼                         ▼                      │
│  (ExecutionRecord)      (Page/UIElement)            │
│                        [MAPS_TO 页面交互图谱]        │
└─────────────────────────────────────────────────────┘
```

## 节点类型

### 1. TestCase (测试用例节点)

**标签**: `TestCase`

**属性**:
```json
{
  "case_id": "TC_001",                    // 用例ID(唯一)
  "title": "新增审核策略name为x",          // 用例标题
  "description": "测试新增审核策略功能",   // 用例描述
  "category": "功能测试",                  // 用例分类
  "priority": "高",                        // 优先级
  "platform": "mssp_platform",            // 所属平台
  "created_at": "2025-01-15T10:00:00",   // 创建时间
  "updated_at": "2025-01-15T10:00:00",   // 更新时间
  "status": "active",                     // 状态(active/deprecated)
  "success_rate": 0.95,                   // 历史成功率
  "execution_count": 20,                  // 执行次数
  "tags": ["审核策略", "新增"]            // 标签
}
```

### 2. TestStep (测试步骤节点)

**标签**: `TestStep`

**属性**:
```json
{
  "step_id": "TS_001_01",                 // 步骤ID
  "sequence": 1,                          // 步骤序号
  "description": "进入客户管理页面",       // 步骤描述
  "action": "click",                      // 操作类型
  "target_element": "客户管理",           // 目标元素
  "element_type": "link",                 // 元素类型
  "target_page": "客户管理页面",          // 目标页面
  "input_value": null,                    // 输入值(如有)
  "expected_result": "成功进入客户管理页面" // 期望结果
}
```

### 3. ExecutionRecord (执行记录节点)

**标签**: `ExecutionRecord`

**属性**:
```json
{
  "execution_id": "EXEC_20250115_001",    // 执行ID
  "case_id": "TC_001",                    // 所属用例ID
  "executed_at": "2025-01-15T14:30:00",  // 执行时间
  "result": "passed",                     // 执行结果(passed/failed/skipped)
  "duration": 12.5,                       // 执行耗时(秒)
  "executor": "张三",                     // 执行人
  "environment": "测试环境",               // 执行环境
  "error_message": null,                  // 错误信息(如有)
  "screenshot_path": null                 // 截图路径(如有)
}
```

## 关系类型

### 1. HAS_STEP (用例包含步骤)

**关系**: `(TestCase)-[HAS_STEP]->(TestStep)`

**属性**:
```json
{
  "sequence": 1,                          // 步骤顺序
  "optional": false                       // 是否可选步骤
}
```

### 2. MAPS_TO_PAGE (步骤映射到页面)

**关系**: `(TestStep)-[MAPS_TO_PAGE]->(Page)`

映射到页面交互图谱中的Page节点

**属性**:
```json
{
  "confidence": 0.95,                     // 映射置信度
  "mapping_method": "llm",                // 映射方法(llm/manual/auto)
  "verified": true                        // 是否已验证
}
```

### 3. MAPS_TO_ELEMENT (步骤映射到元素)

**关系**: `(TestStep)-[MAPS_TO_ELEMENT]->(UIElement)`

映射到页面交互图谱中的UIElement节点

**属性**:
```json
{
  "confidence": 0.9,                      // 映射置信度
  "mapping_method": "llm",                // 映射方法
  "verified": true                        // 是否已验证
}
```

### 4. HAS_EXECUTION (用例的执行记录)

**关系**: `(TestCase)-[HAS_EXECUTION]->(ExecutionRecord)`

**属性**:
```json
{
  "is_latest": true                       // 是否最新执行
}
```

### 5. DEPENDS_ON (用例依赖)

**关系**: `(TestCase)-[DEPENDS_ON]->(TestCase)`

**属性**:
```json
{
  "dependency_type": "precondition",      // 依赖类型
  "required": true                        // 是否必须依赖
}
```

### 6. NEXT_STEP (步骤顺序)

**关系**: `(TestStep)-[NEXT_STEP]->(TestStep)`

**属性**:
```json
{
  "sequence": 2                           // 下一步骤序号
}
```

## 索引设计

为提高查询性能,创建以下索引:

```cypher
// 1. TestCase唯一索引
CREATE CONSTRAINT testcase_id_unique IF NOT EXISTS
FOR (tc:TestCase) REQUIRE tc.case_id IS UNIQUE;

// 2. TestStep唯一索引
CREATE CONSTRAINT teststep_id_unique IF NOT EXISTS
FOR (ts:TestStep) REQUIRE ts.step_id IS UNIQUE;

// 3. ExecutionRecord唯一索引
CREATE CONSTRAINT execution_id_unique IF NOT EXISTS
FOR (er:ExecutionRecord) REQUIRE er.execution_id IS UNIQUE;

// 4. TestCase标题索引(用于模糊搜索)
CREATE INDEX testcase_title_index IF NOT EXISTS
FOR (tc:TestCase) ON (tc.title);

// 5. TestStep描述索引
CREATE INDEX teststep_desc_index IF NOT EXISTS
FOR (ts:TestStep) ON (ts.description);

// 6. ExecutionRecord时间索引
CREATE INDEX execution_time_index IF NOT EXISTS
FOR (er:ExecutionRecord) ON (er.executed_at);
```

## 常用查询示例

### 1. 查询用例的完整步骤序列

```cypher
MATCH path = (tc:TestCase {case_id: 'TC_001'})-[r:HAS_STEP]->(ts:TestStep)
RETURN ts.sequence as 步骤序号,
       ts.description as 步骤描述,
       ts.action as 操作类型
ORDER BY ts.sequence
```

### 2. 查询用例的历史执行记录

```cypher
MATCH (tc:TestCase {case_id: 'TC_001'})-[:HAS_EXECUTION]->(er:ExecutionRecord)
RETURN er.executed_at as 执行时间,
       er.result as 执行结果,
       er.duration as 耗时
ORDER BY er.executed_at DESC
LIMIT 10
```

### 3. 查询步骤在页面交互图谱中的映射

```cypher
MATCH (ts:TestStep {step_id: 'TS_001_01'})-[m:MAPS_TO_ELEMENT]->(e:UIElement)
RETURN ts.description as 步骤描述,
       e.text as 元素文本,
       e.element_type as 元素类型,
       m.confidence as 置信度
```

### 4. 查找相似用例

```cypher
MATCH (tc1:TestCase {case_id: 'TC_001'})-[:HAS_STEP]->(ts1:TestStep)
      -[:MAPS_TO_ELEMENT]->(e:UIElement)
      <-[:MAPS_TO_ELEMENT]-(ts2:TestStep)<-[:HAS_STEP]-(tc2:TestCase)
WHERE tc1 <> tc2
RETURN tc2.title as 相似用例,
       count(e) as 共同元素数
ORDER BY 共同元素数 DESC
LIMIT 5
```

### 5. 验证用例步骤在页面交互图谱中是否连通

```cypher
MATCH (tc:TestCase {case_id: 'TC_001'})-[:HAS_STEP]->(ts:TestStep)
OPTIONAL MATCH (ts)-[:MAPS_TO_ELEMENT]->(e:UIElement)
RETURN ts.sequence as 步骤序号,
       ts.description as 步骤描述,
       e.text as 映射元素,
       CASE WHEN e IS NOT NULL THEN '✓' ELSE '✗' END as 映射状态
ORDER BY ts.sequence
```

### 6. 统计用例执行成功率

```cypher
MATCH (tc:TestCase)-[:HAS_EXECUTION]->(er:ExecutionRecord)
WHERE tc.case_id = 'TC_001'
WITH tc,
     count(er) as 总执行次数,
     sum(CASE WHEN er.result = 'passed' THEN 1 ELSE 0 END) as 成功次数
RETURN tc.title as 用例标题,
       总执行次数,
       成功次数,
       round(成功次数 * 100.0 / 总执行次数, 2) as 成功率
```

## 与页面交互图谱的联合查询

### 验证用例路径在页面交互图谱中是否存在

```cypher
// 查询用例步骤
MATCH (tc:TestCase {case_id: 'TC_001'})-[:HAS_STEP]->(ts:TestStep)

// 映射到UIElement
MATCH (ts)-[:MAPS_TO_ELEMENT]->(e:UIElement)

// 验证元素之间的连通性
OPTIONAL MATCH path = (e)-[:HAS_ACTION|ENTER*1..3]->(next_e:UIElement)

RETURN ts.sequence as 步骤序号,
       ts.description as 步骤描述,
       e.text as 当前元素,
       count(path) > 0 as 路径存在
ORDER BY ts.sequence
```

## 数据导入建议

1. **手动编写的用例**: 通过API或工具导入
2. **自动化测试脚本**: 解析Playwright/Selenium代码生成用例节点
3. **执行记录**: 测试运行时自动写入ExecutionRecord
4. **映射关系**:
   - 初次导入: 使用LLM进行自动映射
   - 人工审核: 确认映射准确性
   - 持续优化: 根据执行结果调整映射

## 维护策略

1. **定期清理**: 删除过期的执行记录(保留最近30天)
2. **成功率更新**: 每次执行后更新TestCase的success_rate
3. **映射校验**: 定期验证MAPS_TO关系的有效性
4. **用例归档**: 将长期未使用的用例标记为deprecated
