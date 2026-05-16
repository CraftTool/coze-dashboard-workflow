"""
维度分析节点 - Agent节点
对数据进行分群、对比、漏斗、RFM 等多维度分析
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
from graphs.state import DimensionAnalyzeInput, DimensionAnalyzeOutput

logger = logging.getLogger(__name__)


def dimension_analyze_node(
    state: DimensionAnalyzeInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> DimensionAnalyzeOutput:
    """
    title: 维度分析
    desc: 对数据进行分群、对比、漏斗等多维度分析
    """
    ctx = runtime.context
    logger.info("Analyzing dimensions...")

    # 读取 LLM 配置文件
    workspace = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
    cfg_path = os.path.join(workspace, "config", "dimension_analyze_llm_cfg.json")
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
        model=model_cfg.get("model", "doubao-seed-2-0-lite-260215"),
        temperature=model_cfg.get("temperature", 0.3),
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
    dimensions = _extract_json_list(result_text)

    logger.info(f"Analyzed {len(dimensions)} dimensions")

    return DimensionAnalyzeOutput(dimensions=dimensions)


def _extract_json_list(text: str) -> list:
    """从 LLM 响应中提取 JSON 列表"""
    text = text.strip()
    try:
        result = json.loads(text)
        if isinstance(result, list):
            return result
        if isinstance(result, dict):
            return result.get("dimensions", [result])
        return []
    except json.JSONDecodeError:
        pass

    json_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if json_match:
        try:
            result = json.loads(json_match.group(1).strip())
            if isinstance(result, list):
                return result
            if isinstance(result, dict):
                return result.get("dimensions", [result])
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

    logger.warning("Failed to parse dimensions JSON")
    return []