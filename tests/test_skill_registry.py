import pytest
from unittest.mock import MagicMock
from langchain_core.tools import BaseTool
from nano_harness.skills.registry import SkillRegistry
from nano_harness.skills.base import BaseSkill

class MockSkill(BaseSkill):
    name = "mock"
    description = "mock desc"
    category = "test_category"
    
    def __init__(self, tools, deps=None):
        super().__init__()
        self._tools = tools
        if deps:
            self.dependencies = deps
            
    def get_tools(self): 
        return self._tools

def test_registry_duplicate_skill_override():
    """边界：注册同名 Skill，应当覆盖旧版，并调用旧版的 cleanup"""
    registry = SkillRegistry()
    
    tool1 = MagicMock(spec=BaseTool)
    tool1.name = "t1"
    
    skill1 = MockSkill([tool1])
    skill1.cleanup = MagicMock() # 监听 cleanup
    
    registry.register(skill1)
    assert len(registry) == 1
    
    # 注册同名但不同内容的 Skill2
    tool2 = MagicMock(spec=BaseTool)
    tool2.name = "t2"
    skill2 = MockSkill([tool2])
    
    registry.register(skill2)
    
    # 验证长度还是 1
    assert len(registry) == 1
    # 验证旧 Skill 的 cleanup 被调用了
    skill1.cleanup.assert_called_once()
    # 验证现在内存里的是 skill2
    assert registry.get_skill("mock") is skill2

def test_registry_tool_name_collision():
    """安全边界：两个不同的 Skill 提供了同名工具，必须触发自动重命名"""
    registry = SkillRegistry()
    
    # 两个 Skill 都有一个叫 "do_something" 的工具
    tool_a = MagicMock(spec=BaseTool)
    tool_a.name = "do_something"
    
    tool_b = MagicMock(spec=BaseTool)
    tool_b.name = "do_something"
    
    skill_a = MockSkill([tool_a])
    skill_a.name = "skill_a"
    
    skill_b = MockSkill([tool_b])
    skill_b.name = "skill_b"
    
    registry.register(skill_a)
    registry.register(skill_b)
    
    tools = registry.get_all_tools()
    assert len(tools) == 2
    
    # 修复：不要断言 final name，因为 MagicMock 的 model_copy 返回的还是 Mock
    # 我们直接断言你的源码对第二个冲突的 tool 调用了 model_copy，并传入了正确的新名字
    tool_b.model_copy.assert_called_once_with(update={"name": "skill_b_do_something"})

def test_registry_dependency_check():
    """依赖管理：检查 Skill 依赖是否满足"""
    registry = SkillRegistry()
    
    # 创建并注册一个没有依赖的 Skill
    skill_base = MockSkill([])
    skill_base.name = "base_skill"
    registry.register(skill_base)
    
    # 创建一个依赖上面 Skill 的 Skill
    skill_dep = MockSkill([])
    skill_dep.name = "dep_skill"
    skill_dep.dependencies = ["base_skill"]
    
    # 修复：必须把依赖者也注册进 registry，否则源码去哪里找依赖关系？
    registry.register(skill_dep)
    
    # 验证 _check_dependencies 的逻辑
    missing = registry._check_dependencies(skill_dep)
    assert len(missing) == 0 # 依赖已满足
    
    # 验证反向查询（谁依赖我）
    dependents = registry._get_dependents("base_skill")
    assert "dep_skill" in dependents

def test_registry_cache_invalidation():
    """缓存测试：注册新 Skill 后，_cache_dirty 必须被重置，获取工具时重新计算"""
    registry = SkillRegistry()
    
    # 刚开始是空的
    assert len(registry.get_all_tools()) == 0
    
    tool1 = MagicMock(spec=BaseTool)
    tool1.name = "new_tool"
    skill = MockSkill([tool1])
    
    registry.register(skill)
    
    # 缓存应该被重建，拿到最新的
    assert len(registry.get_all_tools()) == 1
    assert registry.get_all_tools()[0].name == "new_tool"
