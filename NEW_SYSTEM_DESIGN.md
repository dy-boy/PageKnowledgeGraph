# 新一代页面知识图谱采集系统设计

## 🎯 设计目标

基于当前V3系统的经验教训，设计一个更加全面、健壮、智能的页面知识图谱采集系统，能够：
1. 采集完整的DOM元素信息
2. 处理动态内容变化
3. 支持混合操作模式
4. 实现智能页面去重
5. 提供丰富的关系映射

## 🏗️ 整体架构设计

### 1. 系统层次结构

```
┌───────────────────────────────���─────────────────────────────────────┐
│                          应用层 (Application Layer)                  │
├─────────────────────────────────────────────────────────────────────┤
│  • PageGraphBuilder      # 主构建器                                  │
│  • ManualIntervention    # 手动干预控制器                          │
│  • SessionManager        # 会话管理器                              │
│  • ReportGenerator       # 报告生成器                              │
├─────────────────────────────────────────────────────────────────────┤
│                          策略层 (Strategy Layer)                      │
├─────────────────────────────────────────────────────────────────────┤
│  • CollectionStrategy    # 采集策略 (BFS/DFS/混合)               │
│  • BacktrackingStrategy  # 回溯策略 (页面去重)                    │
│  • RelationshipStrategy   # 关系策略 (contains/action)              │
│  • RetryStrategy         # 重试策略 (超时/错误)                    │
├─────────────────────────────────────────────────────────────────────┤
│                          核心层 (Core Layer)                          │
├─────────────────────────────────────────────────────────────────────┤
│  • ElementCollector      # 元素采集器                              │
│  • DynamicMonitor       # 动态内容监控器                          │
│  • PageDeduplicator     # 页面去重器                              │
│  • RelationshipBuilder  # 关系构建器                              │
│  • IframeHandler        # Iframe处理器                            │
├─────────────────────────────────────────────────────────────────────┤
│                          基础层 (Infrastructure Layer)                │
├───────────────���─────────────────────────────────────────────────────┤
│  • PlaywrightWrapper    # Playwright封装                           │
│  • Neo4jClient         # Neo4j客户端                              │
│  • ConfigManager      # 配置管理器                              │
│  • Logger             # 日志系统                                │
└─────────────────────────────────────────────────────────────────────┘
```

### 2. 核心组件设计

#### 2.1 PageGraphBuilder (主构建器)

**职责**: 协调整个构建过程，管理各组件之间的交互

```python
class PageGraphBuilder:
    def __init__(self, config: dict):
        self.session_manager = SessionManager()
        self.element_collector = ElementCollector()
        self.dynamic_monitor = DynamicMonitor()
        self.page_deduplicator = PageDeduplicator()
        self.relationship_builder = RelationshipBuilder()
        self.iframe_handler = IframeHandler()
        self.manual_intervention = ManualIntervention()

    async def build_graph(self, url: str, strategy: str = "hybrid"):
        # 1. 初始化会话
        session = await self.session_manager.create_session(url)

        # 2. 初始页面采集
        await self._initial_collection(session)

        # 3. 动态内容监控
        await self.dynamic_monitor.start_monitoring(session)

        # 4. 根据策略进行采集
        if strategy == "static":
            await self._static_collection(session)
        elif strategy == "interactive":
            await self._interactive_collection(session)
        else:  # hybrid
            await self._hybrid_collection(session)

        # 5. 关系构建
        await self.relationship_builder.build_relationships(session)

        # 6. 关闭会话
        await self.session_manager.close_session(session)
```

#### 2.2 ElementCollector (元素采集器)

**职责**: 负责采集DOM元素信息

