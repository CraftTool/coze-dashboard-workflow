"""
指标计算节点 - Agent节点
对数据进行汇总、聚合、比率、趋势计算
"""
import json
import os
import re
import logging
from typing import Any
from jinja2 import Template
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context
from coze_coding_dev_sdk import LLMClient
from langchain_core.messages import SystemMessage, HumanMessage
from graphs.state import MetricCalcInput, MetricCalcOutput

logger = logging.getLogger(__name__)


def metric_calc_node(
    state: MetricCalcInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> MetricCalcOutput:
    """
    title: 指标计算
    desc: 对数据进行汇总、聚合、比率、趋势计算
    """
    ctx = runtime.context
    logger.info("Calculating metrics...")

    # 读取 LLM 配置文件
    workspace = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
    cfg_path = os.path.join(workspace, "config", "metric_calc_llm_cfg.json")
    with open(cfg_path, "r", encoding="utf-8") as f:
        llm_cfg: dict = json.load(f)

    model_cfg: dict = llm_cfg.get("config", {})
    sp_text: str = llm_cfg.get("sp", "")
    up_template: str = llm_cfg.get("up", "")

    # 渲染 up 模板
    template = Template(up_template)
    rendered_up = template.render(
        cleaned_data=state.cleaned_data,
        analysis_plan=state.analysis_plan,
    )

    # 调用 LLM
    client = LLMClient(ctx=ctx)
    messages = [
        SystemMessage(content=sp_text),
        HumanMessage(content=rendered_up),
    ]

    response = client.invoke(
        messages=messages,
        model=model_cfg.get("model", "doubao-seed-2-0-pro-260215"),
        temperature=model_cfg.get("temperature", 0.2),
        max_completion_tokens=model_cfg.get("max_completion_tokens", 8192),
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
    result_json = _extract_json(result_text)
    metrics = result_json.get("metrics", []) if isinstance(result_json, dict) else result_json

    logger.info(f"Calculated {len(metrics)} metrics")

    return MetricCalcOutput(metrics=metrics)


def _extract_json(text: str) -> Any:
    """从 LLM 响应中提取 JSON"""
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    json_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if json_match:
        try:
            return json.loads(json_match.group(1).strip())
        except json.JSONDecodeError:
            pass

    brace_match = re.search(r"\{[\s\S]*\}", text)
    if brace_match:
        try:
            return json.loads(brace_match.group())
        except json.JSONDecodeError:
            pass

    bracket_match = re.search(r"\[[\s\S]*\]", text)
    if bracket_match:
        try:
            return json.loads(bracket_match.group())
        except json.JSONDecodeError:
            pass

    logger.warning("Failed to parse JSON from LLM response")
    return {"metrics": [], "summary": {}}