"""
NanoHarness 全局测试配置
- 隔离真实的大模型调用（防止测试烧钱/超时）
- 隔离真实的 Prompt 渲染（防止外部文件缺失导致测试崩盘）
- 提供共用的基础组件 Mock（LLM, SkillRegistry, PromptEngine）
"""
import pytest
from unittest.mock import AsyncMock, MagicMock
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from nano_harness.skills.registry import SkillRegistry
from nano_harness.prompts.templates import PromptTemplateEngine
from nano_harness.prompts.optimizer import PromptOptimizer

@pytest.fixture
def mock_llm():
    """
    全局 Mock LLM。
    默认返回一个简单的 AIMessage。如果测试需要工具调用，可以在具体测试里用 side_effect 覆盖。
    """
    llm = MagicMock(spec=BaseChatModel)
    # 默认的 ainvoke 行为
    llm.ainvoke = AsyncMock(return_value=AIMessage(content="默认的 Mock LLM 回复"))
    return llm

@pytest.fixture
def mock_prompt_engine():
    """
    全局 Mock Prompt 引擎。
    防止测试去真实读取文件或渲染复杂的模板。
    """
    engine = MagicMock(spec=PromptTemplateEngine)
    engine.render.return_value = "你是一个被 Mock 的系统提示词"
    return engine

@pytest.fixture
def mock_optimizer():
    """全局 Mock 提示词优化器"""
    optimizer = MagicMock(spec=PromptOptimizer)
    optimizer.optimize.side_effect = lambda prompt, task_type: f"[优化后-{task_type}] {prompt}"
    return optimizer

@pytest.fixture
def mock_skill_registry():
    """
    全局 Mock Skill 注册中心。
    默认返回空工具列表，具体测试中可以通过 mock_skill_registry.get_all_tools.return_value = [...] 来注入。
    """
    registry = MagicMock(spec=SkillRegistry)
    registry.get_all_tools.return_value = []
    return registry
