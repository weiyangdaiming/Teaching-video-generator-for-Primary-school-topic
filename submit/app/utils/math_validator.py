"""数学表达式校验模块 — 提取并验证简单算式的正确性。"""

import re
import ast
import operator
import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# 支持的安全运算符
_SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
}


@dataclass
class MathCheckResult:
    expression: str
    left_side: str
    right_side: str
    expected: float
    actual: float
    is_correct: bool
    error: str = ""


def safe_eval(expr_str: str) -> float:
    """安全解析并计算简单数学表达式，只支持 + - * / () 和数字。"""
    # 清理：将中文符号替换为英文
    expr_str = expr_str.replace("×", "*").replace("÷", "/")
    expr_str = expr_str.replace("（", "(").replace("）", ")")
    expr_str = expr_str.strip()

    try:
        tree = ast.parse(expr_str, mode="eval")
    except SyntaxError:
        raise ValueError(f"无法解析表达式: {expr_str}")

    return _eval_node(tree.body)


def _eval_node(node: ast.expr) -> float:
    """递归安全计算 AST 节点。"""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    elif isinstance(node, ast.BinOp):
        op_func = _SAFE_OPS.get(type(node.op))
        if op_func is None:
            raise ValueError(f"不支持的运算符: {type(node.op).__name__}")
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, (ast.Div, ast.FloorDiv)) and right == 0:
            raise ValueError("除数不能为零")
        return op_func(left, right)
    elif isinstance(node, ast.UnaryOp):
        op_func = _SAFE_OPS.get(type(node.op))
        if op_func is None:
            raise ValueError(f"不支持的一元运算符: {type(node.op).__name__}")
        return op_func(_eval_node(node.operand))
    else:
        raise ValueError(f"不支持的表达式类型: {type(node).__name__}")


# 匹配 "表达式 = 数字" 格式
_EQUATION_PATTERN = re.compile(
    r"([\d\s\+\-\*\/\×\÷\(\)\（\）\.]+)\s*[=＝]\s*([\d\.\-]+)"
)


def extract_and_validate(text: str) -> list[MathCheckResult]:
    """从文本中提取所有算式并校验。"""
    results = []
    for m in _EQUATION_PATTERN.finditer(text):
        left_str = m.group(1).strip()
        right_str = m.group(2).strip()
        full_expr = m.group(0)

        try:
            computed = safe_eval(left_str)
            claimed = float(right_str)
            is_correct = abs(computed - claimed) < 1e-9
            results.append(MathCheckResult(
                expression=full_expr,
                left_side=left_str,
                right_side=right_str,
                expected=computed,
                actual=claimed,
                is_correct=is_correct,
            ))
            if not is_correct:
                logger.warning(
                    "数学错误: %s, 期望 %s 但给出 %s",
                    full_expr, computed, claimed
                )
        except (ValueError, ZeroDivisionError) as e:
            results.append(MathCheckResult(
                expression=full_expr,
                left_side=left_str,
                right_side=right_str,
                expected=0, actual=0,
                is_correct=False,
                error=str(e),
            ))
    return results


def validate_content(text: str) -> tuple[bool, list[MathCheckResult]]:
    """校验文本中所有算式，返回 (是否全部正确, 校验结果列表)。"""
    results = extract_and_validate(text)
    all_correct = all(r.is_correct for r in results) if results else True
    return all_correct, results

