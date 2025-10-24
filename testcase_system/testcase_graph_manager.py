"""
用例图谱管理器
负责用例图谱的创建、查询、维护

功能:
1. 创建/更新用例节点
2. 建立用例与页面交互图谱的映射
3. 记录执行结果
4. 查询相似用例

作者: Claude + 用户
版本: V1.0
日期: 2025-01-21
"""

from typing import Dict, List, Optional
from datetime import datetime
from loguru import logger


class TestCaseGraphManager:
    """
    用例图谱管理器

    负责用例图谱(TestCase图谱)的所有操作
    """

    def __init__(self, neo4j_client):
        """
        初始化用例图谱管理器

        Args:
            neo4j_client: Neo4j客户端
        """
        self.neo4j = neo4j_client

    def init_schema(self):
        """初始化用例图谱Schema(约束和索引)"""
        logger.info("🔧 初始化用例图谱Schema...")

        # 1. 创建唯一约束
        constraints = [
            "CREATE CONSTRAINT testcase_id_unique IF NOT EXISTS FOR (tc:TestCase) REQUIRE tc.case_id IS UNIQUE",
            "CREATE CONSTRAINT teststep_id_unique IF NOT EXISTS FOR (ts:TestStep) REQUIRE ts.step_id IS UNIQUE",
            "CREATE CONSTRAINT execution_id_unique IF NOT EXISTS FOR (er:ExecutionRecord) REQUIRE er.execution_id IS UNIQUE"
        ]

        for constraint in constraints:
            try:
                self.neo4j.execute_query(constraint)
            except Exception as e:
                logger.debug(f"约束可能已存在: {e}")

        # 2. 创建索引
        indexes = [
            "CREATE INDEX testcase_title_index IF NOT EXISTS FOR (tc:TestCase) ON (tc.title)",
            "CREATE INDEX teststep_desc_index IF NOT EXISTS FOR (ts:TestStep) ON (ts.description)",
            "CREATE INDEX execution_time_index IF NOT EXISTS FOR (er:ExecutionRecord) ON (er.executed_at)",
            "CREATE INDEX testcase_platform_index IF NOT EXISTS FOR (tc:TestCase) ON (tc.platform)",
            "CREATE INDEX testcase_status_index IF NOT EXISTS FOR (tc:TestCase) ON (tc.status)"
        ]

        for index in indexes:
            try:
                self.neo4j.execute_query(index)
            except Exception as e:
                logger.debug(f"索引可能已存在: {e}")

        logger.info("✅ Schema初始化完成")

    def create_testcase(
        self,
        case_id: str,
        title: str,
        description: str = "",
        category: str = "功能测试",
        priority: str = "中",
        platform: str = "",
        tags: List[str] = None
    ) -> bool:
        """
        创建测试用例节点

        Args:
            case_id: 用例ID(唯一)
            title: 用例标题
            description: 用例描述
            category: 用例分类
            priority: 优先级
            platform: 所属平台
            tags: 标签列表

        Returns:
            是否创建成功
        """
        try:
            query = """
            MERGE (tc:TestCase {case_id: $case_id})
            SET tc.title = $title,
                tc.description = $description,
                tc.category = $category,
                tc.priority = $priority,
                tc.platform = $platform,
                tc.created_at = datetime(),
                tc.updated_at = datetime(),
                tc.status = 'active',
                tc.success_rate = 0.0,
                tc.execution_count = 0,
                tc.tags = $tags
            RETURN tc.case_id as case_id
            """

            params = {
                "case_id": case_id,
                "title": title,
                "description": description,
                "category": category,
                "priority": priority,
                "platform": platform,
                "tags": tags or []
            }

            result = self.neo4j.execute_query(query, params)
            if result:
                logger.info(f"✓ 创建TestCase: {case_id}")
                return True
            return False

        except Exception as e:
            logger.error(f"创建TestCase失败: {e}")
            return False

    def create_teststep(
        self,
        step_id: str,
        case_id: str,
        sequence: int,
        description: str,
        action: str,
        target_element: str = None,
        element_type: str = None,
        target_page: str = None,
        input_value: str = None,
        expected_result: str = ""
    ) -> bool:
        """
        创建测试步骤节点并关联到用例

        Args:
            step_id: 步骤ID(唯一)
            case_id: 所属用例ID
            sequence: 步骤序号
            description: 步骤描述
            action: 操作类型
            target_element: 目标元素
            element_type: 元素类型
            target_page: 目标页面
            input_value: 输入值
            expected_result: 期望结果

        Returns:
            是否创建成功
        """
        try:
            query = """
            MERGE (ts:TestStep {step_id: $step_id})
            SET ts.sequence = $sequence,
                ts.description = $description,
                ts.action = $action,
                ts.target_element = $target_element,
                ts.element_type = $element_type,
                ts.target_page = $target_page,
                ts.input_value = $input_value,
                ts.expected_result = $expected_result

            WITH ts
            MATCH (tc:TestCase {case_id: $case_id})
            MERGE (tc)-[r:HAS_STEP {sequence: $sequence}]->(ts)

            RETURN ts.step_id as step_id
            """

            params = {
                "step_id": step_id,
                "case_id": case_id,
                "sequence": sequence,
                "description": description,
                "action": action,
                "target_element": target_element,
                "element_type": element_type,
                "target_page": target_page,
                "input_value": input_value,
                "expected_result": expected_result
            }

            result = self.neo4j.execute_query(query, params)
            if result:
                logger.debug(f"✓ 创建TestStep: {step_id}")
                return True
            return False

        except Exception as e:
            logger.error(f"创建TestStep失败: {e}")
            return False

    def link_step_to_next(self, step_id: str, next_step_id: str, sequence: int) -> bool:
        """建立步骤顺序关系"""
        try:
            query = """
            MATCH (ts1:TestStep {step_id: $step_id})
            MATCH (ts2:TestStep {step_id: $next_step_id})
            MERGE (ts1)-[r:NEXT_STEP {sequence: $sequence}]->(ts2)
            """

            self.neo4j.execute_query(query, {
                "step_id": step_id,
                "next_step_id": next_step_id,
                "sequence": sequence
            })
            return True

        except Exception as e:
            logger.error(f"建立步骤顺序关系失败: {e}")
            return False

    def map_step_to_element(
        self,
        step_id: str,
        element_id: str,
        confidence: float = 0.9,
        mapping_method: str = "auto"
    ) -> bool:
        """
        建立步骤到UIElement的映射关系

        Args:
            step_id: 测试步骤ID
            element_id: 页面交互图谱中的UIElement ID
            confidence: 映射置信度
            mapping_method: 映射方法 (llm/manual/auto)

        Returns:
            是否成功
        """
        try:
            query = """
            MATCH (ts:TestStep {step_id: $step_id})
            MATCH (e:UIElement {element_id: $element_id})
            MERGE (ts)-[r:MAPS_TO_ELEMENT]->(e)
            SET r.confidence = $confidence,
                r.mapping_method = $mapping_method,
                r.verified = false,
                r.created_at = datetime()
            """

            self.neo4j.execute_query(query, {
                "step_id": step_id,
                "element_id": element_id,
                "confidence": confidence,
                "mapping_method": mapping_method
            })

            logger.debug(f"✓ 建立映射: {step_id} -> {element_id}")
            return True

        except Exception as e:
            logger.error(f"建立映射关系失败: {e}")
            return False

    def record_execution(
        self,
        execution_id: str,
        case_id: str,
        result: str,
        duration: float = 0.0,
        executor: str = "系统",
        environment: str = "测试环境",
        error_message: str = None
    ) -> bool:
        """
        记录用例执行结果

        Args:
            execution_id: 执行ID
            case_id: 用例ID
            result: 执行结果 (passed/failed/skipped)
            duration: 执行耗时(秒)
            executor: 执行人
            environment: 执行环境
            error_message: 错误信息(如有)

        Returns:
            是否成功
        """
        try:
            query = """
            MERGE (er:ExecutionRecord {execution_id: $execution_id})
            SET er.case_id = $case_id,
                er.executed_at = datetime(),
                er.result = $result,
                er.duration = $duration,
                er.executor = $executor,
                er.environment = $environment,
                er.error_message = $error_message

            WITH er
            MATCH (tc:TestCase {case_id: $case_id})
            MERGE (tc)-[r:HAS_EXECUTION {is_latest: true}]->(er)

            // 更新用例的执行统计
            WITH tc
            MATCH (tc)-[:HAS_EXECUTION]->(allExec:ExecutionRecord)
            WITH tc,
                 count(allExec) as total_count,
                 sum(CASE WHEN allExec.result = 'passed' THEN 1 ELSE 0 END) as passed_count
            SET tc.execution_count = total_count,
                tc.success_rate = toFloat(passed_count) / toFloat(total_count),
                tc.updated_at = datetime()

            RETURN er.execution_id as execution_id
            """

            params = {
                "execution_id": execution_id,
                "case_id": case_id,
                "result": result,
                "duration": duration,
                "executor": executor,
                "environment": environment,
                "error_message": error_message
            }

            result = self.neo4j.execute_query(query, params)
            if result:
                logger.info(f"✓ 记录执行结果: {execution_id} - {result}")
                return True
            return False

        except Exception as e:
            logger.error(f"记录执行结果失败: {e}")
            return False

    def get_testcase_steps(self, case_id: str) -> List[Dict]:
        """获取用例的所有步骤"""
        query = """
        MATCH (tc:TestCase {case_id: $case_id})-[:HAS_STEP]->(ts:TestStep)
        RETURN ts.step_id as step_id,
               ts.sequence as sequence,
               ts.description as description,
               ts.action as action,
               ts.target_element as target_element
        ORDER BY ts.sequence
        """

        return self.neo4j.execute_query(query, {"case_id": case_id})

    def get_similar_testcases(self, case_id: str, limit: int = 5) -> List[Dict]:
        """查找相似用例"""
        query = """
        MATCH (tc1:TestCase {case_id: $case_id})-[:HAS_STEP]->(ts1:TestStep)
              -[:MAPS_TO_ELEMENT]->(e:UIElement)
              <-[:MAPS_TO_ELEMENT]-(ts2:TestStep)<-[:HAS_STEP]-(tc2:TestCase)
        WHERE tc1 <> tc2
        RETURN tc2.case_id as case_id,
               tc2.title as title,
               count(e) as common_elements,
               tc2.success_rate as success_rate
        ORDER BY common_elements DESC
        LIMIT $limit
        """

        return self.neo4j.execute_query(query, {"case_id": case_id, "limit": limit})

    def get_statistics(self) -> Dict:
        """获取用例图谱统计信息"""
        stats = {}

        queries = [
            ("total_testcases", "MATCH (tc:TestCase) RETURN count(tc) as count"),
            ("total_steps", "MATCH (ts:TestStep) RETURN count(ts) as count"),
            ("total_executions", "MATCH (er:ExecutionRecord) RETURN count(er) as count"),
            ("active_testcases", "MATCH (tc:TestCase {status: 'active'}) RETURN count(tc) as count")
        ]

        for key, query in queries:
            result = self.neo4j.execute_query(query)
            stats[key] = result[0]['count'] if result else 0

        return stats
