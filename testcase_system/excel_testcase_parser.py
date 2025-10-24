"""
Excel格式测试用例解析器
支持从Excel文件中读取测试用例并转换为标准格式
"""
import pandas as pd
from pathlib import Path
from typing import List, Dict, Optional


class ExcelTestCaseParser:
    """Excel测试用例解析器"""

    def __init__(self):
        """初始化解析器"""
        self.supported_formats = ['xlsx', 'xls', 'csv']

    def parse_excel_file(self, file_path: Path, sheet_name: Optional[str] = None) -> List[Dict]:
        """
        解析Excel测试用例文件

        支持的Excel格式:

        格式1 - 独立步骤期望 (一行一步骤):
        | 用例ID | 用例标题 | 前置条件 | 步骤序号 | 测试步骤 | 期望结果 |
        | TC001 | 购买商品 | 已登录 | 1 | 点击商品 | 进入详情页 |
        | TC001 | 购买商品 | 已登录 | 2 | 点击加购 | 加入购物车 |

        格式2 - 合并单元格 (一个用例多行):
        | 用例ID | 用例标题 | 前置条件 | 测试步骤 | 期望结果 |
        | TC001 | 购买商品 | 已登录 | 1. 点击商品<br>2. 点击加购 | 1. 进入详情页<br>2. 加入购物车 |

        格式3 - 分列格式:
        | 用例ID | 用例标题 | 前置条件 | 步骤1 | 期望1 | 步骤2 | 期望2 | ... |

        Args:
            file_path: Excel文件路径
            sheet_name: 工作表名称 (默认读取第一个sheet)

        Returns:
            标准化的测试用例列表
        """
        # 读取Excel
        if file_path.suffix == '.csv':
            df = pd.read_csv(file_path, encoding='utf-8-sig')
        else:
            df = pd.read_excel(file_path, sheet_name=sheet_name or 0)

        # 自动检测格式
        format_type = self._detect_format(df)

        # 根据格式解析
        if format_type == 'row_per_step':
            return self._parse_row_per_step(df)
        elif format_type == 'merged_cell':
            return self._parse_merged_cell(df)
        elif format_type == 'column_per_step':
            return self._parse_column_per_step(df)
        else:
            raise ValueError(f"无法识别的Excel格式,请检查列名")

    def _detect_format(self, df: pd.DataFrame) -> str:
        """检测Excel格式类型"""
        columns = [col.strip() for col in df.columns]

        # 格式1: 有"步骤序号"列
        if any('步骤序号' in col or 'step' in col.lower() or '序号' in col for col in columns):
            return 'row_per_step'

        # 格式3: 有"步骤1"、"步骤2"等列
        step_cols = [col for col in columns if '步骤' in col and any(c.isdigit() for c in col)]
        if len(step_cols) >= 2:
            return 'column_per_step'

        # 格式2: 默认合并单元格格式
        return 'merged_cell'

    def _parse_row_per_step(self, df: pd.DataFrame) -> List[Dict]:
        """
        解析格式1: 一行一步骤
        | 用例ID | 用例标题 | 前置条件 | 步骤序号 | 测试步骤 | 期望结果 |
        """
        testcases = {}

        # 列名映射
        col_map = self._build_column_map(df.columns, {
            'id': ['用例ID', 'ID', 'Case ID', 'testcase_id', '用例编号'],
            'title': ['用例标题', '标题', 'Title', 'Case Title', '用例名称'],
            'precondition': ['前置条件', 'Precondition', '前提条件'],
            'step_num': ['步骤序号', '序号', 'Step No', 'Step Number'],
            'step': ['测试步骤', '步骤', 'Step', 'Test Step', '操作步骤'],
            'expected': ['期望结果', '预期结果', 'Expected Result', 'Expected', '期望']
        })

        for _, row in df.iterrows():
            case_id = str(row[col_map['id']]).strip()

            # 跳过空行
            if pd.isna(case_id) or case_id == '' or case_id == 'nan':
                continue

            # 初始化用例
            if case_id not in testcases:
                testcases[case_id] = {
                    'id': case_id,
                    'title': str(row[col_map['title']]).strip() if not pd.isna(row[col_map['title']]) else '',
                    'preconditions': str(row[col_map['precondition']]).strip() if not pd.isna(row[col_map['precondition']]) else '',
                    'steps': []
                }

            # 添加步骤
            step_text = str(row[col_map['step']]).strip() if not pd.isna(row[col_map['step']]) else ''
            expected_text = str(row[col_map['expected']]).strip() if not pd.isna(row[col_map['expected']]) else ''

            if step_text:
                testcases[case_id]['steps'].append({
                    'action': step_text,
                    'expected': expected_text
                })

        return list(testcases.values())

    def _parse_merged_cell(self, df: pd.DataFrame) -> List[Dict]:
        """
        解析格式2: 合并单元格
        | 用例ID | 用例标题 | 前置条件 | 测试步骤 | 期望结果 |
        步骤和期望用换行符或编号分隔
        """
        testcases = []

        # 列名映射
        col_map = self._build_column_map(df.columns, {
            'id': ['用例ID', 'ID', 'Case ID', 'testcase_id', '用例编号'],
            'title': ['用例标题', '标题', 'Title', 'Case Title', '用例名称'],
            'precondition': ['前置条件', 'Precondition', '前提条件'],
            'steps': ['测试步骤', '步骤', 'Steps', 'Test Steps', '操作步骤'],
            'expected': ['期望结果', '预期结果', 'Expected Result', 'Expected', '期望']
        })

        for _, row in df.iterrows():
            case_id = str(row[col_map['id']]).strip()

            # 跳过空行
            if pd.isna(case_id) or case_id == '' or case_id == 'nan':
                continue

            # 获取步骤文本
            steps_text = str(row[col_map['steps']]) if not pd.isna(row[col_map['steps']]) else ''
            expected_text = str(row[col_map['expected']]) if not pd.isna(row[col_map['expected']]) else ''

            # 分割步骤 (支持换行符、<br>、编号等)
            steps = self._split_steps(steps_text)
            expectations = self._split_steps(expected_text)

            # 组装用例
            testcase = {
                'id': case_id,
                'title': str(row[col_map['title']]).strip() if not pd.isna(row[col_map['title']]) else '',
                'preconditions': str(row[col_map['precondition']]).strip() if not pd.isna(row[col_map['precondition']]) else '',
                'steps': []
            }

            # 合并步骤和期望 (一一对应)
            for i, step in enumerate(steps):
                expected = expectations[i] if i < len(expectations) else ''
                testcase['steps'].append({
                    'action': step,
                    'expected': expected
                })

            testcases.append(testcase)

        return testcases

    def _parse_column_per_step(self, df: pd.DataFrame) -> List[Dict]:
        """
        解析格式3: 分列格式
        | 用例ID | 标题 | 前置条件 | 步骤1 | 期望1 | 步骤2 | 期望2 | ... |
        """
        testcases = []

        # 找出所有步骤列
        step_cols = {}
        for col in df.columns:
            col_name = str(col).strip()
            # 匹配 "步骤1", "步骤2" 等
            for i in range(1, 100):
                if f'步骤{i}' in col_name or f'Step{i}' in col_name or f'step{i}' in col_name:
                    if i not in step_cols:
                        step_cols[i] = {}
                    step_cols[i]['step'] = col
                # 匹配 "期望1", "期望2" 等
                if f'期望{i}' in col_name or f'Expected{i}' in col_name or f'expected{i}' in col_name:
                    if i not in step_cols:
                        step_cols[i] = {}
                    step_cols[i]['expected'] = col

        # 列名映射
        col_map = self._build_column_map(df.columns, {
            'id': ['用例ID', 'ID', 'Case ID', 'testcase_id', '用例编号'],
            'title': ['用例标题', '标题', 'Title', 'Case Title', '用例名称'],
            'precondition': ['前置条件', 'Precondition', '前提条件']
        })

        for _, row in df.iterrows():
            case_id = str(row[col_map['id']]).strip()

            # 跳过空行
            if pd.isna(case_id) or case_id == '' or case_id == 'nan':
                continue

            testcase = {
                'id': case_id,
                'title': str(row[col_map['title']]).strip() if not pd.isna(row[col_map['title']]) else '',
                'preconditions': str(row[col_map['precondition']]).strip() if not pd.isna(row[col_map['precondition']]) else '',
                'steps': []
            }

            # 读取所有步骤
            for i in sorted(step_cols.keys()):
                step_col = step_cols[i].get('step')
                expected_col = step_cols[i].get('expected')

                step_text = str(row[step_col]).strip() if step_col and not pd.isna(row[step_col]) else ''
                expected_text = str(row[expected_col]).strip() if expected_col and not pd.isna(row[expected_col]) else ''

                # 只添加非空步骤
                if step_text and step_text != 'nan':
                    testcase['steps'].append({
                        'action': step_text,
                        'expected': expected_text
                    })

            if testcase['steps']:
                testcases.append(testcase)

        return testcases

    def _build_column_map(self, columns: List[str], mapping: Dict[str, List[str]]) -> Dict[str, str]:
        """构建列名映射"""
        col_map = {}
        columns_lower = {col: col.strip() for col in columns}

        for key, candidates in mapping.items():
            for candidate in candidates:
                for col, col_orig in columns_lower.items():
                    if candidate.lower() in col.lower():
                        col_map[key] = col_orig
                        break
                if key in col_map:
                    break

        return col_map

    def _split_steps(self, text: str) -> List[str]:
        """
        分割步骤文本

        支持:
        1. 换行符分隔
        2. <br> 标签分隔
        3. 编号分隔 (1. 2. 或 1) 2) 或 ① ②)
        """
        if not text or text == 'nan':
            return []

        # 替换HTML换行
        text = text.replace('<br>', '\n').replace('<br/>', '\n').replace('<BR>', '\n')

        # 按换行符分割
        lines = text.split('\n')

        steps = []
        for line in lines:
            line = line.strip()
            if not line:
                continue

            # 去除编号 (1. 1) ①等)
            import re
            line = re.sub(r'^\d+[.、)]\s*', '', line)  # 1. 1) 1、
            line = re.sub(r'^[①②③④⑤⑥⑦⑧⑨⑩]\s*', '', line)  # ①②③

            if line:
                steps.append(line)

        return steps

    def export_to_text_format(self, testcases: List[Dict], output_file: Path):
        """
        将解析的测试用例导出为文本格式
        方便用于build_testcase_graph.py
        """
        with open(output_file, 'w', encoding='utf-8') as f:
            for i, tc in enumerate(testcases, 1):
                if i > 1:
                    f.write('\n')

                f.write(f"【用例{i}】\n")
                f.write(f"标题: {tc['title']}\n")
                f.write(f"前置条件: {tc['preconditions']}\n")
                f.write("测试步骤:\n")

                for j, step in enumerate(tc['steps'], 1):
                    f.write(f"  {j}. {step['action']}\n")

                f.write("期望结果:\n")
                for j, step in enumerate(tc['steps'], 1):
                    if step.get('expected'):
                        f.write(f"  {j}. {step['expected']}\n")

        print(f"✅ 已导出 {len(testcases)} 个测试用例到: {output_file}")


def main():
    """命令行测试"""
    import argparse

    parser = argparse.ArgumentParser(description='Excel测试用例解析器')
    parser.add_argument('--file', '-f', required=True, type=Path, help='Excel文件路径')
    parser.add_argument('--sheet', '-s', type=str, help='工作表名称')
    parser.add_argument('--output', '-o', type=Path, help='输出文本文件路径')

    args = parser.parse_args()

    # 解析Excel
    excel_parser = ExcelTestCaseParser()
    testcases = excel_parser.parse_excel_file(args.file, args.sheet)

    print(f"✅ 成功解析 {len(testcases)} 个测试用例")

    # 显示解析结果
    for tc in testcases[:3]:  # 只显示前3个
        print(f"\n用例: {tc['title']}")
        print(f"  ID: {tc['id']}")
        print(f"  前置条件: {tc['preconditions']}")
        print(f"  步骤数: {len(tc['steps'])}")

    # 导出为文本
    if args.output:
        excel_parser.export_to_text_format(testcases, args.output)


if __name__ == "__main__":
    main()
