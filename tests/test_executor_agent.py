import pytest
from unittest.mock import AsyncMock
from nano_harness.agent.executor import ExecutorAgent
from nano_harness.harness import TaskContext

# 直接复用全局依赖
@pytest.fixture
def executor_agent(mock_llm, mock_prompt_engine, mock_skill_registry):
    return ExecutorAgent(
        llm=mock_llm, 
        prompt_engine=mock_prompt_engine, 
        skill_registry=mock_skill_registry
    )

@pytest.mark.asyncio
async def test_executor_retry_on_failure(executor_agent):
    """重试机制：第一步失败，如果 retry=True，必须重试一次并覆盖为成功"""
    # 模拟第一次失败，第二次成功
    executor_agent._execute_step = AsyncMock(side_effect=[
        {"status": "failed", "step_id": 1},
        {"status": "success", "step_id": 1, "result": "fixed"}
    ])
    
    task = TaskContext(task_id="1", query="test", plan={"steps": [{"step_id": 1, "retry": True}]})
    results = await executor_agent.execute(task)
    
    assert len(results) == 1
    assert results[0]["status"] == "success"
    assert results[0]["result"] == "fixed"
    assert executor_agent._execute_step.call_count == 2

def test_build_execution_context_truncation(executor_agent):
    """边界测试：上下文构建只能保留最近 3 个，且单个截断到 500 字"""
    results = []
    for i in range(5):
        results.append({
            "status": "success",
            "description": f"step_{i}",
            "result": "A" * 600  # 超长
        })
    
    context = executor_agent._build_execution_context(TaskContext(task_id="", query=""), results)
    
    # 断言：前两个 step 被丢弃
    assert "step_0" not in context
    assert "step_1" not in context
    
    # 断言：后三个都在，且被截断
    assert "step_2" in context
    assert "step_4" in context
    assert "A" * 600 not in context
    assert "A" * 500 in context
