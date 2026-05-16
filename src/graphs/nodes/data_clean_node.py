"""
数据清洗节点 - Agent节点
对数据进行缺失值处理、异常值处理、格式标准化、去重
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
from graphs.state import DataCleanInput, DataCleanOutput

logger = logging.getLogger(__name__)


def data_clean_node(
    state: DataCleanInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> DataCleanOutput:
    """
    title: 数据清洗
    desc: 对数据进行缺失值处理、异常值处理、格式标准化、去重
    """
    ctx = runtime.context
    logger.info("Cleaning data...")

    # 读取 LLM 配置文件
    workspace = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
    cfg_path = os.path.join(workspace, "config", "data_clean_llm_cfg.json")
    with open(cfg_path, "r", encoding="utf-8") as f:
        llm_cfg: dict = json.load(f)

    model_cfg: dict = llm_cfg.get("config", {})
    sp_text: str = llm_cfg.get("sp", "")
    up_template: str = llm_cfg.get("up", "")

    # 渲染 up 模板
    template = Template(up_template)
    rendered_up = template.render(
        raw_data=state.raw_data,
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
        temperature=model_cfg.get("temperature", 0.1),
        max_completion_tokens=model_cfg.get("max_completion_tokens", 4096),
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

    # 分离清洗后的数据和清洗统计
    cleaned_data, clean_stats = _parse_clean_result(result_text)

    logger.info(f"Data cleaned: {clean_stats.get('total_cleaned', 0)} items processed")

    return DataCleanOutput(
        cleaned_data=cleaned_data,
        clean_stats=clean_stats,
    )


def _parse_clean_result(text: str) -> tuple:
    """解析清洗结果，分离数据和统计"""
    # 尝试提取 JSON 统计
    json_match = re.search(r"\{[^}]*\"[^}]*\}", text)
    clean_stats: dict = {"missing_filled": 0, "outliers_removed": 0, "duplicates_removed": 0}

    if json_match:
        try:
            stats = json.loads(json_match.group())
            if isinstance(stats, dict):
                clean_stats = stats
        except json.JSONDecodeError:
            pass

    # 移除 JSON 统计部分，剩余为清洗后的数据
    cleaned = text
    if json_match:
        cleaned = text[: json_match.start()].strip()

    if not cleaned:
        cleaned = text

    return cleaned, clean_stats