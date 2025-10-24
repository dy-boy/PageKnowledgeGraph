# 支持的交互元素类型

本文档详细说明系统支持识别和操作的所有交互元素类型。

## 📋 元素类型列表

### 1. **product_name** - 产品标题
- **描述**: 产品名称,通常可点击查看详情
- **操作**: click
- **优先级**: 8-9
- **示例**: "Sauce Labs Backpack", "iPhone 15 Pro"
- **CSS选择器**:
  - `a.inventory_item_name`
  - `.product-name`
  - `[class*='product']`

### 2. **button** - 按钮
- **描述**: 有明确文字的操作按钮
- **操作**: click
- **优先级**: 7-10
- **示例**: "Add to cart", "登录", "提交"
- **CSS选择器**:
  - `button`
  - `input[type='button']`
  - `.btn`
  - `[role='button']`

### 3. **menu** - 菜单按钮
- **描述**: 菜单导航按钮
- **操作**: click
- **优先级**: 6-8
- **示例**: "全部分类", "设置", "帮助"
- **CSS选择器**:
  - `.menu`
  - `[role='button']`

### 4. **icon_button** - 纯图标按钮
- **描述**: 无文字或文字不明显的图标按钮
- **操作**: click
- **优先级**: 5-7
- **特殊标识**: text字段为 "ICON_ONLY"
- **示例**: 汉堡菜单☰, 购物车🛒, 搜索🔍
- **CSS选择器**:
  - `#react-burger-menu-btn`
  - `.shopping_cart_link`
  - `[class*='icon']`

### 5. **link** - 链接
- **描述**: 超链接元素
- **操作**: click
- **优先级**: 4-7
- **示例**: "查看详情", "了解更多"
- **CSS选择器**:
  - `a[href]`

### 6. **dropdown** - 下拉选择框 ⭐新增
- **描述**: 需要click展开的下拉选择框
- **操作**: click → 二次识别
- **优先级**: 6
- **特性**: `requires_expansion: true`
- **示例**: "请选择城市", "排序方式"
- **CSS选择器**:
  - `select`
  - `.dropdown`
  - `[class*='select']`
- **二次识别**: 点击后截图分析展开的选项列表

### 7. **hover_menu** - 悬浮菜单触发器 ⭐新增
- **描述**: 需要hover触发的悬浮菜单
- **操作**: hover → 二次识别
- **优先级**: 7
- **特性**: `requires_expansion: true`
- **示例**: "用户中心", "我的账户"
- **CSS选择器**:
  - `.dropdown`
  - `.menu-trigger`
  - `[class*='menu']`
- **二次识别**: hover后截图分析悬浮框内的选项

### 8. **tab** - 标签页切换 ⭐新增
- **描述**: 标签页切换按钮
- **操作**: click
- **优先级**: 6
- **示例**: "全部订单", "待付款", "待发货"
- **CSS选择器**:
  - `.tab`
  - `[role='tab']`
  - `.nav-item`

### 9. **card** - 可点击卡片 ⭐新增
- **描述**: 可点击的卡片容器
- **操作**: click
- **优先级**: 7
- **示例**: 产品卡片, 文章卡片
- **CSS选择器**:
  - `.card`
  - `[class*='card']`

### 10. **accordion** - 折叠面板 ⭐新增
- **描述**: 需要click展开的折叠面板
- **操作**: click → 二次识别
- **优先级**: 6
- **特性**: `requires_expansion: true`
- **示例**: FAQ问题列表
- **CSS选择器**:
  - `.accordion`
  - `[class*='collapse']`

### 11. **modal_trigger** - 弹窗触发器 ⭐新增
- **描述**: 触发弹窗的按钮
- **操作**: click
- **优先级**: 7
- **示例**: "查看详情", "编辑信息"
- **CSS选择器**:
  - `[data-toggle='modal']`
  - `[class*='modal']`

### 12. **input_field** - 输入框 ⭐新增
- **描述**: 文本输入框、搜索框、密码框等需要输入内容的字段
- **操作**: fill (自动填充)
- **优先级**: 7-9
- **示例**: "搜索关键词", "用户名", "密码"
- **特殊字段**:
  - `placeholder`: 输入框提示文字
  - `input_type`: 输入类型 (text/password/search/email等)
- **CSS选择器**:
  - `input[type='text']`
  - `input[type='password']`
  - `input[type='search']`
  - `textarea`
- **自动填充**: 根据 [input_values.json](../config/input_values.json) 配置自动匹配输入值

## 🎯 操作类型

### 基础操作
- **click**: 点击元素(默认)
- **hover**: 悬浮在元素上
- **fill**: 填充输入框 ⭐新增

### 复合操作(二次识别)
- **click → expand**: 点击展开 → 分析内部内容
- **hover → expand**: 悬浮展开 → 分析悬浮框内容

