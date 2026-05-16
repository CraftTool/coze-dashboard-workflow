"""
Schema 分析节点 - Agent节点
分析数据，确定关键指标(KPI)、维度字段、时间粒度、业务上下文
"""
import json
import os
import logging
from typing import Any
from jinja2 import Template
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context
from coze_coding_dev_sdk import LLMClient
from langchain_core.messages import SystemMessage, HumanMessage
from graphs.state import SchemaAnalyzeInput, SchemaAnalyzeOutput

logger = logging.getLogger(__name__)


def schema_analyze_node(
    state: SchemaAnalyzeInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> SchemaAnalyzeOutput:
    """
    title: Schema 分析
    desc: 分析数据结构，确定KPI、维度、时间粒度和业务上下文
    """
    ctx = runtime.context
    logger.info("Analyzing schema...")

    # 读取 LLM 配置文件
    workspace = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
    cfg_path = os.path.join(workspace, "config", "schema_analyze_llm_cfg.json")
    with open(cfg_path, "r", encoding="utf-8") as f:
        llm_cfg: dict = json.load(f)

    model_cfg: dict = llm_cfg.get("config", {})
    sp_text: str = llm_cfg.get("sp", "")
    up_template: str = llm_cfg.get("up", "")

    # 渲染 up 模板
    template = Template(up_template)
    rendered_up = template.render(
        business_scene=state.business_scene,
        schema=state.table_schema,
        sample_data=state.sample_data,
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

    # 解析响应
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
    analysis_plan = _extract_json(result_text)

    logger.info(f"Analysis plan generated with {len(analysis_plan.get('kpis', []))} KPIs")

    return SchemaAnalyzeOutput(analysis_plan=analysis_plan)


def _extract_json(text: str) -> dict:
    """从 LLM 响应中提取 JSON"""
    import re

    # 尝试直接解析
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 查找 ```json ... ``` 块
    json_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if json_match:
        try:
            return json.loads(json_match.group(1).strip())
        except json.JSONDecodeError:
            pass

    # 查找第一个 { 到最后一个 }
    brace_match = re.search(r"\{[\s\S]*\}", text)
    if brace_match:
        try:
            return json.loads(brace_match.group())
        except json.JSONDecodeError:
            pass

    logger.warning("Failed to parse JSON from LLM response, returning default")
    return {
        "business_scene": "通用分析",
        "time_granularity": "daily",
        "kpis": [],
        "dimensions": [],
        "anomaly_rules": [],
    }