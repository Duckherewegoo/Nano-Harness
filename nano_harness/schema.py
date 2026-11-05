# nano_harness/schema.py
from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from langchain_core.messages import BaseMessage

class TaskStatus(str, Enum):
    PENDING = "pending"
    PLANNING = "planning"
    EXECUTING = "executing"
    CRITIQUING = "critiquing"
    WAITING_USER = "waiting_user"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class TaskContext:
    task_id: str
    query: str
    status: TaskStatus = TaskStatus.PENDING
    messages: list[BaseMessage] = field(default_factory=list)
    plan: dict | None = None
    execution_results: list[dict] = field(default_factory=list)
    critique: str | None = None
    final_result: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    user_decisions: list[dict] = field(default_factory=list)
    iteration_count: int = 0
    max_iterations: int = 5


@dataclass
class HarnessConfig:
    max_iterations: int = 5
    enable_critique: bool = True
    enable_human_in_the_loop: bool = True
    auto_load_skills: bool = True
    default_model: str = "gpt-4o" #示例用