### 输入操作
- **fill + input_value**: 自动填充输入框
  - 根据元素文本/placeholder智能匹配输入值
  - 支持平台特定配置
  - 在图谱中记录输入的值

## 📊 优先级规则

| 优先级 | 范围 | 说明 |
|--------|------|------|
| **10** | 极重要 | 登录按钮、提交按钮 |
| **8-9** | 重要 | 产品名称、购物车、主功能按钮 |
| **5-7** | 中等 | 菜单、标签页、下拉框、次要链接 |
| **1-4** | 低 | 页脚链接、版权信息 |

**配置过滤**:
```yaml
llm_vision:
  options:
    min_priority: 5  # 只处理优先级≥5的元素
    max_elements_per_page: 20  # 每页最多20个元素
```

## 🔄 二次识别机制

### 触发条件
元素包含 `requires_expansion: true` 字段时,系统会:

1. **执行操作**: hover或click触发元素
2. **等待展开**: 0.5秒等待动画
3. **二次截图**: 截取展开后的页面
4. **LLM分析**: 识别展开内容中的元素
5. **记录关系**:
   ```
   ParentElement -[HAS_ACTION:expand]-> ExpandedElement -[ENTER]-> Page
   ```
6. **恢复状态**: 移开鼠标或关闭展开内容

### 适用元素类型
- `dropdown` - 下拉选择框
- `hover_menu` - 悬浮菜单
- `accordion` - 折叠面板

### 示例流程

```
用户中心(hover_menu)
    ↓ hover操作
【二次识别】截图分析悬浮框
    ↓ 识别到3个选项
个人信息(link) ─click→ 个人信息页
账号设置(link) ─click→ 设置页
退出登录(link) ─click→ 登录页
```

## 🚫 不支持的元素

以下元素类型**暂不支持**:

- ❌ **复选框** (`<input type="checkbox">`) - 不自动勾选
- ❌ **单选框** (`<input type="radio">`) - 不自动选择
- ❌ **文件上传** (`<input type="file">`) - 不上传文件
- ❌ **拖拽元素** - 不支持拖拽操作
- ❌ **Canvas/SVG交互** - 不识别图形内部元素
- ❌ **视频播放器控件** - 不操作播放/暂停按钮

## ✅ 输入框自动填充配置

输入框支持智能自动填充!配置文件: [input_values.json](../config/input_values.json)

### 匹配规则

系统根据输入框的**文本标签**或**placeholder**自动匹配输入值:

```json
{
  "global_rules": {
    "rules": [
      {
        "match_keywords": ["搜索", "search", "关键词"],
        "input_value": "测试搜索"
      },
      {
        "match_keywords": ["用户名", "username", "账号"],
        "input_value": "test_user"
      },
      {
        "match_keywords": ["密码", "password"],
        "input_value": "test123456"
      }
    ]
  },
  "platform_specific": {
    "mssp_platform": {
      "rules": [
        {
          "match_keywords": ["用户名"],
          "input_value": "admin"
        }
      ]
    }
  }
}
```

### 匹配优先级

1. **平台特定规则** - 覆盖全局规则
2. **全局规则** - 通用匹配
3. **类型默认值** - 根据input_type提供默认值

## 📝 LLM返回格式

```json
{
  "clickable_elements": [
    {
      "type": "hover_menu",
      "text": "用户中心",
      "selector_hint": ".user-dropdown",
      "description": "用户下拉菜单",
      "priority": 7,
      "requires_expansion": true
    },
    {
      "type": "product_name",
      "text": "Sauce Labs Backpack",
      "selector_hint": ".inventory_item_name",
      "description": "产品标题",
      "priority": 9,
      "requires_expansion": false
    },
    {
      "type": "icon_button",
      "text": "ICON_ONLY",
      "selector_hint": ".shopping_cart_link",
      "description": "购物车图标",
      "priority": 6,
      "requires_expansion": false
    },
    {
      "type": "input_field",
      "text": "搜索关键词",
      "selector_hint": "#search-input",
      "description": "搜索输入框",
      "priority": 7,
      "placeholder": "请输入关键词",
      "input_type": "text"
    }
  ],
  "text_content": ["页面描述文字"],
  "images": ["产品图片"]
}
```

## 🔧 扩展新元素类型

如需添加新的元素类型,需修改以下文件:

### 1. LLM提示词 ([llm_vision_analyzer_improved.py](utils/llm_vision_analyzer_improved.py))
```python
**元素类型**:
- new_type: 新类型描述
```

### 2. 选择器候选列表 ([llm_vision_analyzer_improved.py](utils/llm_vision_analyzer_improved.py))
```python
elif element_type == "new_type":
    selectors = [
        f".new-class:has-text('{text}')",
        f"[class*='new']:has-text('{text}')"
    ]
```

### 3. 操作逻辑 ([explorer_v3.py](core/explorer_v3.py))
```python
if element_type in ['new_type']:
    primary_action = 'hover'  # 或 'click'
```
