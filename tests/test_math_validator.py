"""数学表达式校验测试。"""

import pytest
from app.utils.math_validator import safe_eval, extract_and_validate, validate_content


class TestSafeEval:
    def test_basic_addition(self):
        assert safe_eval("1 + 2") == 3.0

    def test_subtraction(self):
        assert safe_eval("10 - 3") == 7.0

    def test_multiplication(self):
        assert safe_eval("3 * 4") == 12.0

    def test_division(self):
        assert safe_eval("10 / 2") == 5.0

    def test_complex_expression(self):
        assert safe_eval("(3 + 5) * 2") == 16.0

    def test_chinese_operators(self):
        assert safe_eval("3 × 4") == 12.0
        assert safe_eval("10 ÷ 2") == 5.0

    def test_chinese_brackets(self):
        assert safe_eval("（3 + 5）× 2") == 16.0

    def test_division_by_zero(self):
        with pytest.raises(ValueError, match="除数不能为零"):
            safe_eval("5 / 0")

    def test_invalid_expression(self):
        with pytest.raises(ValueError):
            safe_eval("abc")


class TestExtractAndValidate:
    def test_correct_equation(self):
        results = extract_and_validate("计算 3 + 5 = 8")
        assert len(results) == 1
        assert results[0].is_correct is True

    def test_incorrect_equation(self):
        results = extract_and_validate("计算 3 + 5 = 9")
        assert len(results) == 1
        assert results[0].is_correct is False
        assert results[0].expected == 8.0
        assert results[0].actual == 9.0

    def test_multiple_equations(self):
        text = "1 + 1 = 2，3 × 4 = 12，10 - 7 = 3"
        results = extract_and_validate(text)
        assert len(results) == 3
        assert all(r.is_correct for r in results)

    def test_chinese_equal_sign(self):
        results = extract_and_validate("3 + 5 ＝ 8")
        assert len(results) == 1
        assert results[0].is_correct is True

    def test_no_equations(self):
        results = extract_and_validate("这里没有算式")
        assert len(results) == 0


class TestValidateContent:
    def test_all_correct(self):
        ok, results = validate_content("2 + 3 = 5, 4 × 2 = 8")
        assert ok is True

    def test_has_error(self):
        ok, results = validate_content("2 + 3 = 6")
        assert ok is False

    def test_empty_text(self):
        ok, results = validate_content("没有任何算式")
        assert ok is True
        assert len(results) == 0