```python
class ElementCollector:
    def __init__(self):
        self.element_types = {
            'text': ['text', 'heading', 'paragraph', 'label'],
            'button': ['button', 'submit', 'reset'],
            'input': ['input', 'textarea', 'select'],
            'link': ['link', 'anchor', 'navigation'],
            'image': ['image', 'picture', 'icon'],
            'video': ['video', 'media'],
            'audio': ['audio', 'sound'],
            'iframe': ['iframe', 'frame'],
            'modal': ['modal', 'dialog', 'popup'],
            'dropdown': ['dropdown', 'select', 'menu'],
            'checkbox': ['checkbox', 'radio', 'toggle'],
            'form': ['form', 'fieldset'],
            'table': ['table', 'grid', 'list'],
            'other': ['container', 'div', 'section', 'other']
        }

    async def collect_all_elements(self, page: Page) -> List[Element]:
        """采集所有DOM元素"""
        elements = []

        # 获取页面HTML
        html = await page.content()

        # 解析DOM
        soup = BeautifulSoup(html, 'html.parser')

        # 采集所有元素
        for element in soup.find_all(True):
            element_info = self._extract_element_info(element)
            elements.append(element_info)

        return elements

    async def collect_interactive_elements(self, page: Page) -> List[Element]:
        """采集交互元素"""
        interactive_selectors = [
            'button', 'input', 'select', 'textarea', 'a',
            '[role="button"]', '[role="link"]', '[role="menuitem"]'
        ]

        elements = []
        for selector in interactive_selectors:
            elements.extend(await self._collect_by_selector(page, selector))

        return elements
```

#### 2.3 DynamicMonitor (动态内容监控器)

**职责**: 监控页面动态内容变化

```python
class DynamicMonitor:
    def __init__(self):
        self.mutation_observer_script = """
        (function() {
            const mutations = [];
            const observer = new MutationObserver(function(mutations_list) {
                mutations_list.forEach(function(mutation) {
                    mutations.push({
                        type: mutation.type,
                        target: mutation.target.localName,
                        addedNodes: mutation.addedNodes.length,
                        removedNodes: mutation.removedNodes.length,
                        timestamp: Date.now()
                    });
                });
            });

            observer.observe(document.body, {
                childList: true,
                subtree: true,
                attributes: true,
                characterData: true
            });

            window.getMutations = function() {
                const result = mutations.slice();
                mutations.length = 0;
                return result;
            };
        })();
        """

        self.intersection_observer_script = """
        (function() {
            const visible_elements = [];
            const observer = new IntersectionObserver(function(entries) {
                entries.forEach(function(entry) {
                    if (entry.isIntersecting) {
                        visible_elements.push(entry.target);
                    }
                });
            });

            window.observeVisibility = function(selector) {
                document.querySelectorAll(selector).forEach(el => {
                    observer.observe(el);
                });
            };

            window.getVisibleElements = function() {
                return visible_elements;
            };
        })();
        """

    async def start_monitoring(self, session: Session):
        """开始监控页面变化"""
        # 注入MutationObserver
        await session.page.evaluate(self.mutation_observer_script)

        # 注入IntersectionObserver
        await session.page.evaluate(self.intersection_observer_script)

        # 启动监控循环
        asyncio.create_task(self._monitoring_loop(session))

    async def _monitoring_loop(self, session: Session):
        """监控循环"""
        while session.active:
            try:
                # 获取Mutation数据
                mutations = await session.page.evaluate("getMutations()")

                # 获取可见元素
                visible_elements = await session.page.evaluate("getVisibleElements()")

                # 处理变化
                if mutations:
                    await self._handle_mutations(session, mutations)

                if visible_elements:
                    await self._handle_visible_elements(session, visible_elements)

                await asyncio.sleep(2)  # 每2秒检查一次

            except Exception as e:
                logger.error(f"监控循环错误: {e}")
                break
```

#### 2.4 PageDeduplicator (页面去重器)

**职责**: 实现页面去重和回溯算法

