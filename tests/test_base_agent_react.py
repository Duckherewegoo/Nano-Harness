import pytest
from unittest.mock import AsyncMock, MagicMock
from langchain_core.messages import AIMessage
from langchain_core.tools import StructuredTool
from nano_harness.agent.base import BaseAgent

class DummyAgent(BaseAgent):
    role = "dummy"
    system_prompt_key = "dummy"
    async def run(self, *args, **kwargs): pass

# 直接用 conftest.py 里的全局 fixture
@pytest.fixture
def agent(mock_llm, mock_prompt_engine, mock_skill_registry):
    return DummyAgent(
        llm=mock_llm, 
        prompt_engine=mock_prompt_engine, 
        skill_registry=mock_skill_registry
    )

@pytest.mark.asyncio
async def test_react_loop_with_tool_execution(agent, mock_llm):
    """ReAct 核心：验证工具调用的闭环"""
    mock_tool = MagicMock(spec=StructuredTool)
    mock_tool.name = "calc"
    mock_tool.ainvoke = AsyncMock(return_value="42")
    agent._tools = [mock_tool]
    
    msg1 = AIMessage(content="", tool_calls=[{"name": "calc", "args": {"expr": "40+2"}, "id": "call_1"}])
    msg2 = AIMessage(content="结果是 42")
    
    agent._tool_bound_llm = MagicMock()
    agent._tool_bound_llm.ainvoke = AsyncMock(side_effect=[msg1, msg2])
    
    res = await agent.invoke_with_tools("2+2等于几")
    
    assert res["output"] == "结果是 42"
    assert res["tool_calls"] == ["calc"]
    assert res["intermediate_steps"][0][1] == "42"
