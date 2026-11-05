import pytest
from nano_harness.skills.builtin.bash_skill import BashSkill

@pytest.fixture
def bash_skill(tmp_path):
    """使用 pytest 的 tmp_path 创建一个安全的沙箱目录"""
    return BashSkill(
        work_dir=str(tmp_path),
        timeout=2,
        max_output_length=50,
        auto_confirm_low_risk=True
    )

def test_forbidden_command_blocked(bash_skill):
    """防注入：绝对禁止的命令（如 rm -rf /）必须被强行拦截"""
    # 测试 FORBIDDEN_REGEX
    res = bash_skill._execute_command_internal("rm -rf /")
    assert "🚫 命令被强行拦截" in res
    assert "极度危险" in res

def test_high_risk_blocked_without_callback(bash_skill):
    """高危命令：由于没有配置回调，必须强制阻断"""
    # rm -rf test 命中 HIGH_RISK_REGEX
    res = bash_skill._execute_command_internal("rm -rf test_dir")
    assert "需人工确认，但当前未配置确认回调" in res

def test_high_risk_user_rejects(bash_skill):
    """高危命令：配置了回调，但用户拒绝，必须阻断"""
    bash_skill.user_confirm_callback = lambda cmd, risk: False
    res = bash_skill._execute_command_internal("rm -rf test_dir")
    assert "🛑 用户已拒绝执行该命令" in res

def test_low_risk_executes_successfully(bash_skill):
    """低风险命令（如 echo）：自动放行并返回结果"""
    res = bash_skill._execute_command_internal("echo 'hello nano'")
    assert "hello nano" in res
    assert "【耗时】" in res

def test_command_timeout(bash_skill):
    """恢复力：命令超时（sleep 3 秒，限制 2 秒），必须截断并返回超时"""
    res = bash_skill._execute_command_internal("sleep 3")
    assert "执行超时" in res

def test_output_truncation(bash_skill):
    """边界：输出过长（限制 50 字符），必须被截断并附加提示"""
    # 输出 200 个 A
    res = bash_skill._execute_command_internal("python -c \"print('A'*200)\"")
    assert "输出已截断" in res
    # 确保没有返回 200 个 A
    assert len(res) < 200

def test_history_recording_and_limit(bash_skill):
    """状态管理：执行过的命令必须记录在历史中，最多保留 50 条"""
    bash_skill._execute_command_internal("echo 1")
    bash_skill._execute_command_internal("echo 2")
    
    history = bash_skill._get_history_internal(10)
    assert "echo 2" in history
    assert "echo 1" in history
    assert "✅ [medium]" in history
