import pytest
from unittest.mock import MagicMock
from langchain_core.tools import BaseTool
from nano_harness.skills.base import BaseSkill

def test_skill_fail_fast_no_name():
    """定义时校验：子类忘记写 name，必须直接抛 ValueError"""
    with pytest.raises(ValueError, match="必须定义非空的 `name` 属性"):
        class BadSkill(BaseSkill):
            description = "desc"
            def get_tools(self): return []

def test_skill_fail_fast_no_description():
    """定义时校验：子类忘记写 description，必须直接抛 ValueError"""
    with pytest.raises(ValueError, match="必须定义非空的 `description` 属性"):
        class BadSkill2(BaseSkill):
            name = "test"
            def get_tools(self): return []

class GoodSkill(BaseSkill):
    name = "good"
    description = "desc"
    def __init__(self):
        super().__init__()
        self._mock_tools = []
    def get_tools(self):
        return self._mock_tools

def test_skill_metadata_caching():
    """性能边界：get_metadata 必须缓存 tool_count，不能每次都去调 get_tools"""
    skill = GoodSkill()
    skill._mock_tools = [MagicMock(spec=BaseTool) for _ in range(3)]
    
    # 第一次调用，触发缓存
    meta1 = skill.get_metadata()
    assert meta1["tool_count"] == 3
    
    # 第二次调用，修改底层 tools，但因为缓存存在，数量不应变
    skill._mock_tools = [MagicMock(spec=BaseTool) for _ in range(5)]
    meta2 = skill.get_metadata()
    assert meta2["tool_count"] == 3
    
    # cleanup 清理缓存后，重新计算
    skill.cleanup()
    meta3 = skill.get_metadata()
    assert meta3["tool_count"] == 5
