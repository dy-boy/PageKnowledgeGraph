"""
LLM视觉分析器 - 改进版
优化选择器查找和提示词
"""
import base64
import json
from typing import List, Dict, Any
from loguru import logger
import requests
from playwright.async_api import Page


class LLMVisionAnalyzer:
    """LLM视觉分析器 - 智能检测页面可交互元素"""

    def __init__(self, api_url: str, api_key: str, model: str = "qwen-vl-plus", page_zoom: float = 1.0):
        self.api_url = api_url
        self.api_key = api_key
        self.model = model
        self.page_zoom = page_zoom
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        })

    async def analyze_page(self, page: Page, page_url: str) -> Dict[str, List[Dict]]:
        """分析页面截图,识别可交互元素"""
        try:
            logger.info(f"🤖 LLM分析页面: {page_url}")

            # 1. 截取页面截图
            screenshot_base64 = await self._capture_screenshot(page)

            # 2. 调用LLM分析
            analysis_result = await self._call_llm_vision_api(
                screenshot_base64,
                page_url
            )

            return analysis_result

        except Exception as e:
            logger.error(f"LLM分析失败: {e}")
            import traceback
            traceback.print_exc()
            return {
                'clickable_elements': [],
                'text_content': [],
                'images': []
            }

    async def _capture_screenshot(self, page: Page) -> str:
        """截取页面截图并转换为base64 - 智能滚动加载全部内容"""
        try:
            # 步骤0: 设置页面缩放比例(使用配置值)
            if self.page_zoom != 1.0:
                await page.evaluate(f"document.body.style.zoom = '{self.page_zoom}'")
                await page.wait_for_timeout(200)  # 等待缩放生效
                logger.debug(f"📐 已设置截图缩放比例: {int(self.page_zoom * 100)}%")
            else:
                logger.debug("📐 使用默认截图缩放比例: 100%")

            # 步骤1: 滚动到页面底部,触发懒加载内容
            logger.debug("🔄 开始滚动页面加载完整内容...")

            # 获取初始页面高度
            previous_height = await page.evaluate("document.body.scrollHeight")

            # 分段滚动到底部,确保动态内容加载
            scroll_step = 800  # 每次滚动800px
            current_position = 0
            max_scrolls = 50   # 最多滚动50次防止无限循环
            scroll_count = 0

            while scroll_count < max_scrolls:
                # 滚动一段距离
                await page.evaluate(f"window.scrollBy(0, {scroll_step})")
                await page.wait_for_timeout(200)  # 等待内容加载

                current_position += scroll_step
                scroll_count += 1

                # 检查是否到达底部
                new_height = await page.evaluate("document.body.scrollHeight")
                current_scroll = await page.evaluate("window.pageYOffset + window.innerHeight")

                if current_scroll >= new_height - 100:  # 接近底部
                    # 等待可能的懒加载
                    await page.wait_for_timeout(500)
                    final_height = await page.evaluate("document.body.scrollHeight")

                    if final_height == new_height:  # 高度不再变化
                        logger.debug(f"✓ 页面已滚动到底部 (高度: {final_height}px, 滚动次数: {scroll_count})")
                        break

                    new_height = final_height

                previous_height = new_height

            # 步骤2: 滚动回顶部
            await page.evaluate("window.scrollTo(0, 0)")
            await page.wait_for_timeout(300)

            # 步骤3: 全页截图
            logger.debug("📸 开始全页截图...")
            screenshot_bytes = await page.screenshot(full_page=True)
            screenshot_base64 = base64.b64encode(screenshot_bytes).decode('utf-8')

            # 计算截图大小
            size_kb = len(screenshot_bytes) / 1024
            logger.debug(f"✓ 全页截图完成: {size_kb:.1f}KB")

            return screenshot_base64

        except Exception as e:
            logger.error(f"智能截图失败,使用简单模式: {e}")
            try:
                # 备用方案: 直接全页截图
                screenshot_bytes = await page.screenshot(full_page=True)
                screenshot_base64 = base64.b64encode(screenshot_bytes).decode('utf-8')
                logger.debug(f"✓ 简单全页截图完成")
                return screenshot_base64
            except Exception as e2:
                logger.error(f"截图完全失败: {e2}")
                raise

    async def _call_llm_vision_api(self, image_base64: str, page_url: str) -> Dict[str, List]:
        """调用Qwen3-VL-Plus API分析图片"""
        try:
            prompt = self._build_analysis_prompt()

            payload = {
                "model": self.model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{image_base64}"
                                }
                            },
                            {
                                "type": "text",
                                "text": prompt
                            }
                        ]
                    }
                ],
                "temperature": 0.3
            }

            logger.debug(f"📤 调用LLM API: {self.api_url}")

            response = self.session.post(
                f"{self.api_url}/chat/completions",
                json=payload,
                timeout=60
            )

            if response.status_code != 200:
                logger.error(f"API调用失败: {response.status_code}")
                logger.error(f"响应: {response.text}")
                return self._empty_result()

            result = response.json()
            content = result['choices'][0]['message']['content']

            # 打印token消耗信息
            usage = result.get('usage', {})
            if usage:
                prompt_tokens = usage.get('prompt_tokens', 0)
                completion_tokens = usage.get('completion_tokens', 0)
                total_tokens = usage.get('total_tokens', 0)
                logger.info(f"📊 Token消耗: Prompt={prompt_tokens}, Completion={completion_tokens}, Total={total_tokens}")

            logger.debug(f"📥 LLM响应: {content[:300]}...")

            parsed_result = self._parse_llm_response(content)
            return parsed_result

        except Exception as e:
            logger.error(f"API调用异常: {e}")
            import traceback
            traceback.print_exc()
            return self._empty_result()

    def _build_analysis_prompt(self) -> str:
        """构建分析提示词 - 改进版"""
        return """
你是一个专业的网页可交互元素分析专家。请仔细分析这个网页截图,识别所有可交互的元素。

**重要规则**:
1. **text字段必须是元素上显示的准确文字** - 不要编造描述性文字!
2. 如果是图标按钮没有文字,text字段填写 "ICON_ONLY"
3. 对于产品名称,必须精确复制页面上显示的完整文字
4. selector_hint提供元素的CSS选择器提示(class或id)

**元素类型**:
- product_name: 产品标题(通常可点击查看详情)
- button: 按钮(有明确文字)
- menu: 菜单按钮
- icon_button: 纯图标按钮(无文字或文字不明显)
- link: 链接
- dropdown: 下拉选择框(需要click展开)
- hover_menu: 悬浮菜单触发器(需要hover触发)
- tab: 标签页切换按钮
- card: 可点击的卡片
- accordion: 折叠面板(需要click展开)
- modal_trigger: 弹窗触发按钮
- input_field: 输入框(文本输入、搜索框等需要输入内容的字段)
- checkbox: 复选框(可多选,通常用于筛选)
- radio: 单选框(单选,通常用于筛选)

**示例页面分析**:

看到产品 "Sauce Labs Backpack" - 正确✅:
{
  "type": "product_name",
  "text": "Sauce Labs Backpack",
  "selector_hint": ".inventory_item_name",
  "priority": 9
}

看到按钮 "Add to cart" - 正确✅:
{
  "type": "button",
  "text": "Add to cart",
  "selector_hint": ".btn_inventory",
  "priority": 8
}

看到汉堡菜单图标(三条横线,无文字) - 正确✅:
{
  "type": "icon_button",
  "text": "ICON_ONLY",
  "selector_hint": "#react-burger-menu-btn",
  "description": "汉堡菜单图标",
  "priority": 7
}

看到购物车图标(无文字) - 正确✅:
{
  "type": "icon_button",
  "text": "ICON_ONLY",
  "selector_hint": ".shopping_cart_link",
  "description": "购物车图标",
  "priority": 6
}

看到下拉选择框 - 正确✅:
{
  "type": "dropdown",
  "text": "请选择城市",
  "selector_hint": ".city-select",
  "description": "城市下拉选择",
  "priority": 6,
  "requires_expansion": true
}

看到悬浮菜单触发器 - 正确✅:
{
  "type": "hover_menu",
  "text": "用户中心",
  "selector_hint": ".user-menu",
  "description": "需要hover触发的用户菜单",
  "priority": 7,
  "requires_expansion": true
}

看到标签页 - 正确✅:
{
  "type": "tab",
  "text": "全部订单",
  "selector_hint": ".tab-item",
  "priority": 6
}

看到输入框 - 正确✅:
{
  "type": "input_field",
  "text": "请输入搜索关键词",
  "selector_hint": "#search-input",
  "description": "搜索输入框",
  "priority": 7,
  "placeholder": "请输入关键词",
  "input_type": "text"
}

看到密码输入框 - 正确✅:
{
  "type": "input_field",
  "text": "密码",
  "selector_hint": "#password",
  "description": "密码输入框",
  "priority": 9,
  "input_type": "password"
}

看到复选框 - 正确✅:
{
  "type": "checkbox",
  "text": "包邮",
  "selector_hint": "#free-shipping",
  "description": "包邮筛选复选框",
  "priority": 6,
  "requires_user_choice": true
}

看到单选框 - 正确✅:
{
  "type": "radio",
  "text": "按价格排序",
  "selector_hint": "input[name='sort'][value='price']",
  "description": "价格排序单选框",
  "priority": 6,
  "requires_user_choice": true
}

错误示例❌:
- text: "Menu Icon" (错误! 图标无文字应填ICON_ONLY)
- text: "Product Title" (错误! 应该是页面上的准确文字)
- text: "Shopping Cart" (错误! 图标无文字应填ICON_ONLY)

返回JSON格式:
```json
{
  "clickable_elements": [
    {
      "type": "product_name",
      "text": "准确的产品名称",
      "selector_hint": ".product-class",
      "description": "简短描述",
      "priority": 9,
      "requires_expansion": false
    },
    {
      "type": "hover_menu",
      "text": "用户中心",
      "selector_hint": ".user-dropdown",
      "description": "悬浮菜单",
      "priority": 7,
      "requires_expansion": true
    }
  ],
  "text_content": ["页面上的文本段落"],
  "images": ["图片描述"]
}
```

**requires_expansion字段说明**:
- true: 需要hover或click后才能看到内部内容(dropdown/hover_menu/accordion)
- false: 直接可点击跳转的元素(button/link/product_name)

**requires_user_choice字段说明**:
- true: 需要等待用户手动选择的元素(checkbox/radio),系统会等待10秒
- false: 系统自动操作的元素(默认)

**优先级**:
- 10: 极重要(登录按钮)
- 8-9: 重要(产品名称、购物车)
- 5-7: 中等(次要链接)
- 1-4: 低优先级(页脚链接)

只返回JSON,不要其他文字。
"""

    def _parse_llm_response(self, content: str) -> Dict[str, List]:
        """解析LLM返回的JSON响应"""
        try:
            content = content.strip()

            if "```json" in content:
                start = content.find("```json") + 7
                end = content.find("```", start)
                content = content[start:end].strip()
            elif "```" in content:
                start = content.find("```") + 3
                end = content.find("```", start)
                content = content[start:end].strip()

            result = json.loads(content)

            if not isinstance(result, dict):
                logger.warning("LLM返回格式不正确")
                return self._empty_result()

            if 'clickable_elements' not in result:
                result['clickable_elements'] = []
            if 'text_content' not in result:
                result['text_content'] = []
            if 'images' not in result:
                result['images'] = []

            # 按优先级排序
            result['clickable_elements'].sort(
                key=lambda x: x.get('priority', 5),
                reverse=True
            )

            logger.info(f"✓ 识别到 {len(result['clickable_elements'])} 个可交互元素")

            # 打印识别结果摘要
            for elem in result['clickable_elements'][:5]:  # 只显示前5个
                logger.debug(f"  - {elem['type']}: \"{elem['text']}\" (优先级:{elem.get('priority', 5)})")

            return result

        except json.JSONDecodeError as e:
            logger.error(f"JSON解析失败: {e}")
            logger.error(f"原始内容: {content[:500]}")
            return self._empty_result()
        except Exception as e:
            logger.error(f"响应解析异常: {e}")
            return self._empty_result()

    def _empty_result(self) -> Dict[str, List]:
        """返回空结果"""
        return {
            'clickable_elements': [],
            'text_content': [],
            'images': []
        }

    async def find_element_selector(
        self,
        page: Page,
        element_text: str,
        element_type: str,
        selector_hint: str = None
    ) -> str:
        """
        根据LLM识别的元素信息,在页面中查找对应的CSS选择器

        Args:
            page: Playwright页面对象
            element_text: 元素文本
            element_type: 元素类型
            selector_hint: LLM提供的选择器提示

        Returns:
            CSS选择器
        """
        try:
            # 首先尝试selector_hint
            if selector_hint:
                try:
                    element = await page.query_selector(selector_hint)
                    if element and await element.is_visible():
                        logger.debug(f"✓ 使用selector_hint: {selector_hint}")
                        return selector_hint
                except:
                    pass

            # 处理图标元素 (无文字)
            if element_text == "ICON_ONLY" or not element_text:
                return await self._find_icon_selector(page, element_type, selector_hint)

            # 构建选择器候选列表
            selectors = self._build_selector_candidates(element_text, element_type)

            # 尝试每个选择器
            for selector in selectors:
                try:
                    element = await page.query_selector(selector)
                    if element:
                        is_visible = await element.is_visible()
                        if is_visible:
                            logger.debug(f"✓ 找到元素: {selector}")
                            return selector
                except:
                    continue

            # 所有选择器都失败,返回文本选择器
            logger.warning(f"未找到精确选择器: {element_text}")
            return f":has-text('{element_text}')"

        except Exception as e:
            logger.error(f"查找选择器失败: {e}")
            return f":has-text('{element_text}')"

    async def _find_icon_selector(
        self,
        page: Page,
        element_type: str,
        selector_hint: str = None
    ) -> str:
        """查找图标元素的选择器"""
        # 根据类型尝试常见的图标选择器
        icon_selectors = []

        if element_type == "menu" or "menu" in str(selector_hint).lower():
            icon_selectors = [
                "#react-burger-menu-btn",
                ".bm-burger-button",
                "button.menu-button",
                "[class*='menu']",
                "[id*='menu']"
            ]
        elif "cart" in str(selector_hint).lower():
            icon_selectors = [
                ".shopping_cart_link",
                "#shopping_cart_container",
                "[class*='cart']",
                "[href*='cart']"
            ]
        else:
            # 通用图标选择器
            icon_selectors = [
                "[role='button']",
                "button",
                "a[class*='icon']"
            ]

        # 如果有hint,优先尝试
        if selector_hint:
            icon_selectors.insert(0, selector_hint)

        for selector in icon_selectors:
            try:
                element = await page.query_selector(selector)
                if element and await element.is_visible():
                    logger.debug(f"✓ 找到图标: {selector}")
                    return selector
            except:
                continue

        logger.warning(f"未找到图标选择器,类型: {element_type}")
        return "button"  # 返回通用按钮选择器

    def _build_selector_candidates(self, text: str, element_type: str) -> List[str]:
        """构建选择器候选列表"""
        selectors = []

        if element_type == "product_name":
            selectors = [
                f"a.inventory_item_name:has-text('{text}')",
                f"a:has-text('{text}')",
                f".product-name:has-text('{text}')",
                f"h2:has-text('{text}')",
                f"h3:has-text('{text}')",
                f"[class*='product']:has-text('{text}')",
                f"[class*='item']:has-text('{text}')"
            ]
        elif element_type == "button":
            selectors = [
                f"button:has-text('{text}')",
                f"input[type='button']:has-text('{text}')",
                f"input[type='submit']:has-text('{text}')",
                f".btn:has-text('{text}')",
                f"[role='button']:has-text('{text}')"
            ]
        elif element_type == "link":
            selectors = [
                f"a:has-text('{text}')",
                f"[href]:has-text('{text}')"
            ]
        elif element_type == "menu":
            selectors = [
                f"button:has-text('{text}')",
                f"[role='button']:has-text('{text}')",
                f".menu:has-text('{text}')"
            ]
        elif element_type == "dropdown":
            selectors = [
                f"select:has-text('{text}')",
                f".dropdown:has-text('{text}')",
                f".select:has-text('{text}')",
                f"[class*='dropdown']:has-text('{text}')",
                f"[class*='select']:has-text('{text}')"
            ]
        elif element_type == "hover_menu":
            selectors = [
                f".dropdown:has-text('{text}')",
                f".menu-trigger:has-text('{text}')",
                f"[class*='dropdown']:has-text('{text}')",
                f"[class*='menu']:has-text('{text}')",
                f"a:has-text('{text}')",
                f"div:has-text('{text}')"
            ]
        elif element_type == "tab":
            selectors = [
                f".tab:has-text('{text}')",
                f"[role='tab']:has-text('{text}')",
                f".nav-item:has-text('{text}')",
                f"[class*='tab']:has-text('{text}')"
            ]
        elif element_type == "card":
            selectors = [
                f".card:has-text('{text}')",
                f"[class*='card']:has-text('{text}')",
                f"div:has-text('{text}')"
            ]
        elif element_type == "accordion":
            selectors = [
                f".accordion:has-text('{text}')",
                f"[class*='accordion']:has-text('{text}')",
                f"[class*='collapse']:has-text('{text}')"
            ]
        elif element_type == "modal_trigger":
            selectors = [
                f"button:has-text('{text}')",
                f"[data-toggle='modal']:has-text('{text}')",
                f"[class*='modal']:has-text('{text}')"
            ]
        elif element_type == "input_field":
            selectors = [
                f"input[type='text'][placeholder*='{text}']",
                f"input[type='search'][placeholder*='{text}']",
                f"input[type='password']",
                f"input[name*='search']",
                f"input[placeholder*='{text}']",
                f"textarea[placeholder*='{text}']",
                f"input[type='text']",
                f".input:has-text('{text}')",
                f"[class*='input']:has-text('{text}')"
            ]
        elif element_type == "checkbox":
            selectors = [
                f"input[type='checkbox'] + label:has-text('{text}')",
                f"label:has-text('{text}') input[type='checkbox']",
                f"input[type='checkbox'][value*='{text}']",
                f".checkbox:has-text('{text}')",
                f"[class*='checkbox']:has-text('{text}')"
            ]
        elif element_type == "radio":
            selectors = [
                f"input[type='radio'] + label:has-text('{text}')",
                f"label:has-text('{text}') input[type='radio']",
                f"input[type='radio'][value*='{text}']",
                f".radio:has-text('{text}')",
                f"[class*='radio']:has-text('{text}')"
            ]
        else:
            selectors = [
                f":has-text('{text}')"
            ]

        return selectors

    def close(self):
        """关闭会话"""
        if self.session:
            self.session.close()
