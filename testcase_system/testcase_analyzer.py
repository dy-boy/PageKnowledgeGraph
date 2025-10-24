"""
测试用例分析系统 - 完整模块
整合了用例解析、验证、LLM调用等所有功能

功能:
1. 用例解析 - 将自然语言用例转换为结构化数据
2. 链路验证 - 验证用例在图谱中是否可执行
3. LLM增强 - 使用大模型进行语义理解
4. 混合匹配 - 图谱查询 + LLM精排

作者: Claude + 用户
版本: V1.0
日期: 2025-01-21
"""

import re
import json
import requests
from typing import Dict, List, Optional, Tuple
from loguru import logger


# ========== 1. LLM客户端 ==========

class LLMClient:
    """
    LLM客户端 - 用于文本理解和实体提取
    支持Qwen和GLM模型
    """

    def __init__(
        self,
        api_url: str,
        api_key: str,
        model: str = "qwen-plus",
        temperature: float = 0.1,
        max_tokens: int = 2000
    ):
        self.api_url = api_url
        self.api_key = api_key
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        })

    def chat(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """
        调用LLM进行对话

        Args:
            prompt: 用户提示词
            system_prompt: 系统提示词(可选)

        Returns:
            LLM返回的文本
        """
        try:
            messages = []

            if system_prompt:
                messages.append({
                    "role": "system",
                    "content": system_prompt
                })

            messages.append({
                "role": "user",
                "content": prompt
            })

            payload = {
                "model": self.model,
                "messages": messages,
                "temperature": self.temperature,
                "max_tokens": self.max_tokens
            }

            logger.debug(f"🤖 调用LLM: {self.model}")

            response = self.session.post(
                self.api_url + "/chat/completions",
                json=payload,
                timeout=60
            )

            if response.status_code != 200:
                logger.error(f"LLM API错误: {response.status_code}")
                logger.error(f"响应: {response.text}")
                return ""

            result = response.json()

            # 提取响应文本
            if 'choices' in result and len(result['choices']) > 0:
                content = result['choices'][0]['message']['content']

                # 打印Token消耗
                usage = result.get('usage', {})
                if usage:
                    prompt_tokens = usage.get('prompt_tokens', 0)
                    completion_tokens = usage.get('completion_tokens', 0)
                    total_tokens = usage.get('total_tokens', 0)
                    logger.info(
                        f"📊 Token消耗: Prompt={prompt_tokens}, "
                        f"Completion={completion_tokens}, Total={total_tokens}"
                    )

                return content
            else:
                logger.error("LLM返回格式错误")
                return ""

        except requests.exceptions.Timeout:
            logger.error("LLM API超时")
            return ""
        except Exception as e:
            logger.error(f"LLM调用失败: {e}")
            import traceback
            traceback.print_exc()
            return ""

    def close(self):
        """关闭会话"""
        if self.session:
            self.session.close()


# ========== 2. Prompt模板管理器 ==========

class PromptTemplates:
    """
    Prompt模板管理器
    集中管理所有用例解析相关的Prompt
    """

    # 系统角色定义
    SYSTEM_ROLE = """你是专业的测试用例分析专家，擅长：
1. 从自然语言用例中提取结构化信息
2. 识别页面、元素、操作类型、输入值
3. 理解测试步骤的业务逻辑和操作顺序

请始终以JSON格式返回结果，确保格式正确。"""

    # 用例解析Prompt模板
    TESTCASE_PARSING_PROMPT = """
请从以下测试用例中提取关键信息:

【用例内容】
{testcase_text}

【提取要求】
1. 提取用例标题、前置条件、测试步骤、期望结果
2. 每个测试步骤需要识别:
   - 操作类型 (click/hover/fill/check/select)
   - 目标元素名称
   - 元素类型 (button/link/input_field/checkbox/menu/dropdown等)
   - 目标页面 (如果步骤涉及页面跳转)
   - 输入值 (如果是fill操作)
3. 一个步骤描述可能包含多个子操作,请全部识别

【输出格式】
请以JSON格式输出(不要包含任何其他文字):
{{
  "title": "用例标题",
  "preconditions": ["前置条件1", "前置条件2"],
  "steps": [
    {{
      "sequence": 1,
      "description": "步骤原始描述",
      "actions": [
        {{
          "action": "click",
          "target_element": "元素名称",
          "element_type": "button",
          "target_page": "目标页面(可选)",
          "input_value": "输入值(仅fill操作)"
        }}
      ]
    }}
  ],
  "expected_results": ["期望结果1", "期望结果2"]
}}

【操作类型说明】
- click: 点击、选择、进入、打开
- hover: 悬浮、鼠标悬停、移动到
- fill: 输入、填写、填充、录入
- check: 勾选、选中、标记
- select: 下拉选择、切换

【元素类型说明】
- button: 按钮
- link: 链接
- input_field: 输入框
- checkbox: 复选框
- radio: 单选框
- menu: 菜单
- dropdown: 下拉框
- tab: 标签页
- card: 卡片
- icon_button: 图标按钮

【示例】
步骤描述: "进入客户管理页面，点击客户A的名称"
解析结果:
{{
  "sequence": 1,
  "description": "进入客户管理页面，点击客户A的名称",
  "actions": [
    {{
      "action": "click",
      "target_element": "客户管理",
      "element_type": "menu",
      "target_page": "客户管理页面",
      "input_value": null
    }},
    {{
      "action": "click",
      "target_element": "客户A",
      "element_type": "link",
      "target_page": "客户A详情页面",
      "input_value": null
    }}
  ]
}}
"""

    # 元素匹配Prompt (用于从候选列表中选择最佳匹配)
    ELEMENT_MATCHING_PROMPT = """
请从以下候选元素中，选择与目标描述最匹配的元素。

【目标描述】
{target_description}

【候选元素列表】
{candidates}

【选择标准】
1. 文本相似度 (完全匹配 > 包含关系 > 语义相似)
2. 元素类型匹配度
3. 上下文相关性

【输出格式】
请以JSON格式返回:
{{
  "selected_element_id": "元素ID",
  "confidence": 0.95,
  "reason": "选择理由"
}}

如果没有合适的匹配,返回:
{{
  "selected_element_id": null,
  "confidence": 0.0,
  "reason": "未找到匹配元素"
}}
"""

    # 实体标准化Prompt
    ENTITY_NORMALIZATION_PROMPT = """
请将以下用例中的实体名称标准化，使其与系统中的标准命名一致。

【用例实体】
{entity_name}

【标准命名规则】
{naming_rules}

【已知标准名称列表】
{standard_names}

【输出格式】
{{
  "original": "原始名称",
  "normalized": "标准名称",
  "confidence": 0.9
}}
"""

    @classmethod
    def format_testcase_parsing_prompt(cls, testcase_text: str) -> str:
        """格式化用例解析Prompt"""
        return cls.TESTCASE_PARSING_PROMPT.format(
            testcase_text=testcase_text
        )

    @classmethod
    def format_element_matching_prompt(
        cls,
        target_description: str,
        candidates: List[Dict]
    ) -> str:
        """格式化元素匹配Prompt"""
        # 格式化候选列表
        candidates_text = ""
        for idx, cand in enumerate(candidates):
            candidates_text += f"\n{idx + 1}. ID: {cand.get('element_id')}\n"
            candidates_text += f"   文本: {cand.get('text')}\n"
            candidates_text += f"   类型: {cand.get('element_type')}\n"
            candidates_text += f"   页面: {cand.get('page_url')}\n"

        return cls.ELEMENT_MATCHING_PROMPT.format(
            target_description=target_description,
            candidates=candidates_text
        )


# ========== 3. 测试用例解析器 ==========

class TestCaseParser:
    """
    测试用例解析器

    功能:
    1. 解析结构化用例文本
    2. 提取关键实体
    3. 验证用例可执行性
    """

    def __init__(
        self,
        neo4j_client,
        llm_client: Optional[LLMClient] = None,
        embedding_client=None,
        enable_llm: bool = True,
        enable_vector_search: bool = True
    ):
        """
        初始化用例解析器

        Args:
            neo4j_client: Neo4j客户端(用于图谱查询)
            llm_client: LLM客户端(用于智能解析)
            embedding_client: Embedding客户端(用于向量检索)
            enable_llm: 是否启用LLM增强
            enable_vector_search: 是否启用向量检索
        """
        self.neo4j = neo4j_client
        self.llm = llm_client
        self.embedding = embedding_client
        self.enable_llm = enable_llm and llm_client is not None
        self.enable_vector_search = enable_vector_search and embedding_client is not None

        # 操作关键词映射 (规则匹配用)
        self.action_keywords = {
            'click': ['点击', '选择', '进入', '打开', '展开'],
            'hover': ['悬浮', '鼠标悬停', '移动到', 'hover'],
            'fill': ['输入', '填写', '填充', '录入', '设置为'],
            'check': ['勾选', '选中', '选择', '标记'],
            'select': ['下拉选择', '选择', '切换']
        }

    def parse_testcase(self, testcase_text: str) -> Dict:
        """
        解析用例文本

        Args:
            testcase_text: 用例文本 (包含标题、前置、步骤、期望结果)

        Returns:
            解析后的结构化数据
        """
        logger.info("📝 开始解析用例...")

        # 优先使用LLM解析
        if self.enable_llm and self.llm:
            return self._parse_with_llm(testcase_text)
        else:
            # 降级使用规则匹配
            return self._parse_with_rules(testcase_text)

    def _parse_with_llm(self, testcase_text: str) -> Dict:
        """使用LLM进行智能解析"""
        logger.info("🤖 使用LLM进行智能解析...")

        # 使用Prompt模板
        prompt = PromptTemplates.format_testcase_parsing_prompt(testcase_text)
        system_prompt = PromptTemplates.SYSTEM_ROLE

        try:
            # 调用LLM
            response = self.llm.chat(prompt, system_prompt)

            # 提取JSON
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                result = json.loads(json_match.group(0))
                logger.info(
                    f"✓ LLM解析完成: 标题={result.get('title')}, "
                    f"步骤数={len(result.get('steps', []))}"
                )
                return result
            else:
                logger.warning("LLM返回格式不正确,降级使用规则匹配")
                return self._parse_with_rules(testcase_text)

        except Exception as e:
            logger.error(f"LLM解析失败: {e}")
            logger.warning("降级使用规则匹配")
            return self._parse_with_rules(testcase_text)

    def _parse_with_rules(self, testcase_text: str) -> Dict:
        """使用规则匹配解析用例 (降级方案)"""
        logger.info("使用规则匹配解析用例")

        result = {
            "title": "",
            "preconditions": [],
            "steps": [],
            "expected_results": []
        }

        lines = testcase_text.strip().split('\n')
        current_section = None

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # 识别章节
            if line.startswith('用例标题') or line.startswith('标题'):
                result['title'] = line.split('：')[-1].split(':')[-1].strip()
            elif line == '前置' or line == '前置条件':
                current_section = 'preconditions'
            elif line == '步骤' or line == '测试步骤':
                current_section = 'steps'
            elif line == '期望结果' or line == '预期结果':
                current_section = 'expected_results'
            # 解析内容
            elif line[0].isdigit() and '.' in line[:3]:
                content = re.sub(r'^\d+\.\s*', '', line)

                if current_section == 'preconditions':
                    result['preconditions'].append(content)
                elif current_section == 'steps':
                    step = self._parse_step_with_rules(len(result['steps']) + 1, content)
                    result['steps'].append(step)
                elif current_section == 'expected_results':
                    result['expected_results'].append(content)

        logger.info(f"✓ 解析完成: 标题={result['title']}, 步骤数={len(result['steps'])}")
        return result

    def _parse_step_with_rules(self, sequence: int, step_text: str) -> Dict:
        """使用规则解析单个步骤"""
        step = {
            "sequence": sequence,
            "description": step_text,
            "actions": []
        }

        # 分割多个子操作
        sub_actions = re.split(r'[，,、]', step_text)

        for sub_action in sub_actions:
            sub_action = sub_action.strip()
            if not sub_action:
                continue

            action_info = self._extract_action_info(sub_action)
            if action_info:
                step['actions'].append(action_info)

        return step

    def _extract_action_info(self, action_text: str) -> Optional[Dict]:
        """从操作文本中提取结构化信息"""
        action_info = {
            "action": "click",
            "target_element": None,
            "element_type": None,
            "target_page": None,
            "input_value": None
        }

        # 识别操作类型
        for action, keywords in self.action_keywords.items():
            for keyword in keywords:
                if keyword in action_text:
                    action_info['action'] = action
                    break

        # 提取目标信息
        if action_info['action'] == 'fill':
            match = re.search(r'[:：为=](.+?)(?:[，,、]|$)', action_text)
            if match:
                action_info['input_value'] = match.group(1).strip()

            match = re.search(r'(\w+)[:：为=]', action_text)
            if match:
                action_info['target_element'] = match.group(1).strip()
                action_info['element_type'] = 'input_field'

        elif '进入' in action_text or '打开' in action_text:
            match = re.search(r'进入(.+?)页面|打开(.+?)页面', action_text)
            if match:
                page_name = match.group(1) or match.group(2)
                action_info['target_page'] = page_name.strip() + '页面'

        else:
            for action_type, keywords in self.action_keywords.items():
                for keyword in keywords:
                    if keyword in action_text:
                        parts = action_text.split(keyword)
                        if len(parts) > 1:
                            element_text = parts[1].strip()
                            element_text = re.sub(r'的名称|的链接|按钮|图标', '', element_text)
                            action_info['target_element'] = element_text
                            break

        if not action_info['target_element'] and not action_info['target_page']:
            return None

        return action_info

    def verify_testcase(self, parsed_testcase: Dict) -> Dict:
        """
        验证用例是否可执行

        使用混合方案:
        1. 图谱模糊查询 - 快速召回候选
        2. LLM精确匹配 - 从候选中选择最佳(可选)
        3. 路径连通性验证 - 验证操作序列

        Returns:
            {
                "executable": True/False,
                "confidence": 0.95,
                "verification_details": [...],
                "missing_steps": [],
                "suggestions": []
            }
        """
        logger.info("🔍 验证用例可执行性...")

        verification_result = {
            "executable": False,
            "confidence": 0.0,
            "verification_details": [],
            "missing_steps": [],
            "suggestions": []
        }

        # 提取起始页面
        start_page_title = None
        if parsed_testcase.get('preconditions'):
            for precond in parsed_testcase['preconditions']:
                if '进入' in precond:
                    match = re.search(r'进入(.+?)平台|进入(.+?)系统|进入(.+?)页面', precond)
                    if match:
                        start_page_title = match.group(1) or match.group(2) or match.group(3)

        # 验证每个步骤
        total_confidence = 0.0
        step_count = 0

        for step in parsed_testcase.get('steps', []):
            step_sequence = step['sequence']
            step_actions = step.get('actions', [])

            if not step_actions:
                logger.warning(f"步骤{step_sequence}没有可执行操作")
                continue

            # 验证步骤
            step_verification = self._verify_step_actions(
                step_actions,
                start_page_title
            )

            verification_result['verification_details'].append({
                "step_sequence": step_sequence,
                "description": step['description'],
                "matched": step_verification['matched'],
                "confidence": step_verification['confidence'],
                "matched_elements": step_verification.get('matched_elements', []),
                "issues": step_verification.get('issues', [])
            })

            total_confidence += step_verification['confidence']
            step_count += 1

            if not step_verification['matched']:
                verification_result['missing_steps'].append({
                    "sequence": step_sequence,
                    "description": step['description'],
                    "reason": step_verification.get('reason', '未知')
                })

        # 计算总体置信度
        if step_count > 0:
            verification_result['confidence'] = total_confidence / step_count
            verification_result['executable'] = verification_result['confidence'] >= 0.8

        # 生成建议
        if not verification_result['executable']:
            verification_result['suggestions'] = self._generate_suggestions(
                verification_result['verification_details']
            )

        logger.info(
            f"✓ 验证完成: 可执行={verification_result['executable']}, "
            f"置信度={verification_result['confidence']:.2f}"
        )
        return verification_result

    def _verify_step_actions(
        self,
        actions: List[Dict],
        start_page_title: Optional[str] = None
    ) -> Dict:
        """
        验证步骤中的操作序列

        使用混合检索策略:
        1. 向量检索召回Top-K候选 (优先)
        2. 模糊匹配作为后备方案
        3. 图谱验证连通性
        """
        # 准备步骤序列
        steps_for_verification = []

        for action in actions:
            if action.get('target_element'):
                # 如果启用向量检索，先尝试向量召回
                if self.enable_vector_search and self.embedding:
                    element_candidates = self._vector_search_element(
                        query_text=action['target_element'],
                        element_type=action.get('element_type'),
                        top_k=5
                    )

                    # 如果向量检索返回高质量结果，使用第一个
                    if element_candidates and element_candidates[0].get('hybrid_score', 0) > 0.7:
                        best_match = element_candidates[0]
                        logger.debug(
                            f"✓ 向量检索找到元素: '{action['target_element']}' → '{best_match['text']}' "
                            f"(分数: {best_match['hybrid_score']:.2f})"
                        )
                        steps_for_verification.append({
                            "action": action['action'],
                            "element_text": best_match['text'],  # 使用向量检索匹配的精确文本
                            "element_type": action.get('element_type'),
                            "search_method": "vector",
                            "confidence": best_match['hybrid_score']
                        })
                    else:
                        # 向量检索结果不理想，使用原始文本
                        logger.debug(f"⚠ 向量检索结果不理想，使用原始文本: '{action['target_element']}'")
                        steps_for_verification.append({
                            "action": action['action'],
                            "element_text": action['target_element'],
                            "element_type": action.get('element_type'),
                            "search_method": "fuzzy",
                            "confidence": 0.5
                        })
                else:
                    # 未启用向量检索，使用模糊匹配
                    steps_for_verification.append({
                        "action": action['action'],
                        "element_text": action['target_element'],
                        "element_type": action.get('element_type'),
                        "search_method": "fuzzy",
                        "confidence": 0.6
                    })

        if not steps_for_verification:
            return {
                "matched": False,
                "confidence": 0.0,
                "reason": "没有可验证的操作"
            }

        # 调用Neo4j验证连通性
        result = self.neo4j.verify_step_sequence(
            steps_for_verification,
            start_page_title
        )

        if result.get('connected'):
            return {
                "matched": True,
                "confidence": result.get('confidence', 1.0),
                "matched_elements": result.get('matched_paths', [])
            }
        else:
            partial_match = result.get('partial_match', {})
            return {
                "matched": False,
                "confidence": partial_match.get('confidence', 0.0),
                "reason": f"只匹配了 {partial_match.get('matched_count', 0)}/{partial_match.get('total_count', 0)} 个步骤",
                "issues": partial_match.get('missing_steps', [])
            }

    def _vector_search_element(
        self,
        query_text: str,
        element_type: Optional[str] = None,
        top_k: int = 5
    ) -> List[Dict]:
        """
        使用向量检索查找最相似的UI元素

        Args:
            query_text: 查询文本
            element_type: 元素类型过滤
            top_k: 返回Top-K结果

        Returns:
            相似元素列表
        """
        try:
            # 1. 将查询文本向量化
            query_embedding = self.embedding.embed_text(query_text)

            # 2. 使用混合检索 (向量+模糊匹配)
            results = self.neo4j.hybrid_search_elements(
                query_text=query_text,
                query_embedding=query_embedding,
                top_k=top_k,
                element_type=element_type,
                vector_weight=0.7  # 向量权重70%
            )

            return results

        except Exception as e:
            logger.error(f"向量检索失败: {e}")
            # 降级到模糊匹配
            return self.neo4j.fuzzy_search_elements(
                text_pattern=query_text,
                element_type=element_type,
                limit=top_k
            )

    def _generate_suggestions(self, verification_details: List[Dict]) -> List[str]:
        """生成改进建议"""
        suggestions = []

        for detail in verification_details:
            if not detail['matched']:
                step_seq = detail['step_sequence']
                suggestions.append(
                    f"步骤{step_seq}未找到匹配路径,建议检查: "
                    f"1) 元素名称是否准确 "
                    f"2) 操作类型是否正确 "
                    f"3) 页面交互图谱是否已录入该路径"
                )

        if not suggestions:
            suggestions.append("用例可执行,建议直接运行测试")

        return suggestions
