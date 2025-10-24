"""
Neo4j客户端 V3 - 操作序列链路模型
支持完整的操作序列记录和链路验证
"""
from neo4j import GraphDatabase
from loguru import logger
from typing import Dict, List, Any, Optional
from datetime import datetime


class Neo4jClient:
    """Neo4j客户端 V3 - 操作序列模型"""

    def __init__(self, uri: str, user: str, password: str, database: str = "neo4j"):
        self.uri = uri
        self.user = user
        self.password = password
        self.database = database
        self.driver = None

    def connect(self) -> bool:
        """连接到Neo4j"""
        try:
            self.driver = GraphDatabase.driver(
                self.uri,
                auth=(self.user, self.password)
            )
            self.driver.verify_connectivity()
            logger.info(f"✓ Neo4j连接成功: {self.uri}")
            return True
        except Exception as e:
            logger.error(f"✗ Neo4j连接失败: {e}")
            return False

    def close(self):
        """关闭连接"""
        if self.driver:
            self.driver.close()
            logger.info("Neo4j连接已关闭")

    def clear_database(self):
        """清空数据库"""
        try:
            with self.driver.session(database=self.database) as session:
                session.run("MATCH (n) DETACH DELETE n")
            logger.info("✓ 数据库已清空")
        except Exception as e:
            logger.error(f"清空数据库失败: {e}")

    def execute_query(self, query: str, params: dict = None):
        """执行查询"""
        try:
            with self.driver.session(database=self.database) as session:
                result = session.run(query, params or {})
                return list(result)
        except Exception as e:
            logger.error(f"查询执行失败: {e}")
            return []

    # ========== 1. 页面节点操作 ==========

    def create_page(self, url: str, title: str, page_type: str = "normal", **props) -> bool:
        """创建或更新页面节点"""
        try:
            query = """
            MERGE (p:Page {url: $url})
            SET p.title = $title,
                p.page_type = $page_type,
                p.updated_at = datetime()
            """
            params = {"url": url, "title": title, "page_type": page_type}

            for key, value in props.items():
                params[key] = value
                query += f", p.{key} = ${key}"

            with self.driver.session(database=self.database) as session:
                session.run(query, params)

            logger.debug(f"✓ 页面: {title}")
            return True
        except Exception as e:
            logger.error(f"创建页面失败: {e}")
            return False

    # ========== 2. UI元素节点操作 (核心!) ==========

    def create_ui_element(
        self,
        element_id: str,
        element_type: str,
        text: str,
        selector: str,
        page_url: str,
        **props
    ) -> bool:
        """
        创建UI元素节点

        Args:
            element_id: 元素唯一ID (如: page_url#action#text)
            element_type: 元素类型 (button | link | icon_button | product_name | menu)
            text: 元素文本
            selector: CSS选择器
            page_url: 所属页面URL

        Returns:
            bool: 是否成功
        """
        try:
            query = """
            MERGE (e:UIElement {element_id: $element_id})
            SET e.element_type = $element_type,
                e.text = $text,
                e.selector = $selector,
                e.page_url = $page_url,
                e.updated_at = datetime()
            """
            params = {
                "element_id": element_id,
                "element_type": element_type,
                "text": text,
                "selector": selector,
                "page_url": page_url
            }

            # 添加额外属性
            for key, value in props.items():
                params[key] = value
                query += f", e.{key} = ${key}"

            with self.driver.session(database=self.database) as session:
                session.run(query, params)

            logger.debug(f"✓ UI元素: {text} ({element_type})")
            return True
        except Exception as e:
            logger.error(f"创建UI元素失败: {e}")
            return False

    # ========== 3. 操作序列关系 (核心!) ==========

    def link_with_action(
        self,
        from_type: str,     # "Page" 或 "UIElement"
        from_id: str,       # url 或 element_id
        to_type: str,       # "Page" 或 "UIElement"
        to_id: str,
        action: str,        # "hover" | "click" | "input" | "select"
        sequence: int,
        **props
    ) -> bool:
        """
        创建HAS_ACTION操作关系

        示例:
            # Page -> UIElement
            link_with_action("Page", "/inventory.html", "UIElement", "element_123", "click", 1)

            # UIElement -> UIElement (多步操作)
            link_with_action("UIElement", "menu_icon", "UIElement", "menu_item", "click", 2)
        """
        try:
            from_id_field = "url" if from_type == "Page" else "element_id"
            to_id_field = "url" if to_type == "Page" else "element_id"

            query = f"""
            MATCH (from:{from_type} {{{from_id_field}: $from_id}})
            MATCH (to:{to_type} {{{to_id_field}: $to_id}})
            MERGE (from)-[r:HAS_ACTION]->(to)
            SET r.action = $action,
                r.sequence = $sequence,
                r.timestamp = datetime()
            """

            params = {
                "from_id": from_id,
                "to_id": to_id,
                "action": action,
                "sequence": sequence
            }

            # 添加额外属性
            for key, value in props.items():
                params[key] = value
                query += f", r.{key} = ${key}"

            with self.driver.session(database=self.database) as session:
                session.run(query, params)

            logger.debug(f"✓ 操作序列: {from_type} -{action}[{sequence}]-> {to_type}")
            return True
        except Exception as e:
            logger.error(f"创建操作关系失败: {e}")
            logger.error(f"  From: {from_type} {from_id}")
            logger.error(f"  To: {to_type} {to_id}")
            return False

    def link_element_to_page(
        self,
        element_id: str,
        page_url: str,
        sequence: int
    ) -> bool:
        """
        创建ENTER关系 (元素进入页面)

        示例:
            link_element_to_page("button_login", "/inventory.html", 3)
        """
        try:
            query = """
            MATCH (e:UIElement {element_id: $element_id})
            MATCH (p:Page {url: $page_url})
            MERGE (e)-[r:ENTER]->(p)
            SET r.sequence = $sequence,
                r.timestamp = datetime()
            """

            params = {
                "element_id": element_id,
                "page_url": page_url,
                "sequence": sequence
            }

            with self.driver.session(database=self.database) as session:
                session.run(query, params)

            logger.debug(f"✓ 进入页面: {element_id} -[ENTER:{sequence}]-> {page_url}")
            return True
        except Exception as e:
            logger.error(f"创建ENTER关系失败: {e}")
            return False

    # ========== 4. 静态内容节点 ==========

    def add_text_content(
        self,
        page_url: str,
        content: str,
        selector: str,
        order: int = 0
    ) -> bool:
        """添加文本内容"""
        try:
            content_id = f"{page_url}#text#{hash(content) % 100000}"

            query = """
            MATCH (p:Page {url: $page_url})
            MERGE (t:TextContent {id: $content_id})
            SET t.content = $content,
                t.selector = $selector
            MERGE (p)-[r:CONTAINS_TEXT]->(t)
            SET r.order = $order
            """
            params = {
                "page_url": page_url,
                "content_id": content_id,
                "content": content,
                "selector": selector,
                "order": order
            }

            with self.driver.session(database=self.database) as session:
                session.run(query, params)

            return True
        except Exception as e:
            logger.error(f"添加文本内容失败: {e}")
            return False

    def add_image_content(
        self,
        page_url: str,
        image_url: str,
        alt: str = "",
        order: int = 0
    ) -> bool:
        """添加图片内容"""
        try:
            image_id = f"{page_url}#image#{hash(image_url) % 100000}"

            query = """
            MATCH (p:Page {url: $page_url})
            MERGE (img:ImageContent {id: $image_id})
            SET img.url = $image_url,
                img.alt = $alt
            MERGE (p)-[r:CONTAINS_IMAGE]->(img)
            SET r.order = $order
            """
            params = {
                "page_url": page_url,
                "image_id": image_id,
                "image_url": image_url,
                "alt": alt,
                "order": order
            }

            with self.driver.session(database=self.database) as session:
                session.run(query, params)

            return True
        except Exception as e:
            logger.error(f"添加图片内容失败: {e}")
            return False

    # ========== 5. 链路查询方法 ==========

    def get_path_between_pages(
        self,
        start_url: str,
        end_url: str,
        max_steps: int = 10
    ) -> List[Dict]:
        """
        查找从起始页面到目标页面的操作路径

        Returns:
            List of paths with steps and actions
        """
        query = f"""
        MATCH path = (p1:Page {{url: $start_url}})
          -[:HAS_ACTION|ENTER*1..{max_steps}]->
          (p2:Page {{url: $end_url}})
        RETURN
          [node in nodes(path) | {{
            type: labels(node)[0],
            title: COALESCE(node.title, node.text, node.element_id),
            url: node.url,
            element_type: node.element_type
          }}] as nodes,
          [rel in relationships(path) | {{
            type: type(rel),
            action: rel.action,
            sequence: rel.sequence
          }}] as relationships,
          length(path) as steps
        ORDER BY steps
        LIMIT 5
        """
        return self.execute_query(query, {"start_url": start_url, "end_url": end_url})

    def verify_action_sequence(
        self,
        actions: List[Dict[str, str]]
    ) -> bool:
        """
        验证操作序列是否存在

        Args:
            actions: [
                {"action": "hover", "element_text": "Menu"},
                {"action": "click", "element_text": "About"}
            ]

        Returns:
            bool: 链路是否存在
        """
        # 构建动态查询
        match_parts = ["(start:Page)"]
        where_parts = []

        for idx, action in enumerate(actions):
            match_parts.append(f"-[:HAS_ACTION {{action: '{action['action']}'}}]->")
            match_parts.append(f"(e{idx}:UIElement)")
            where_parts.append(f"e{idx}.text = '{action['element_text']}'")

        match_parts.append("-[:ENTER]->(end:Page)")

        query = " ".join(match_parts)
        if where_parts:
            query += " WHERE " + " AND ".join(where_parts)
        query += " RETURN count(*) as count"

        result = self.execute_query(query)
        return result[0]['count'] > 0 if result else False

    def get_all_paths_to_element(
        self,
        element_text: str,
        max_steps: int = 5
    ) -> List[Dict]:
        """
        查找所有到达某元素的操作路径
        """
        query = f"""
        MATCH path = (p:Page)
          -[:HAS_ACTION*1..{max_steps}]->
          (e:UIElement)
        WHERE e.text = $element_text
        RETURN path,
          length(path) as steps
        ORDER BY steps
        LIMIT 10
        """
        return self.execute_query(query, {"element_text": element_text})

    def get_statistics(self) -> Dict:
        """获取图谱统计信息"""
        stats = {}

        # 页面数
        result = self.execute_query("MATCH (p:Page) RETURN count(p) as count")
        stats['pages'] = result[0]['count'] if result else 0

        # UI元素数
        result = self.execute_query("MATCH (e:UIElement) RETURN count(e) as count")
        stats['ui_elements'] = result[0]['count'] if result else 0

        # 文本内容数
        result = self.execute_query("MATCH (t:TextContent) RETURN count(t) as count")
        stats['texts'] = result[0]['count'] if result else 0

        # 图片数
        result = self.execute_query("MATCH (img:ImageContent) RETURN count(img) as count")
        stats['images'] = result[0]['count'] if result else 0

        # HAS_ACTION关系数
        result = self.execute_query("MATCH ()-[r:HAS_ACTION]->() RETURN count(r) as count")
        stats['has_action_rels'] = result[0]['count'] if result else 0

        # ENTER关系数
        result = self.execute_query("MATCH ()-[r:ENTER]->() RETURN count(r) as count")
        stats['enter_rels'] = result[0]['count'] if result else 0

        return stats

    # ========== 6. 用例解析器专用查询方法 ==========

    def fuzzy_search_elements(
        self,
        text_pattern: str,
        element_type: Optional[str] = None,
        limit: int = 10
    ) -> List[Dict]:
        """
        模糊搜索UI元素

        Args:
            text_pattern: 文本模式(支持部分匹配)
            element_type: 元素类型过滤(可选)
            limit: 返回结果数量限制

        Returns:
            List[Dict]: 匹配的元素列表

        Example:
            fuzzy_search_elements("客户管理", element_type="button")
            # 可匹配: "客户管理系统", "客户管理平台", "进入客户管理"
        """
        try:
            where_clauses = [f"e.text CONTAINS '{text_pattern}'"]
            if element_type:
                where_clauses.append(f"e.element_type = '{element_type}'")

            query = f"""
            MATCH (e:UIElement)
            WHERE {' AND '.join(where_clauses)}
            RETURN e.element_id as element_id,
                   e.text as text,
                   e.element_type as element_type,
                   e.selector as selector,
                   e.page_url as page_url
            LIMIT {limit}
            """

            result = self.execute_query(query)
            logger.debug(f"模糊搜索元素 '{text_pattern}': 找到 {len(result)} 个结果")
            return result

        except Exception as e:
            logger.error(f"模糊搜索元素失败: {e}")
            return []

    def fuzzy_search_pages(
        self,
        title_pattern: str,
        limit: int = 10
    ) -> List[Dict]:
        """
        模糊搜索页面(按标题)

        Args:
            title_pattern: 页面标题模式
            limit: 返回结果数量限制

        Returns:
            List[Dict]: 匹配的页面列表

        Example:
            fuzzy_search_pages("客户管理")
            # 可匹配: "客户管理系统", "客户管理页面", "MSSP-客户管理"
        """
        try:
            query = f"""
            MATCH (p:Page)
            WHERE p.title CONTAINS $title_pattern
            RETURN p.url as url,
                   p.title as title,
                   p.page_type as page_type
            LIMIT {limit}
            """

            result = self.execute_query(query, {"title_pattern": title_pattern})
            logger.debug(f"模糊搜索页面 '{title_pattern}': 找到 {len(result)} 个结果")
            return result

        except Exception as e:
            logger.error(f"模糊搜索页面失败: {e}")
            return []

    def search_elements_by_type(
        self,
        element_type: str,
        page_url: Optional[str] = None,
        limit: int = 20
    ) -> List[Dict]:
        """
        按类型搜索UI元素

        Args:
            element_type: 元素类型(button, link, input_field等)
            page_url: 页面URL过滤(可选)
            limit: 返回结果数量限制

        Returns:
            List[Dict]: 匹配的元素列表
        """
        try:
            where_clauses = [f"e.element_type = '{element_type}'"]
            if page_url:
                where_clauses.append(f"e.page_url = '{page_url}'")

            query = f"""
            MATCH (e:UIElement)
            WHERE {' AND '.join(where_clauses)}
            RETURN e.element_id as element_id,
                   e.text as text,
                   e.element_type as element_type,
                   e.selector as selector,
                   e.page_url as page_url
            LIMIT {limit}
            """

            result = self.execute_query(query)
            logger.debug(f"按类型搜索元素 '{element_type}': 找到 {len(result)} 个结果")
            return result

        except Exception as e:
            logger.error(f"按类型搜索元素失败: {e}")
            return []

    def verify_step_sequence(
        self,
        steps: List[Dict[str, str]],
        start_page_title: Optional[str] = None
    ) -> Dict:
        """
        验证用例步骤序列是否在图谱中连通

        Args:
            steps: 步骤列表
                [
                    {"action": "click", "element_text": "客户管理", "element_type": "link"},
                    {"action": "hover", "element_text": "客户服务", "element_type": "menu"},
                    {"action": "click", "element_text": "审核策略", "element_type": "button"}
                ]
            start_page_title: 起始页面标题(可选)

        Returns:
            {
                "connected": True/False,
                "matched_path": [...],  # 匹配的路径
                "missing_steps": [],     # 缺失的步骤
                "confidence": 0.95       # 置信度
            }
        """
        try:
            if not steps:
                return {"connected": False, "error": "步骤列表为空"}

            # 构建Cypher查询
            match_parts = []
            where_parts = []

            # 起始节点
            if start_page_title:
                match_parts.append(f"(start:Page)")
                where_parts.append(f"start.title CONTAINS '{start_page_title}'")
            else:
                match_parts.append(f"(start:Page)")

            # 构建步骤序列
            for idx, step in enumerate(steps):
                action = step.get('action', 'click')
                element_text = step.get('element_text', '')
                element_type = step.get('element_type')

                # 添加HAS_ACTION关系
                match_parts.append(f"-[a{idx}:HAS_ACTION]->(e{idx}:UIElement)")

                # 添加条件
                text_condition = f"e{idx}.text CONTAINS '{element_text}'"
                where_parts.append(text_condition)

                if element_type:
                    where_parts.append(f"e{idx}.element_type = '{element_type}'")

                where_parts.append(f"a{idx}.action = '{action}'")

            # 构建完整查询
            match_clause = " ".join(match_parts)
            where_clause = " AND ".join(where_parts) if where_parts else "1=1"

            query = f"""
            MATCH path = {match_clause}
            WHERE {where_clause}
            RETURN path,
                   [node in nodes(path) | {{
                       type: labels(node)[0],
                       title: COALESCE(node.title, node.text),
                       element_type: node.element_type
                   }}] as nodes,
                   length(path) as path_length
            LIMIT 5
            """

            logger.debug(f"验证步骤序列查询:\n{query}")
            result = self.execute_query(query)

            if result:
                return {
                    "connected": True,
                    "matched_paths": result,
                    "path_count": len(result),
                    "confidence": 1.0 if len(result) > 0 else 0.0
                }
            else:
                # 尝试部分匹配
                partial_match = self._verify_partial_sequence(steps, start_page_title)
                return {
                    "connected": False,
                    "partial_match": partial_match,
                    "confidence": partial_match.get('confidence', 0.0)
                }

        except Exception as e:
            logger.error(f"验证步骤序列失败: {e}")
            import traceback
            traceback.print_exc()
            return {
                "connected": False,
                "error": str(e),
                "confidence": 0.0
            }

    def _verify_partial_sequence(
        self,
        steps: List[Dict[str, str]],
        start_page_title: Optional[str] = None
    ) -> Dict:
        """
        验证部分步骤序列(用于降级处理)

        尝试验证前N个步骤是否连通,计算最大连通子序列
        """
        try:
            max_matched = 0
            matched_steps = []

            # 从完整序列开始,逐步减少步骤数
            for n in range(len(steps), 0, -1):
                partial_steps = steps[:n]
                result = self.verify_step_sequence(partial_steps, start_page_title)

                if result.get('connected'):
                    max_matched = n
                    matched_steps = partial_steps
                    break

            if max_matched > 0:
                confidence = max_matched / len(steps)
                missing_steps = steps[max_matched:]

                return {
                    "matched_count": max_matched,
                    "total_count": len(steps),
                    "confidence": confidence,
                    "matched_steps": matched_steps,
                    "missing_steps": missing_steps
                }
            else:
                return {
                    "matched_count": 0,
                    "total_count": len(steps),
                    "confidence": 0.0,
                    "missing_steps": steps
                }

        except Exception as e:
            logger.error(f"部分序列验证失败: {e}")
            return {
                "matched_count": 0,
                "total_count": len(steps),
                "confidence": 0.0,
                "error": str(e)
            }

    def find_alternative_paths(
        self,
        start_element_text: str,
        end_element_text: str,
        max_depth: int = 5
    ) -> List[Dict]:
        """
        查找两个元素之间的所有可能路径

        Args:
            start_element_text: 起始元素文本
            end_element_text: 目标元素文本
            max_depth: 最大搜索深度

        Returns:
            List[Dict]: 所有可能的路径
        """
        try:
            query = f"""
            MATCH path = (e1:UIElement)-[:HAS_ACTION|ENTER*1..{max_depth}]->(e2:UIElement)
            WHERE e1.text CONTAINS $start_text
              AND e2.text CONTAINS $end_text
            RETURN path,
                   [node in nodes(path) | {{
                       type: labels(node)[0],
                       text: COALESCE(node.title, node.text),
                       element_type: node.element_type
                   }}] as nodes,
                   [rel in relationships(path) | {{
                       type: type(rel),
                       action: rel.action
                   }}] as relationships,
                   length(path) as path_length
            ORDER BY path_length
            LIMIT 10
            """

            result = self.execute_query(query, {
                "start_text": start_element_text,
                "end_text": end_element_text
            })

            logger.debug(f"查找路径 '{start_element_text}' -> '{end_element_text}': 找到 {len(result)} 条路径")
            return result

        except Exception as e:
            logger.error(f"查找路径失败: {e}")
            return []

    def get_all_elements_on_page(
        self,
        page_url: str,
        element_type: Optional[str] = None
    ) -> List[Dict]:
        """
        获取指定页面的所有UI元素

        Args:
            page_url: 页面URL
            element_type: 元素类型过滤(可选)

        Returns:
            List[Dict]: 元素列表
        """
        try:
            where_clauses = [f"e.page_url = '{page_url}'"]
            if element_type:
                where_clauses.append(f"e.element_type = '{element_type}'")

            query = f"""
            MATCH (e:UIElement)
            WHERE {' AND '.join(where_clauses)}
            RETURN e.element_id as element_id,
                   e.text as text,
                   e.element_type as element_type,
                   e.selector as selector
            ORDER BY e.element_type, e.text
            """

            result = self.execute_query(query)
            logger.debug(f"获取页面元素 {page_url}: 找到 {len(result)} 个元素")
            return result

        except Exception as e:
            logger.error(f"获取页面元素失败: {e}")
            return []

    # ========== 7. 增强的链路验证方法 ==========

    def verify_complete_path(
        self,
        start_page: str,
        end_page: str,
        steps: List[Dict[str, str]]
    ) -> Dict:
        """
        验证完整的用例路径(从起始页面到目标页面)

        Args:
            start_page: 起始页面标题
            end_page: 目标页面标题
            steps: 中间操作步骤

        Returns:
            {
                "path_exists": True/False,
                "complete_path": [...],
                "step_by_step_validation": [...],
                "confidence": 0.95,
                "suggestions": [...]
            }

        Example:
            verify_complete_path(
                start_page="首页",
                end_page="审核策略页面",
                steps=[
                    {"action": "click", "element_text": "客户管理"},
                    {"action": "hover", "element_text": "客户服务"},
                    {"action": "click", "element_text": "审核策略"}
                ]
            )
        """
        try:
            logger.info(f"🔍 验证完整路径: {start_page} → {end_page}")

            result = {
                "path_exists": False,
                "complete_path": None,
                "step_by_step_validation": [],
                "confidence": 0.0,
                "suggestions": []
            }

            # 1. 验证起始页面是否存在
            start_exists = self.fuzzy_search_pages(start_page, limit=1)
            if not start_exists:
                result['suggestions'].append(f"起始页面'{start_page}'在图谱中不存在")
                return result

            # 2. 验证目标页面是否存在
            end_exists = self.fuzzy_search_pages(end_page, limit=1)
            if not end_exists:
                result['suggestions'].append(f"目标页面'{end_page}'在图谱中不存在")
                return result

            # 3. 逐步验证每个操作
            current_confidence = 0.0
            for idx, step in enumerate(steps):
                element_text = step.get('element_text', '')
                action = step.get('action', 'click')
                element_type = step.get('element_type')

                # 查找元素是否存在
                elements = self.fuzzy_search_elements(
                    element_text,
                    element_type=element_type,
                    limit=1
                )

                step_result = {
                    "step_index": idx + 1,
                    "element": element_text,
                    "action": action,
                    "found": len(elements) > 0,
                    "matched_element": elements[0] if elements else None
                }

                if step_result['found']:
                    current_confidence += (1.0 / len(steps))

                result['step_by_step_validation'].append(step_result)

            # 4. 验证完整序列连通性
            sequence_validation = self.verify_step_sequence(steps, start_page)

            if sequence_validation.get('connected'):
                result['path_exists'] = True
                result['complete_path'] = sequence_validation.get('matched_paths', [])
                result['confidence'] = 1.0
                logger.info(f"✓ 路径验证成功,置信度=1.0")
            else:
                result['confidence'] = current_confidence
                partial = sequence_validation.get('partial_match', {})
                if partial.get('matched_count', 0) > 0:
                    result['suggestions'].append(
                        f"部分路径匹配: {partial['matched_count']}/{partial['total_count']} 步骤"
                    )
                    result['suggestions'].append(
                        f"建议检查缺失的步骤: {partial.get('missing_steps', [])}"
                    )
                else:
                    result['suggestions'].append("未找到任何匹配的操作序列")

            return result

        except Exception as e:
            logger.error(f"验证完整路径失败: {e}")
            return {
                "path_exists": False,
                "error": str(e),
                "confidence": 0.0
            }

    def get_shortest_path_between_elements(
        self,
        start_element_text: str,
        end_element_text: str,
        max_depth: int = 5
    ) -> Dict:
        """
        查找两个元素之间的最短路径

        Args:
            start_element_text: 起始元素文本
            end_element_text: 目标元素文本
            max_depth: 最大搜索深度

        Returns:
            {
                "shortest_path": [...],
                "path_length": 3,
                "operations": ["click", "hover", "click"],
                "exists": True
            }
        """
        try:
            query = f"""
            MATCH path = shortestPath(
                (e1:UIElement)-[:HAS_ACTION|ENTER*1..{max_depth}]->(e2:UIElement)
            )
            WHERE e1.text CONTAINS $start_text
              AND e2.text CONTAINS $end_text
            RETURN path,
                   [rel in relationships(path) | rel.action] as operations,
                   length(path) as path_length
            LIMIT 1
            """

            result = self.execute_query(query, {
                "start_text": start_element_text,
                "end_text": end_element_text
            })

            if result:
                return {
                    "exists": True,
                    "shortest_path": result[0].get('path'),
                    "path_length": result[0].get('path_length', 0),
                    "operations": result[0].get('operations', [])
                }
            else:
                return {
                    "exists": False,
                    "shortest_path": None,
                    "path_length": 0,
                    "operations": []
                }

        except Exception as e:
            logger.error(f"查找最短路径失败: {e}")
            return {"exists": False, "error": str(e)}

    def analyze_path_coverage(self, testcase_steps: List[Dict]) -> Dict:
        """
        分析测试用例的路径覆盖情况

        Args:
            testcase_steps: 测试用例步骤列表

        Returns:
            {
                "total_steps": 5,
                "covered_steps": 4,
                "coverage_rate": 0.8,
                "uncovered_steps": [...]
            }
        """
        try:
            total_steps = len(testcase_steps)
            covered_count = 0
            uncovered_steps = []

            for idx, step in enumerate(testcase_steps):
                element_text = step.get('element_text', '')
                element_type = step.get('element_type')

                # 检查元素是否在图谱中
                elements = self.fuzzy_search_elements(
                    element_text,
                    element_type=element_type,
                    limit=1
                )

                if elements:
                    covered_count += 1
                else:
                    uncovered_steps.append({
                        "step_index": idx + 1,
                        "element": element_text,
                        "type": element_type,
                        "action": step.get('action')
                    })

            coverage_rate = covered_count / total_steps if total_steps > 0 else 0.0

            return {
                "total_steps": total_steps,
                "covered_steps": covered_count,
                "uncovered_steps": uncovered_steps,
                "coverage_rate": coverage_rate,
                "is_fully_covered": coverage_rate == 1.0
            }

        except Exception as e:
            logger.error(f"分析路径覆盖失败: {e}")
            return {
                "total_steps": len(testcase_steps),
                "covered_steps": 0,
                "coverage_rate": 0.0,
                "error": str(e)
            }

    def get_element_reachability(self, element_text: str, from_page: str = None) -> Dict:
        """
        分析元素的可达性(从哪些页面可以到达该元素)

        Args:
            element_text: 元素文本
            from_page: 起始页面(可选)

        Returns:
            {
                "element": "客户管理",
                "reachable": True,
                "reachable_from": ["首页", "系统设置页"],
                "shortest_path_length": 2
            }
        """
        try:
            if from_page:
                # 从指定页面查找到达路径
                query = """
                MATCH path = shortestPath(
                    (p:Page)-[:HAS_ACTION|ENTER*1..10]->(e:UIElement)
                )
                WHERE p.title CONTAINS $page_title
                  AND e.text CONTAINS $element_text
                RETURN length(path) as path_length
                LIMIT 1
                """
                result = self.execute_query(query, {
                    "page_title": from_page,
                    "element_text": element_text
                })

                return {
                    "element": element_text,
                    "from_page": from_page,
                    "reachable": len(result) > 0,
                    "shortest_path_length": result[0]['path_length'] if result else None
                }
            else:
                # 查找所有可到达该元素的页面
                query = """
                MATCH path = (p:Page)-[:HAS_ACTION|ENTER*1..5]->(e:UIElement)
                WHERE e.text CONTAINS $element_text
                RETURN DISTINCT p.title as page_title,
                       length(path) as path_length
                ORDER BY path_length
                LIMIT 10
                """
                result = self.execute_query(query, {"element_text": element_text})

                return {
                    "element": element_text,
                    "reachable": len(result) > 0,
                    "reachable_from": [r['page_title'] for r in result],
                    "shortest_path_length": result[0]['path_length'] if result else None
                }

        except Exception as e:
            logger.error(f"分析元素可达性失败: {e}")
            return {
                "element": element_text,
                "reachable": False,
                "error": str(e)
            }

    # ============================================================================
    # Section 8: 向量检索功能 (Vector Search - Graph RAG)
    # ============================================================================

    def create_vector_index(self, index_name: str = "element_embeddings", dimension: int = 2048):
        """
        为UIElement创建向量索引

        Args:
            index_name: 索引名称
            dimension: 向量维度（千问text-embedding-v3为2048维）

        Note:
            需要Neo4j 5.11+版本支持向量索引
        """
        try:
            with self.driver.session(database=self.database) as session:
                # 检查索引是否已存在
                check_query = "SHOW INDEXES YIELD name WHERE name = $index_name RETURN name"
                result = session.run(check_query, {"index_name": index_name}).data()

                if result:
                    logger.info(f"ℹ 向量索引 '{index_name}' 已存在，跳过创建")
                    return

                # 创建向量索引
                create_query = f"""
                CREATE VECTOR INDEX {index_name} IF NOT EXISTS
                FOR (e:UIElement)
                ON e.embedding
                OPTIONS {{
                    indexConfig: {{
                        `vector.dimensions`: {dimension},
                        `vector.similarity_function`: 'cosine'
                    }}
                }}
                """
                session.run(create_query)
                logger.info(f"✓ 向量索引 '{index_name}' 创建成功 ({dimension}维)")

        except Exception as e:
            logger.error(f"创建向量索引失败: {e}")
            raise

    def add_embeddings_to_elements(self, element_embeddings: List[Dict[str, Any]]):
        """
        批量为UIElement添加向量嵌入

        Args:
            element_embeddings: 包含element_id和embedding的字典列表
                格式: [
                    {"element_id": "uuid", "embedding": [0.1, 0.2, ...]},
                    ...
                ]
        """
        try:
            with self.driver.session(database=self.database) as session:
                query = """
                UNWIND $batch AS item
                MATCH (e:UIElement {element_id: item.element_id})
                SET e.embedding = item.embedding,
                    e.embedding_updated_at = datetime()
                RETURN e.element_id, e.text
                """
                result = session.run(query, {"batch": element_embeddings}).data()

                logger.info(f"✓ 已为 {len(result)} 个元素添加向量嵌入")
                return len(result)

        except Exception as e:
            logger.error(f"添加向量嵌入失败: {e}")
            return 0

    def get_elements_without_embeddings(self, limit: int = 100) -> List[Dict]:
        """
        获取尚未向量化的UIElement

        Args:
            limit: 最多返回多少个元素

        Returns:
            元素列表，包含element_id, text, element_type等信息
        """
        try:
            with self.driver.session(database=self.database) as session:
                query = """
                MATCH (e:UIElement)
                WHERE e.embedding IS NULL
                RETURN e.element_id AS element_id,
                       e.text AS text,
                       e.element_type AS element_type,
                       e.selector AS selector
                LIMIT $limit
                """
                result = session.run(query, {"limit": limit}).data()
                logger.debug(f"找到 {len(result)} 个未向量化的元素")
                return result

        except Exception as e:
            logger.error(f"查询未向量化元素失败: {e}")
            return []

    def vector_search_elements(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        element_type: Optional[str] = None,
        min_score: float = 0.0
    ) -> List[Dict]:
        """
        基于向量相似度搜索UI元素

        Args:
            query_embedding: 查询文本的向量嵌入
            top_k: 返回top-k个最相似的元素
            element_type: 可选的元素类型过滤
            min_score: 最低相似度分数阈值

        Returns:
            相似元素列表，按相似度降序排列
            格式: [
                {
                    "element_id": "uuid",
                    "text": "元素文本",
                    "element_type": "button",
                    "score": 0.95,
                    "page_title": "所在页面",
                    ...
                }
            ]
        """
        try:
            with self.driver.session(database=self.database) as session:
                # 构建基础查询
                if element_type:
                    filter_clause = "WHERE e.element_type = $element_type AND score >= $min_score"
                else:
                    filter_clause = "WHERE score >= $min_score"

                query = f"""
                CALL db.index.vector.queryNodes('element_embeddings', $top_k, $query_vector)
                YIELD node AS e, score
                {filter_clause}
                OPTIONAL MATCH (p:Page)-[:HAS_ACTION]->(e)
                RETURN e.element_id AS element_id,
                       e.text AS text,
                       e.element_type AS element_type,
                       e.selector AS selector,
                       e.aria_label AS aria_label,
                       e.placeholder AS placeholder,
                       score,
                       collect(DISTINCT p.title) AS pages
                ORDER BY score DESC
                """

                params = {
                    "query_vector": query_embedding,
                    "top_k": top_k,
                    "min_score": min_score
                }

                if element_type:
                    params["element_type"] = element_type

                result = session.run(query, params).data()

                logger.debug(f"向量检索返回 {len(result)} 个相似元素 (Top-{top_k})")
                return result

        except Exception as e:
            logger.error(f"向量检索失败: {e}")
            return []

    def hybrid_search_elements(
        self,
        query_text: str,
        query_embedding: List[float],
        top_k: int = 5,
        element_type: Optional[str] = None,
        vector_weight: float = 0.7
    ) -> List[Dict]:
        """
        混合检索: 向量检索 + 文本模糊匹配

        Args:
            query_text: 查询文本
            query_embedding: 查询向量
            top_k: 返回结果数量
            element_type: 元素类型过滤
            vector_weight: 向量检索的权重 (0-1)，文本匹配权重为 1-vector_weight

        Returns:
            混合排序后的元素列表
        """
        try:
            # 1. 向量检索
            vector_results = self.vector_search_elements(
                query_embedding=query_embedding,
                top_k=top_k * 2,  # 召回更多候选
                element_type=element_type,
                min_score=0.0
            )

            # 2. 文本模糊匹配
            fuzzy_results = self.fuzzy_search_elements(
                text_pattern=query_text,
                element_type=element_type,
                limit=top_k * 2
            )

            # 3. 合并和重新排序
            # 为向量结果创建字典
            element_scores = {}
            for item in vector_results:
                eid = item['element_id']
                element_scores[eid] = {
                    **item,
                    'vector_score': item['score'],
                    'text_score': 0.0
                }

            # 添加文本匹配分数 (基于文本相似度的简单启发式)
            for item in fuzzy_results:
                eid = item['element_id']
                # 计算文本匹配分数 (完全匹配=1.0, 包含=0.5)
                text = item['text'].lower()
                query_lower = query_text.lower()

                if text == query_lower:
                    text_score = 1.0
                elif query_lower in text:
                    text_score = 0.7
                elif any(word in text for word in query_lower.split()):
                    text_score = 0.4
                else:
                    text_score = 0.1

                if eid in element_scores:
                    element_scores[eid]['text_score'] = text_score
                else:
                    element_scores[eid] = {
                        **item,
                        'vector_score': 0.0,
                        'text_score': text_score
                    }

            # 4. 计算混合分数
            for eid, item in element_scores.items():
                item['hybrid_score'] = (
                    vector_weight * item['vector_score'] +
                    (1 - vector_weight) * item['text_score']
                )

            # 5. 排序并返回Top-K
            sorted_results = sorted(
                element_scores.values(),
                key=lambda x: x['hybrid_score'],
                reverse=True
            )[:top_k]

            logger.info(f"✓ 混合检索返回 {len(sorted_results)} 个元素 (向量权重: {vector_weight:.2f})")
            return sorted_results

        except Exception as e:
            logger.error(f"混合检索失败: {e}")
            # 降级到模糊匹配
            return self.fuzzy_search_elements(query_text, element_type, top_k)

    def get_vector_statistics(self) -> Dict:
        """
        获取向量化统计信息

        Returns:
            统计信息字典
        """
        try:
            with self.driver.session(database=self.database) as session:
                query = """
                MATCH (e:UIElement)
                RETURN
                    count(e) AS total_elements,
                    count(e.embedding) AS vectorized_elements,
                    count(e) - count(e.embedding) AS unvectorized_elements
                """
                result = session.run(query).single()

                stats = {
                    "total_elements": result["total_elements"],
                    "vectorized_elements": result["vectorized_elements"],
                    "unvectorized_elements": result["unvectorized_elements"],
                    "vectorization_rate": (
                        result["vectorized_elements"] / result["total_elements"]
                        if result["total_elements"] > 0 else 0.0
                    )
                }

                logger.debug(
                    f"向量化进度: {stats['vectorized_elements']}/{stats['total_elements']} "
                    f"({stats['vectorization_rate'] * 100:.1f}%)"
                )
                return stats

        except Exception as e:
            logger.error(f"获取向量统计失败: {e}")
            return {}