```python
class PageDeduplicator:
    def __init__(self):
        self.page_fingerprints = {}
        self.visited_urls = set()
        self.backtrack_stack = []

    async def calculate_fingerprint(self, page: Page) -> str:
        """计算页面指纹"""
        try:
            # 方法1: 基于标题和URL
            title = await page.title()
            url = page.url

            # 方法2: 基于关键内容
            body_text = await page.inner_text('body')

            # 方法3: 基于DOM结构
            dom_hash = await page.evaluate("""
                () => {
                    const elements = document.querySelectorAll('*');
                    return Array.from(elements).map(el => el.tagName).join(':');
                }
            """)

            # 生成综合指纹
            fingerprint = f"{title}:{hash(dom_hash)}:{len(body_text)}"
            return fingerprint

        except Exception as e:
            logger.error(f"计算页面指纹失败: {e}")
            return ""

    async def is_duplicate_page(self, page: Page) -> bool:
        """检查是否为重复页面"""
        fingerprint = await self.calculate_fingerprint(page)

        if fingerprint in self.page_fingerprints:
            logger.info(f"检测到重复页面: {page.url}")
            return True

        self.page_fingerprints[fingerprint] = page.url
        return False

    async def should_backtrack(self, page: Page) -> bool:
        """判断是否需要回溯"""
        # 检查是否为重复页面
        if await self.is_duplicate_page(page):
            return True

        # 检查是否达到最大深度
        if len(self.backtrack_stack) > 10:
            return True

        # 检查是否在死胡同
        links = await page.evalute("""
            () => {
                return Array.from(document.querySelectorAll('a')).map(a => a.href);
            }
        """)

        if len(links) == 0:
            return True

        return False

    async def backtrack(self) -> Optional[str]:
        """执行回溯"""
        if self.backtrack_stack:
            previous_url = self.backtrack_stack.pop()
            logger.info(f"回溯到: {previous_url}")
            return previous_url
        return None
```

#### 2.5 RelationshipBuilder (关系构建器)

**职责**: 构建页面元素之间的关系

```python
class RelationshipBuilder:
    def __init__(self):
        self.relationship_types = {
            'contains': 'page-contains',
            'click': 'button-click',
            'navigate': 'link-navigate',
            'input': 'input-value',
            'select': 'select-option',
            'form': 'form-submit',
            'modal': 'modal-open',
            'tab': 'tab-switch',
            'expand': 'expand-collapse',
            'hover': 'element-hover'
        }

    async def build_relationships(self, session: Session):
        """构建所有关系"""
        elements = session.elements

        # 构建包含关系
        await self._build_contains_relationships(session)

        # 构建交互关系
        await self._build_action_relationships(session)

        # 构建层级关系
        await self._build_hierarchy_relationships(session)

    async def _build_contains_relationships(self, session: Session):
        """构建页面-元素的包含关系"""
        page_node = {
            'id': f"page_{session.session_id}",
            'type': 'Page',
            'url': session.start_url,
            'title': await session.page.title()
        }

        for element in session.elements:
            relationship = {
                'from': page_node['id'],
                'to': element['id'],
                'type': self.relationship_types['contains'],
                'properties': {
                    'element_type': element['type'],
                    'element_text': element['text'][:100],
                    'element_position': element['position']
                }
            }

            await session.neo4j.create_relationship(
                relationship['from'],
                relationship['to'],
                relationship['type'],
                relationship['properties']
            )

    async def _build_action_relationships(self, session: Session):
        """构建交互操作关系"""
        actions = session.interactions

        for action in actions:
            # 根据操作类型构建关系
            if action['type'] == 'click':
                relationship_type = self.relationship_types['click']
            elif action['type'] == 'navigate':
                relationship_type = self.relationship_types['navigate']
            elif action['type'] == 'input':
                relationship_type = self.relationship_types['input']
            else:
                continue

            relationship = {
                'from': action['element_id'],
                'to': f"page_{session.current_page_id}",
                'type': relationship_type,
                'properties': {
                    'action_type': action['type'],
                    'target_url': action.get('target_url', ''),
                    'timestamp': action['timestamp']
                }
            }

            await session.neo4j.create_relationship(
                relationship['from'],
                relationship['to'],
                relationship['type'],
                relationship['properties']
            )
```

#### 2.6 IframeHandler (Iframe处理器)

**职责**: 处理iframe元素，将其视为弹窗式元素

