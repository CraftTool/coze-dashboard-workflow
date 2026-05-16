"""
异常严重度判断节点 - Condition节点
检查异常检测结果中是否有 critical 级别异常，决定是否发送告警
"""
import logging
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context
from graphs.state import AnomalyJudgeInput, AnomalyJudgeOutput

logger = logging.getLogger(__name__)


def anomaly_judge_node(
    state: AnomalyJudgeInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> AnomalyJudgeOutput:
    """
    title: 异常严重度判断
    desc: 检查异常检测结果中是否有 critical 级别异常
    """
    ctx = runtime.context
    anomalies: list = state.anomalies or []

    critical_count: int = 0
    for a in anomalies:
        if isinstance(a, dict) and a.get("severity") == "critical":
            critical_count += 1

    logger.info(f"Anomaly judge: {critical_count} critical, {len(anomalies)} total")

    has_critical: bool = critical_count > 0
    branch: str = "发送告警" if has_critical else "跳过告警"

    return AnomalyJudgeOutput(has_critical=has_critical, branch=branch)