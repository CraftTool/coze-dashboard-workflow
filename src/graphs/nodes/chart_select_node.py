"""
图表选型节点 - Agent节点
根据数据特征匹配最佳图表类型
"""
import json
import os
import re
import logging
from typing import Any
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context
from coze_coding_dev_sdk import LLMClient
from langchain_core.messages import SystemMessage, HumanMessage
from graphs.state import ChartSelectInput, ChartSelectOutput

logger = logging.getLogger(__name__)


def chart_select_node(
    state: ChartSelectInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> ChartSelectOutput:
    """
    title: 图表选型
    desc: 根据数据特征匹配最佳图表类型
    """
    ctx = runtime.context
    logger.info("Selecting chart types...")

    # 使用 LLM 进行图表选型
    sp_text: str = """# 角色定义
你是数据可视化专家，擅长根据数据特征匹配最佳图表类型。

# 图表选型规则
- 时间序列（日/周/月趋势）→ 折线图 (line)
- 分类对比 → 柱状图 (bar)
- 占比分布 → 饼图/环形图 (pie)
- 多分类趋势 → 堆叠面积图 (area)
- 漏斗转化 → 漏斗图 (funnel)
- 相关性 → 散点图 (scatter)
- 热力分布 → 热力图 (heatmap)
- 地理分布 → 地图 (map)

# 输出格式
仅返回 JSON 数组：
[
  {
    "id": "chart-1",
    "title": "图表标题",
    "type": "line|bar|pie|area|funnel|scatter|heatmap|map",
    "data_source": "metrics|dimensions",
    "data_key": "数据中的key",
    "description": "图表描述"
  }
]"""

    up_text: str = f"""请根据以下数据特征，选择合适的图表类型。

指标数据：
{json.dumps(state.metrics, ensure_ascii=False, indent=2)[:3000]}

维度数据：
{json.dumps(state.dimensions, ensure_ascii=False, indent=2)[:3000]}

异常数据：
{json.dumps(state.anomalies, ensure_ascii=False, indent=2)[:2000]}

分析计划：
{json.dumps(state.analysis_plan, ensure_ascii=False, indent=2)[:2000]}

请输出图表规格 JSON 数组。"""

    client = LLMClient(ctx=ctx)
    messages = [
        SystemMessage(content=sp_text),
        HumanMessage(content=up_text),
    ]

    response = client.invoke(
        messages=messages,
        model="doubao-seed-2-0-lite-260215",
        temperature=0.2,
        max_completion_tokens=4096,
    )

    content = response.content
    if isinstance(content, list):
        text_parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                text_parts.append(item.get("text", ""))
            elif isinstance(item, str):
                text_parts.append(item)
        result_text = " ".join(text_parts)
    else:
        result_text = str(content)

    # 提取 JSON
    chart_specs = _extract_chart_specs(result_text)

    logger.info(f"Selected {len(chart_specs)} chart types")

    return ChartSelectOutput(chart_specs=chart_specs)


def _extract_chart_specs(text: str) -> list:
    """从 LLM 响应中提取图表规格"""
    text = text.strip()
    try:
        result = json.loads(text)
        if isinstance(result, list):
            return result
        return []
    except json.JSONDecodeError:
        pass

    json_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if json_match:
        try:
            result = json.loads(json_match.group(1).strip())
            if isinstance(result, list):
                return result
        except json.JSONDecodeError:
            pass

    bracket_match = re.search(r"\[[\s\S]*\]", text)
    if bracket_match:
        try:
            result = json.loads(bracket_match.group())
            if isinstance(result, list):
                return result
        except json.JSONDecodeError:
            pass

    # 默认图表规格
    logger.warning("Failed to parse chart specs, using defaults")
    return [
        {"id": "chart-gmv-trend", "title": "GMV趋势", "type": "line", "data_source": "metrics"},
        {"id": "chart-city", "title": "城市分布", "type": "bar", "data_source": "dimensions"},
        {"id": "chart-funnel", "title": "订单漏斗", "type": "funnel", "data_source": "dimensions"},
        {"id": "chart-refund", "title": "退款原因", "type": "pie", "data_source": "dimensions"},
        {"id": "chart-heatmap", "title": "活跃时段", "type": "heatmap", "data_source": "dimensions"},
    ]