```python
class IframeHandler:
    def __init__(self):
        self.iframe_counter = 0
        self.popup_relationships = []

    async def handle_iframes(self, page: Page) -> List[IframeInfo]:
        """处理所有iframe"""
        iframes = []

        # 获取所有iframe
        iframe_elements = await page.query_selector_all('iframe')

        for iframe_element in iframe_elements:
            iframe_info = await self._extract_iframe_info(iframe_element, page)
            iframes.append(iframe_info)

            # 处理iframe内容
            await self._process_iframe_content(iframe_info, page)

        return iframes

    async def _extract_iframe_info(self, iframe_element: ElementHandle, page: Page) -> IframeInfo:
        """提取iframe信息"""
        try:
            # 获取iframe属性
            src = await iframe_element.get_attribute('src')
            name = await iframe_element.get_attribute('name') or f"iframe_{self.iframe_counter}"

            # 获取iframe位置
            bbox = await iframe_element.bounding_box()

            iframe_info = {
                'id': f"iframe_{self.iframe_counter}",
                'src': src,
                'name': name,
                'position': bbox,
                'elements': [],
                'relationships': []
            }

            self.iframe_counter += 1
            return iframe_info

        except Exception as e:
            logger.error(f"提取iframe信息失败: {e}")
            return None

    async def _process_iframe_content(self, iframe_info: IframeInfo, page: Page):
        """处理iframe内容"""
        try:
            # 切换到iframe
            iframe_element = await page.query_selector(f"iframe[name='{iframe_info['name']}']")
            frame = await iframe_element.content_frame()

            # 采集iframe内的元素
            iframe_content = await frame.content()
            soup = BeautifulSoup(iframe_content, 'html.parser')

            # 采集元素
            for element in soup.find_all(True):
                element_info = self._extract_element_info(element)
                iframe_info['elements'].append(element_info)

            # 构建iframe与主页面的关系
            self._build_popup_relationship(iframe_info)

        except Exception as e:
            logger.error(f"处理iframe内容失败: {e}")

    def _build_popup_relationship(self, iframe_info: IframeInfo):
        """构建弹窗式关系"""
        relationship = {
            'from': f"page_{page_id}",
            'to': iframe_info['id'],
            'type': 'popup-open',
            'properties': {
                'popup_type': 'iframe',
                'popup_src': iframe_info['src'],
                'popup_name': iframe_info['name']
            }
        }

        self.popup_relationships.append(relationship)
```

#### 2.7 ManualIntervention (手动干预控制器)

**职责**: 处理需要人工干预的场景

```python
class ManualIntervention:
    def __init__(self):
        self.intervention_scenarios = {
            'captcha': '验证码场景',
            'login': '登录场景',
            'payment': '支付场景',
            'confirm': '确认对话框',
            'file_upload': '文件上传',
            'form_validation': '表单验证',
            'content_filter': '内容过滤',
            'age_confirmation': '年龄确认'
        }

        self.intervention_required = set()

    async def check_intervention_needed(self, page: Page) -> Optional[str]:
        """检查是否需要人工干预"""
        # 检查各种敏感场景
        scenarios = {
            'captcha': ['captcha', '验证码', '请输入验证码'],
            'login': ['login', '登录', 'signin', 'sign-in'],
            'payment': ['payment', '支付', '付款', 'checkout'],
            'confirm': ['confirm', '确认', 'proceed', 'continue'],
            'file_upload': ['upload', '上传', 'file'],
            'form_validation': ['required', '必填', 'validation'],
            'age_confirmation': ['age', '年龄', '18+', 'adult'],
            'content_filter': ['blocked', '屏蔽', 'restricted', '内容审核']
        }

        page_content = await page.content()

        for scenario, keywords in scenarios.items():
            if any(keyword in page_content.lower() for keyword in keywords):
                await self._request_intervention(scenario)
                return scenario

        return None

    async def _request_intervention(self, scenario: str):
        """请求人工干预"""
        logger.warning(f"需要人工干预: {self.intervention_scenarios.get(scenario, scenario)}")
        self.intervention_required.add(scenario)

        # 这里可以实现具体的干预逻辑
        # 例如：暂停采集、显示提示、等待用户操作等

        # 简单实现：等待一段时间
        await asyncio.sleep(30)  # 等待30秒让用户处理

    async def wait_for_user_input(self, page: Page, timeout: int = 60) -> bool:
        """等待用户输入"""
        try:
            # 等待页面变化
            await page.wait_for_function("""
                () => {
                    return document.querySelector('input:focus, textarea:focus, button:focus') !== null;
                }
            ""), timeout=timeout * 1000)

            return True

        except Exception as e:
            logger.error(f"等待用户输入超时: {e}")
            return False
```

