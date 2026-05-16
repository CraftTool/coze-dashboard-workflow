"""
告警通知节点 - Agent节点
根据异常检测结果生成告警通知
"""
import json
import os
import logging
from typing import Any
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context
from coze_coding_dev_sdk import LLMClient
from langchain_core.messages import SystemMessage, HumanMessage
from graphs.state import AlertNotifyInput, AlertNotifyOutput

logger = logging.getLogger(__name__)


def alert_notify_node(
    state: AlertNotifyInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> AlertNotifyOutput:
    """
    title: 告警通知
    desc: 根据异常检测结果生成告警通知
    """
    ctx = runtime.context
    anomalies: list = state.anomalies or []

    logger.info(f"Generating alert for {len(anomalies)} anomalies")

    # 生成告警摘要
    critical_alerts: list = []
    for a in anomalies:
        if isinstance(a, dict) and a.get("severity") == "critical":
            critical_alerts.append(a)

    alert_messages: list = []
    for alert in critical_alerts:
        msg: str = (
            f"🚨 [{alert.get('severity', 'unknown').upper()}] {alert.get('metric', 'unknown')}: "
            f"{alert.get('value', 'N/A')} (阈值: {alert.get('threshold', 'N/A')})\n"
            f"详情: {alert.get('detail', 'N/A')}\n"
            f"建议: {alert.get('suggested_action', 'N/A')}"
        )
        alert_messages.append(msg)

    if alert_messages:
        logger.warning(f"Critical alerts:\n" + "\n".join(alert_messages))

    # 在实际生产环境中，这里会调用飞书/邮件/微信等通知渠道
    # 当前版本记录日志并返回

    logger.info(f"Alert sent: {len(critical_alerts)} critical anomalies")

    return AlertNotifyOutput(alert_sent=len(critical_alerts) > 0)