import pytest
from unittest.mock import MagicMock
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field
from nano_harness.mcp.tools import MCPToolAdapter
from nano_harness.mcp.client import MCPClient
from nano_harness.mcp.server import MCPServer

class SampleInput(BaseModel):
    a: int = Field(..., description="参数A")
    b: str = Field("default", description="参数B")

def test_langchain_to_mcp_extract_schema():
    """Schema 提取：验证 Pydantic 转 JSON Schema 的准确性"""
    adapter = MCPToolAdapter(namespace="test")
    
    mock_tool = MagicMock()
    mock_tool.name = "dummy_tool"
    mock_tool.description = "dummy desc"
    mock_tool.args_schema = SampleInput
    
    mcp_def = adapter.langchain_to_mcp(mock_tool)
    
    assert mcp_def["name"] == "test_dummy_tool"
    assert "title" not in mcp_def["input_schema"] # title 应该被 pop 掉
    assert mcp_def["input_schema"]["properties"]["a"]["type"] == "integer"
    assert mcp_def["input_schema"]["properties"]["b"]["type"] == "string"

def test_mcp_to_langchain_tool_dynamic_model():
    """动态创建：验证 JSON Schema 能否正确转化为可执行的 LangChain Tool"""
    adapter = MCPToolAdapter()
    
    input_schema = {
        "type": "object",
        "properties": {
            "x": {"type": "integer", "description": "x axis"},
            "y": {"type": "boolean", "default": False}
        },
        "required": ["x"]
    }
    
    tool = adapter.mcp_to_langchain_tool(
        name="remote_add",
        description="adds things",
        handler=lambda **kwargs: "ok",
        input_schema=input_schema
    )
    
    assert isinstance(tool, StructuredTool)
    # 验证生成的 args_schema
    schema = tool.args_schema.model_json_schema()
    assert schema["properties"]["x"]["type"] == "integer"
    assert schema["properties"]["y"]["type"] == "boolean"
    assert "x" in schema["required"]
    assert "y" not in schema["required"]

def test_import_mcp_tools_closure():
    """闭包捕获：验证从 MCP Client 导入工具时，call_tool 的参数传递是否正确"""
    adapter = MCPToolAdapter()
    mock_client = MagicMock(spec=MCPClient)
    mock_client.service_name = "test_service"
    
    fake_tool_info = MagicMock()
    fake_tool_info.name = "echo"
    fake_tool_info.description = "echo text"
    # 修复：必须提供 schema，否则 Pydantic 无法生成参数模型
    fake_tool_info.input_schema = {
        "type": "object",
        "properties": {
            "text": {"type": "string"}
        },
        "required": ["text"]
    }
    mock_client.list_tools.return_value = [fake_tool_info]
    mock_client.call_tool.return_value = "echo_success"
    
    tools = adapter.import_mcp_tools(mock_client)
    result = tools[0].invoke({"text": "hello"})
    
    assert result == "echo_success"
    mock_client.call_tool.assert_called_once_with("echo", {"text": "hello"})
