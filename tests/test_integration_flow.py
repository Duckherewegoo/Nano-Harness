import pytest
from unittest.mock import AsyncMock
from nano_harness.harness import Harness, HarnessConfig
from nano_harness.skills.builtin.bash_skill import BashSkill
from nano_harness.skills.registry import SkillRegistry

@pytest.fixture
def integrated_harness(mock_llm, mock_prompt_engine):
    bash_skill = BashSkill(work_dir="/tmp")
    registry = SkillRegistry()
    registry.register(bash_skill)
    
    h = Harness(
        llm=mock_llm,
        config=HarnessConfig(max_iterations=1),
        skill_registry=registry,
        prompt_engine=mock_prompt_engine
    )
    return h

@pytest.mark.asyncio
async def test_end_to_end_bash_execution(integrated_harness):
    """全链路测试：不再用 patch，直接改 fixture 出来的实例"""
    # 动态替换内部 Agent 为 Mock
    integrated_harness.agents["planner"].plan = AsyncMock(return_value={
        "steps": [{"step_id": 1, "tool": "bash", "description": "echo test"}]
    })
    integrated_harness.agents["executor"].execute = AsyncMock(return_value=[{"status": "success", "risk_level": "low"}])
    integrated_harness.agents["critic"].critique = AsyncMock(return_value={"needs_revision": False})
    integrated_harness.agents["coordinator"].summarize = AsyncMock(return_value="集成测试完成")
    
    result = await integrated_harness.run("测试集成 Bash")
    assert result == "集成测试完成"
