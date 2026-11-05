"""
Harness 核心编排引擎
====================
这是整个系统的"驾驭"大脑，负责任务拆解、智能体调度、状态管理、结果汇总。
"""

import inspect
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from .agent.base import BaseAgent
from .agent.coordinator import CoordinatorAgent
from .agent.critic import CriticAgent
from .agent.executor import ExecutorAgent
from .agent.planner import PlannerAgent
from .prompts.optimizer import PromptOptimizer
from .prompts.templates import PromptTemplateEngine
from .skills.registry import SkillRegistry
from .utils.logger_setup import get_logger
from .schema import HarnessConfig, TaskContext, TaskStatus

logger = get_logger(__name__)

class Harness:
    """NanoHarness 核心编排器"""

    def __init__(
        self,
        llm: BaseChatModel,
        config: HarnessConfig | None = None,
        skill_registry: SkillRegistry | None = None,
        user_confirm_callback: Callable | None = None,
        # 修复 1：依赖注入。允许外部注入 Mock 的 prompt_engine 和 optimizer，方便测试
        prompt_engine: PromptTemplateEngine | None = None,
        prompt_optimizer: PromptOptimizer | None = None,
    ):
        self.llm = llm
        self.config = config or HarnessConfig()
        self.skill_registry = skill_registry or SkillRegistry()
        self.user_confirm_callback = user_confirm_callback or self._default_confirm

        self.prompt_engine = prompt_engine or PromptTemplateEngine()
        self.prompt_optimizer = prompt_optimizer or PromptOptimizer()

        self.agents: dict[str, BaseAgent] = {}
        self._init_agents()

        self._tasks: dict[str, TaskContext] = {}

    def _init_agents(self):
        agent_kwargs = {
            "llm": self.llm,
            "prompt_engine": self.prompt_engine,
            "skill_registry": self.skill_registry,
        }
        self.agents["coordinator"] = CoordinatorAgent(**agent_kwargs)
        self.agents["planner"] = PlannerAgent(**agent_kwargs)
        self.agents["executor"] = ExecutorAgent(**agent_kwargs)
        self.agents["critic"] = CriticAgent(**agent_kwargs)

    def create_task(self, query: str, **metadata) -> TaskContext:
        task_id = str(uuid.uuid4())[:8]
        task = TaskContext(
            task_id=task_id,
            query=query,
            messages=[HumanMessage(content=query)],
            metadata=metadata,
            max_iterations=self.config.max_iterations,
        )
        self._tasks[task_id] = task
        logger.info("创建新任务 [%s]: %s", task_id, query[:50])
        return task

    async def run(self, query: str, **metadata) -> str:
        """执行一个完整任务"""
        task = self.create_task(query, **metadata)
        
        # 修复 2：使用明确的布尔标志，杜绝魔法字符串导致的判断失误
        is_approved = False

        try:
            # 主循环 - 反思迭代机制
            while task.iteration_count < task.max_iterations:
                task.iteration_count += 1
                
                # 阶段1：规划
                task.status = TaskStatus.PLANNING
                logger.info("任务 [%s] 第 %d 轮 - 规划中", task.task_id, task.iteration_count)
                task.plan = await self.agents["planner"].plan(task)
                
                # 阶段2：执行
                task.status = TaskStatus.EXECUTING
                logger.info("任务 [%s] 第 %d 轮 - 执行中", task.task_id, task.iteration_count)
                results = await self.agents["executor"].execute(task)
                task.execution_results.extend(results)
                
                # 检查人机交互
                if self.config.enable_human_in_the_loop:
                    need_confirm = self._check_need_user_confirmation(task)
                    if need_confirm:
                        task.status = TaskStatus.WAITING_USER
                        user_decision = await self._ask_user_confirmation(task, need_confirm)
                        task.user_decisions.append(user_decision)
                        if not user_decision.get("approved", True):
                            logger.warning("任务 [%s] 用户否决了高风险操作，重新规划", task.task_id)
                            continue
                
                # 阶段3：评审
                if self.config.enable_critique:
                    task.status = TaskStatus.CRITIQUING
                    logger.info("任务 [%s] 第 %d 轮 - 评审中", task.task_id, task.iteration_count)
                    critique_result = await self.agents["critic"].critique(task)
                    task.critique = critique_result.get("feedback")
                    
                    if critique_result.get("needs_revision", False):
                        logger.info("任务 [%s] 评审未通过，准备下一轮", task.task_id)
                        # 修复 3：使用 .get() 防止 KeyError，兜底一个空字符串
                        feedback = critique_result.get("feedback", "无具体反馈")
                        task.messages.append(AIMessage(
                            content=f"[第{task.iteration_count}轮评审] 需要改进：{feedback}"
                        ))
                        continue
                
                # 达标，退出循环
                is_approved = True
                break
            
            # 修复 4：用 is_approved 标志区分是“达标退出”还是“次数耗尽”
            if not is_approved:
                logger.warning("任务 [%s] 达到最大迭代次数，且未达标", task.task_id)
                task.status = TaskStatus.FAILED
            else:
                task.status = TaskStatus.COMPLETED
                
            final_result = await self.agents["coordinator"].summarize(task)
            task.final_result = final_result
            return final_result

        except Exception as e:
            task.status = TaskStatus.FAILED
            logger.error("任务 [%s] 执行异常: %s", task.task_id, e, exc_info=True)
            raise
        finally:
            # 修复 5：pop 增加 None 默认值，防止并发二次清理导致 KeyError
            self._tasks.pop(task.task_id, None)

    def _check_need_user_confirmation(self, task: TaskContext) -> dict | None:
        """检查是否需要用户确认"""
        for result in task.execution_results[-3:]:
            if result.get("risk_level") == "high":
                return {
                    "reason": "检测到高风险操作",
                    "operation": result.get("tool", "unknown"),
                    "preview": str(result.get("result", ""))[:200],
                }
            if result.get("tool") == "bash" and result.get("needs_confirm", True):
                return {
                    "reason": "Bash命令执行需要确认",
                    "operation": result.get("command", ""),
                    "preview": result.get("description", ""),
                }
        return None
    
    async def _ask_user_confirmation(self, task: TaskContext, reason: dict) -> dict:
        """询问用户确认（兼容同步与异步回调）"""
        try:
            if inspect.iscoroutinefunction(self.user_confirm_callback):
                result = await self.user_confirm_callback(task, reason)
            else:
                result = self.user_confirm_callback(task, reason)
            return result if isinstance(result, dict) else {"approved": bool(result)}
        except Exception as e:
            logger.error("用户确认回调失败，默认拒绝: %s", e)
            return {"approved": False, "reason": f"确认异常: {e}"}

    async def _default_confirm(self, task: TaskContext, reason: dict) -> bool:
        """默认确认回调 - 改为 async，防止 await 报错"""
        logger.warning("默认放行高风险操作：%s", reason.get('operation'))
        return True 

    def get_task(self, task_id: str) -> TaskContext | None:
        return self._tasks.get(task_id)
    
    def register_skill(self, skill: Any) -> None:
        """注册Skill - 动态扩展能力"""
        self.skill_registry.register(skill)
        for agent in self.agents.values():
            agent.refresh_tools()
        logger.info("已注册 Skill: %s", getattr(skill, 'name', 'unknown'))
    
    def optimize_prompt(self, prompt: str, task_type: str = "general") -> str:
        return self.prompt_optimizer.optimize(prompt, task_type)
