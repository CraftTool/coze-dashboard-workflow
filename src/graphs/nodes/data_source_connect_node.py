"""
数据源连接节点 - Task节点
连接数据源，预览数据结构，自动发现表结构/字段类型/样本
"""
import json
import os
import logging
from typing import Optional
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context
from graphs.state import DataSourceConnectInput, DataSourceConnectOutput

logger = logging.getLogger(__name__)


def data_source_connect_node(
    state: DataSourceConnectInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> DataSourceConnectOutput:
    """
    title: 数据源连接
    desc: 连接数据源，预览数据结构，自动发现表结构/字段类型/样本数据
    """
    ctx = runtime.context
    logger.info(f"Connecting to data source: {state.conn_str}, scene: {state.business_scene}")

    conn_str: str = state.conn_str
    business_scene: str = state.business_scene

    # 如果用户提供了预定义的 schema 和 sample_data，直接使用
    if state.table_schema and state.sample_data:
        table_schema = state.table_schema
        sample_data = state.sample_data
        logger.info("Using pre-defined schema and sample data")
    else:
        # 根据连接信息自动构建基础 schema
        table_schema = _auto_discover_schema(conn_str, business_scene)
        sample_data = _generate_sample_data(table_schema)
        logger.info(f"Auto-discovered schema with {len(table_schema.get('tables', []))} tables")

    # 将样本数据转为文本表示
    raw_data = json.dumps(sample_data, ensure_ascii=False, indent=2)

    return DataSourceConnectOutput(
        table_schema=table_schema,
        sample_data=sample_data,
        raw_data=raw_data,
    )


def _auto_discover_schema(conn_str: str, business_scene: str) -> dict:
    """
    根据连接信息和业务场景自动推断表结构
    实际生产环境中会连接数据库/CSV/API 获取真实结构
    """
    # 基础 schema 结构
    schema: dict = {
        "data_source": conn_str,
        "business_scene": business_scene,
        "tables": [],
    }

    conn_lower: str = conn_str.lower()

    # 电商场景
    if "sales" in conn_lower or "shop" in conn_lower or "order" in conn_lower or "电商" in business_scene:
        schema["tables"] = [
            {
                "name": "orders",
                "rows": 50000,
                "columns": [
                    {"name": "order_id", "type": "int", "pk": True},
                    {"name": "user_id", "type": "int"},
                    {"name": "amount", "type": "decimal(10,2)"},
                    {"name": "status", "type": "varchar", "enum": ["paid", "shipped", "completed", "refunded"]},
                    {"name": "created_at", "type": "datetime"},
                    {"name": "product_id", "type": "int"},
                    {"name": "quantity", "type": "int"},
                ],
            },
            {
                "name": "users",
                "rows": 10000,
                "columns": [
                    {"name": "user_id", "type": "int", "pk": True},
                    {"name": "city", "type": "varchar"},
                    {"name": "register_date", "type": "date"},
                    {"name": "age_group", "type": "varchar"},
                ],
            },
        ]
    # 通用场景
    else:
        schema["tables"] = [
            {
                "name": "main_table",
                "rows": 10000,
                "columns": [
                    {"name": "id", "type": "int", "pk": True},
                    {"name": "name", "type": "varchar"},
                    {"name": "value", "type": "decimal(10,2)"},
                    {"name": "category", "type": "varchar"},
                    {"name": "created_at", "type": "datetime"},
                ],
            }
        ]

    return schema


def _generate_sample_data(schema: dict) -> list:
    """
    根据 schema 生成样本数据
    实际生产环境中会从数据源读取真实样本
    """
    sample_data: list = []

    for table in schema.get("tables", []):
        table_name: str = table.get("name", "table")
        columns: list = table.get("columns", [])

        # 生成 2 条样本
        for row_idx in range(2):
            row: dict = {}
            for col in columns:
                col_name: str = col.get("name", "field")
                col_type: str = col.get("type", "varchar")

                if col_type == "int":
                    row[col_name] = row_idx + 1 if col.get("pk") else (100 + row_idx)
                elif "decimal" in col_type or "float" in col_type or "double" in col_type:
                    row[col_name] = round(100.0 + row_idx * 50.0 + 0.5, 2)
                elif col_type == "datetime":
                    row[col_name] = f"2025-04-0{row_idx + 1} 10:30:00"
                elif col_type == "date":
                    row[col_name] = f"2025-04-0{row_idx + 1}"
                elif "enum" in col:
                    enum_vals: list = col.get("enum", ["active"])
                    row[col_name] = enum_vals[row_idx % len(enum_vals)]
                else:
                    row[col_name] = f"sample_{table_name}_{row_idx + 1}"

            sample_data.append(row)

    return sample_data