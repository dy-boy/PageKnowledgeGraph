# 🤖 LLM视觉分析使用指南

## 📖 功能概述

集成 **Qwen3-VL-Plus** 视觉大模型，智能识别页面可交互元素，特别是传统方法容易遗漏的：
- 📦 **产品名称** - 电商网站的产品标题，通常可点击查看详情
- 🍔 **菜单按钮** - 汉堡菜单、隐藏导航等
- 🎨 **图标按钮** - 购物车、用户头像等图标
- 📋 **卡片区域** - 整体可点击的卡片/面板

## 🎯 为什么需要LLM视觉分析？

### 传统方法的局限

**传统CSS选择器方法**:
```python
# 只能找到明确的链接和按钮
links = page.query_selector_all('a[href]')
buttons = page.query_selector_all('button')
```

❌ **遗漏的元素**:
- 产品名称 (可能只是`<div>`或`<h3>`标签)
- 图标按钮 (可能是`<span>`加图标字体)
- 伪按钮 (使用`<div>`实现的可点击区域)
- 隐藏菜单 (需要先点击才能看到)

### LLM视觉分析的优势

**视觉智能识别**:
```python
# LLM看到页面截图，识别所有可交互元素
elements = llm_vision.analyze_page(page, page_url)
```

✅ **识别能力**:
- 理解页面布局和设计模式
- 识别视觉上看起来可点击的元素
- 理解语义 (如"Sauce Labs Backpack"是产品名)
- 优先级排序 (重要元素优先探索)

## 🔧 配置说明

### 1. 配置文件 ([config/settings.yaml](config/settings.yaml))

```yaml
llm_vision:
  enabled: true                      # ✅ 启用视觉分析
  provider: "qwen_vl"

  qwen_vl:
    api_key: "sk-dc3c24db09fe4fd383c0a198dda84e0e"
    model_name: "qwen-vl-plus"       # qwen-vl-plus 或 qwen-vl-max
    base_url: "https://dashscope.aliyuncs.com/compatible-mode/v1"
    temperature: 0.3
    max_tokens: 2000
    timeout: 60

  options:
    enable_product_detection: true   # 启用产品名称检测
    enable_menu_detection: true      # 启用菜单检测
    min_priority: 5                  # 最低优先级阈值 (1-10)
    max_elements_per_page: 20        # 每页最多分析元素数
```

### 2. API密钥配置

**Qwen3-VL-Plus**:
- URL: `https://dashscope.aliyuncs.com/compatible-mode/v1`
- API Key: `sk-dc3c24db09fe4fd383c0a198dda84e0e`
- 模型: `qwen-vl-plus`

## 🚀 使用方法

### 方式1: 启用LLM (默认)

```bash
# 使用LLM视觉分析
python run_v2.py --platform sauce_demo --clear-db
```

**流程**:
1. 截取页面截图
2. 调用 Qwen3-VL-Plus API 分析
3. 返回可交互元素列表 (带优先级)
4. 按优先级探索元素

### 方式2: 禁用LLM (回退到传统方法)

```bash
# 不使用LLM,使用传统CSS选择器
python run_v2.py --platform sauce_demo --disable-llm
```

### 方式3: 混合模式

LLM失败时自动回退到传统方法:
```python
# explorer_v2.py 中已实现
try:
    result = await llm_vision.analyze_page(page, url)
except:
    result = await self._analyze_page_traditional(page, url)
```

## 📊 LLM返回的数据格式

### 输入: 页面截图

LLM接收页面截图的 base64 编码。

### 输出: 结构化JSON

```json
{
  "clickable_elements": [
    {
      "type": "product_name",
      "text": "Sauce Labs Backpack",
      "description": "产品名称,点击可查看详情",
      "priority": 9
    },
    {
      "type": "button",
      "text": "Add to cart",
      "description": "添加到购物车按钮",
      "priority": 8
    },
    {
      "type": "menu",
      "text": "Open Menu",
      "description": "打开主菜单",
      "priority": 7
    },
    {
      "type": "link",
      "text": "Twitter",
      "description": "社交媒体链接",
      "priority": 3
    }
  ],
  "text_content": [
    "carry.allTheThings() with the sleek...",
    "$29.99"
  ],
  "images": [
    "描述: 产品图片 - Sauce Labs Backpack"
  ]
}
```

### 元素类型 (type)

| 类型 | 说明 | 示例 |
|------|------|------|
| `product_name` | 产品名称 | "Sauce Labs Backpack" |
| `button` | 按钮 | "Add to cart", "Login" |
| `link` | 链接 | "About", "Contact" |
| `menu` | 菜单 | "Open Menu", "☰" |
| `icon_button` | 图标按钮 | "🛒", "👤" |
| `card` | 卡片区域 | 整个产品卡片 |

### 优先级 (priority)

| 优先级 | 说明 | 示例元素 |
|--------|------|----------|
| 9-10 | 极重要 | 登录按钮、主要CTA、产品名称 |
| 7-8 | 重要 | 购物车、导航菜单、添加按钮 |
| 5-6 | 中等 | 次要链接、筛选按钮 |
| 1-4 | 低优先级 | 页脚链接、社交媒体图标 |