## 🔧 关系模型设计

### 新的关系类型

```python
# 1. 包含关系 (CONTAINS)
# page-contains:text->text1
# page-contains:button->button1
# page-contains:image->image1

# 2. 交互关系 (ACTION)
# button-click:弹窗->弹窗1
# link-navigate:page1->page2
# input-value:输入框->值
# select-option:下拉框->选项

# 3. 层级关系 (HIERARCHY)
# parent-child:container->element
# sibling-sibling:element1->element2

# 4. 状态关系 (STATE)
# state-change:按钮->激活
# visibility-change:元素->显示
```

### 关系属性设计

```python
{
    "relationship_type": "page-contains",
    "from_id": "page_123",
    "to_id": "text_456",
    "properties": {
        "element_type": "text",
        "element_text": "登录页面",
        "element_position": {"x": 100, "y": 200},
        "element_size": {"width": 200, "height": 30},
        "element_visibility": "visible",
        "element_interactive": false,
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
    }
}
```

## 📋 配置设计

### 系统配置文件

```yaml
# config/new_system_config.yaml
system:
  name: "新一代页面知识图谱采集系统"
  version: "2.0.0"
  description: "基于Playwright和Neo4j的智能页面知识图谱采集系统"

playwright:
  headless: false
  timeout: 30000
  viewport: {"width": 1280, "height": 720}
  user_agent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

neo4j:
  uri: "bolt://localhost:7687"
  user: "neo4j"
  password: "password"
  database: "page_graphs"

collection:
  strategy: "hybrid"  # static, interactive, hybrid
  max_depth: 5
  max_pages: 100
  delay_between_actions: 2
  wait_for_load: "networkidle"

monitoring:
  mutation_observer: true
  intersection_observer: true
  monitoring_interval: 2
  max_mutations: 100

retry:
  max_attempts: 3
  base_delay: 1
  max_delay: 10
  backoff_factor: 2

intervention:
  enabled: true
  timeout: 60
  scenarios:
    captcha: true
    login: true
    payment: true
    confirm: true

output:
  format: "json"
  include_screenshots: true
  include_html: true
  include_console_logs: true
```

## 🚀 实施计划

### 阶段1: 基础架构搭建
1. 创建项目结构
2. 实现核心组件框架
3. 建立Playwright和Neo4j连接

### 阶段2: 元素采集实现
1. 实现ElementCollector
2. 实现DOM解析和元素提取
3. 实现元素分类和标记

### 阶段3: 动态监控实现
1. 实现MutationObserver
2. 实现IntersectionObserver
3. 实现变化处理机制

### 阶段4: 页面去重实现
1. 实现页面指纹算法
2. 实现回溯机制
3. 实现路径管理

### 阶段5: 关系构建实现
1. 实现新的关系模型
2. 实现关系类型管理
3. 实现关系属性管理

### 阶段6: 系统集成
1. 实现主构建器
2. 实现会话管理
3. 实现报告生成

### 阶段7: 测试和优化
1. 单元测试
2. 集成测试
3. 性能优化

## 🎯 关键特性

### 1. 智能采集
- 自动识别元素类型
- 智能处理动态内容
- 智能去重和回溯

### 2. 混合操作模式
- 自动化采集
- 手动干预支持
- 智能暂停和恢复

### 3. 完整的关系映射
- 页面-元素关系
- 元素-元素关系
- 操作-结果关系

### 4. 动态内容处理
- 实时监控变化
- 智能触发采集
- 自动重试机制

### 5. 可扩展架构
- 模块化设计
- 插件式扩展
- 配置化管理

这个新系统设计基于您提供的详细需求，解决了当前V3系统的所有痛点，提供了一个更加智能、健壮、可扩展的页面知识图谱采集解决方案。