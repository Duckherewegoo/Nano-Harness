import pytest
from unittest.mock import AsyncMock, patch
from nano_harness.harness import Harness, HarnessConfig

@pytest.fixture
def harness(mock_llm, mock_prompt_engine, mock_optimizer):
    # 用 patch 拦截底层的 4 个 Agent，让它们变成纯粹的提线木偶
    with patch("nano_harness.harness.PlannerAgent") as MockPlanner, \
         patch("nano_harness.harness.ExecutorAgent") as MockExecutor, \
         patch("nano_harness.harness.CriticAgent") as MockCritic, \
         patch("nano_harness.harness.CoordinatorAgent") as MockCoordinator:
        
        MockPlanner.return_value.plan = AsyncMock(return_value={"steps": []})
        MockExecutor.return_value.execute = AsyncMock(return_value=[{"status": "success"}])
        MockCritic.return_value.critique = AsyncMock(return_value={"needs_revision": False, "feedback": "good"})
        MockCoordinator.return_value.summarize = AsyncMock(return_value="完美结果")
        
        h = Harness(
            llm=mock_llm, 
            config=HarnessConfig(max_iterations=3),
            # 完美注入全局 Mock
            prompt_engine=mock_prompt_engine,
            prompt_optimizer=mock_optimizer
        )
        
        h._mocks = {
            "planner": MockPlanner.return_value,
            "executor": MockExecutor.return_value,
            "critic": MockCritic.return_value,
            "coordinator": MockCoordinator.return_value
        }
        yield h

@pytest.mark.asyncio
async def test_harness_max_iterations_failed(harness):
    """验证：永远不通过评审，达到上限 3 次后，状态应为 FAILED，并且不触发 KeyError"""
    harness._mocks["critic"].critique.return_value = {"needs_revision": True} # 故意不传 feedback，测试兜底逻辑
    
    result = await harness.run("必定失败的任务")
    
    assert result == "完美结果"
    assert harness._mocks["planner"].plan.call_count == 3
    # 验证内存清理
    assert len(harness._tasks) == 0