系统只会探索 `priority >= min_priority` 的元素 (默认 ≥5)。

## 🎨 探索流程对比

### 传统方法

```
1. page.query_selector_all('a[href]')  // 找到20个链接
2. page.query_selector_all('button')   // 找到5个按钮
3. 逐个点击探索 (25个元素)

❌ 遗漏: 产品名称、图标按钮、菜单子项
```

### LLM视觉分析

```
1. 截取页面截图
2. LLM分析识别:
   - 6个产品名称 (priority: 9)    ← 传统方法遗漏!
   - 6个 Add to cart (priority: 8)
   - 1个菜单按钮 (priority: 7)
   - 10个普通链接 (priority: 5)
   - 5个页脚链接 (priority: 2)    ← 自动过滤!
3. 按优先级探索 (priority ≥5):
   - 先探索产品名称和重要按钮
   - 过滤低优先级元素

✅ 覆盖更全，效率更高!
```

## 🔍 实际效果示例

### SauceDemo网站

**传统方法识别**:
- 6个 "Add to cart" 按钮 ✓
- 导航链接 ✓
- 菜单按钮 ✓

❌ **遗漏**:
- 6个产品名称 ("Sauce Labs Backpack"等) - **可点击查看详情!**

**LLM视觉分析识别**:
- ✅ 6个产品名称 (priority: 9)
- ✅ 6个 "Add to cart" 按钮 (priority: 8)
- ✅ 菜单按钮 (priority: 7)
- ✅ 导航链接 (priority: 5-7)
- ⏭️ 页脚链接 (priority: 2-4, 被过滤)

## 🛠️ 调试和优化

### 查看LLM识别结果

日志中会显示:
```
🤖 使用LLM视觉分析页面...
   识别到 13 个可交互元素
   识别到 8 段文本内容
   识别到 6 张图片

🎯 开始探索 13 个交互元素...
  [1/13] product_name: Sauce Labs Backpack (优先级:9)
    ✓ 页面跳转: https://www.saucedemo.com/inventory-item.html?id=4
```

### 调整优先级阈值

如果探索元素太多:
```yaml
llm_vision:
  options:
    min_priority: 7  # 提高到7,只探索重要元素
```

如果想探索更多元素:
```yaml
llm_vision:
  options:
    min_priority: 3  # 降低到3,包含次要元素
```

### 调整元素数量限制

```yaml
llm_vision:
  options:
    max_elements_per_page: 10  # 每页最多10个元素
```

## 💰 成本估算

**Qwen3-VL-Plus** 定价 (参考):
- 输入: ~¥0.002/千tokens
- 输出: ~¥0.006/千tokens

每次分析:
- 输入: ~500-1000 tokens (图片 + 提示词)
- 输出: ~500 tokens (JSON结果)
- 费用: ~¥0.005/次

100个页面 ≈ ¥0.5

## 🎯 最佳实践

### 1. 根据网站类型选择策略

**电商网站** (推荐启用LLM):
```bash
python run_v2.py --platform sauce_demo
```
- 产品名称很重要,LLM能识别
- 购物流程需要点击产品详情

**表单/后台系统** (可以禁用LLM):
```bash
python run_v2.py --platform mssp_platform --disable-llm
```
- 表单按钮用传统方法已够用
- 节省API调用成本

### 2. 优先级配置建议

**快速探索** (只看重要元素):
```yaml
min_priority: 8
max_elements_per_page: 10
```

**深度探索** (覆盖所有可交互元素):
```yaml
min_priority: 3
max_elements_per_page: 30
```

**平衡模式** (推荐):
```yaml
min_priority: 5
max_elements_per_page: 20
```

### 3. 混合使用

```python
# 首页用LLM分析 (识别导航结构)
enable_llm_vision = True if depth == 0 else False
```

## ⚠️ 注意事项

1. **API限流**: Qwen3-VL-Plus可能有QPS限制，添加重试逻辑
2. **超时设置**: 图片较大时API可能较慢，设置合理超时 (60秒)
3. **回退机制**: LLM失败时自动回退到传统方法
4. **选择器匹配**: LLM只返回文本，需要再用 `find_element_selector()` 查找CSS选择器

## 📚 相关文件

- [utils/llm_vision_analyzer.py](utils/llm_vision_analyzer.py) - LLM视觉分析器
- [core/explorer_v2.py](core/explorer_v2.py) - 集成LLM的探索引擎
- [config/settings.yaml](config/settings.yaml) - 配置文件
- [run_v2.py](run_v2.py) - 主程序

## 🚀 快速开始

```bash
# 1. 安装依赖 (包含requests)
pip install -r requirements.txt

# 2. 配置API密钥 (已在settings.yaml中配置)

# 3. 运行测试
python run_v2.py --platform sauce_demo --clear-db

# 4. 查看结果
# 访问 http://localhost:7474/
```

---

**祝探索愉快! 🎉**
