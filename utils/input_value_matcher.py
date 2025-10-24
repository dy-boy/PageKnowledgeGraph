"""
输入框值匹配器 - 根据元素信息智能匹配输入值
"""
import json
from typing import Dict, Optional
from pathlib import Path
from loguru import logger


class InputValueMatcher:
    """输入框值匹配器"""

    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
        self.config = self._load_config()
        self.global_rules = self.config.get('global_rules', {}).get('rules', [])
        self.platform_specific = self.config.get('platform_specific', {})
        self.options = self.config.get('options', {})

    def _load_config(self) -> Dict:
        """加载配置文件"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            logger.debug(f"✓ 加载输入值配置: {self.config_path}")
            return config
        except Exception as e:
            logger.warning(f"加载输入值配置失败: {e}, 使用空配置")
            return {}

    def get_input_value(
        self,
        element_text: str,
        placeholder: str = "",
        input_type: str = "text",
        platform: str = None
    ) -> Optional[str]:
        """
        获取输入框的填充值

        Args:
            element_text: 元素文本(label或周围文字)
            placeholder: 输入框placeholder
            input_type: 输入框类型(text/password/search等)
            platform: 平台名称

        Returns:
            输入值,如果没有匹配则返回None
        """
        if not self.options.get('enable_auto_fill', True):
            return None

        # 合并搜索文本
        search_text = f"{element_text} {placeholder}".lower()

        # 1. 优先匹配平台特定规则
        if platform and platform in self.platform_specific:
            platform_rules = self.platform_specific[platform].get('rules', [])
            value = self._match_rules(search_text, platform_rules)
            if value:
                logger.debug(f"✓ 匹配平台规则 [{platform}]: {value}")
                return value

        # 2. 匹配全局规则
        value = self._match_rules(search_text, self.global_rules)
        if value:
            logger.debug(f"✓ 匹配全局规则: {value}")
            return value

        # 3. 根据input_type提供默认值
        default_values = {
            'password': 'test123456',
            'search': '测试搜索',
            'email': 'test@example.com',
            'tel': '13800138000',
            'number': '100'
        }

        if input_type in default_values:
            logger.debug(f"✓ 使用类型默认值 [{input_type}]: {default_values[input_type]}")
            return default_values[input_type]

        # 4. 没有匹配
        logger.debug(f"⚠️  未找到匹配的输入值: {element_text}")
        return None

    def _match_rules(self, search_text: str, rules: list) -> Optional[str]:
        """
        匹配规则列表

        Args:
            search_text: 搜索文本(小写)
            rules: 规则列表

        Returns:
            匹配的输入值,没有匹配返回None
        """
        for rule in rules:
            keywords = rule.get('match_keywords', [])
            for keyword in keywords:
                if keyword.lower() in search_text:
                    return rule.get('input_value')

        return None

    def should_fill_input(self, element_info: Dict) -> bool:
        """
        判断是否应该填充这个输入框

        Args:
            element_info: 元素信息

        Returns:
            是否应该填充
        """
        fill_mode = self.options.get('fill_mode', 'matched_only')

        if fill_mode == 'matched_only':
            # 只填充能匹配到规则的输入框
            text = element_info.get('text', '')
            placeholder = element_info.get('placeholder', '')
            input_type = element_info.get('input_type', 'text')
            platform = element_info.get('platform')

            value = self.get_input_value(text, placeholder, input_type, platform)
            return value is not None

        elif fill_mode == 'all_inputs':
            # 填充所有输入框
            return True

        return False
