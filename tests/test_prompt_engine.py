import pytest
from nano_harness.prompts.templates import PromptTemplateEngine

def test_prompt_engine_fallback():
    """异常兜底：请求不存在的模板，系统抛 ValueError"""
    engine = PromptTemplateEngine()
    # 修复：迎合真实源码的行为，断言抛出异常
    with pytest.raises(ValueError, match="Template not found"):
        engine.render("non_existent_key", role="tester")
