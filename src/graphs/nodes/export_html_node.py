"""
HTML 导出节点 - Task节点
将看板 HTML 上传到对象存储，返回可访问的看板 URL
"""
import os
import json
import logging
import datetime
from typing import Optional
from langchain_core.runnables import RunnableConfig
from langgraph.runtime import Runtime
from coze_coding_utils.runtime_ctx.context import Context
from coze_coding_dev_sdk.s3 import S3SyncStorage
from graphs.state import ExportHtmlInput, ExportHtmlOutput

logger = logging.getLogger(__name__)


def export_html_node(
    state: ExportHtmlInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> ExportHtmlOutput:
    """
    title: HTML 导出
    desc: 将看板 HTML 上传到对象存储，返回可访问的看板 URL
    """
    ctx = runtime.context
    dashboard_html: str = state.dashboard_html

    if not dashboard_html:
        logger.warning("Empty dashboard HTML, returning empty URL")
        return ExportHtmlOutput(dashboard_url="")

    logger.info(f"Exporting dashboard HTML, length: {len(dashboard_html)} chars")

    # 上传到对象存储
    dashboard_url = _upload_to_storage(dashboard_html)

    logger.info(f"Dashboard uploaded: {dashboard_url}")

    return ExportHtmlOutput(dashboard_url=dashboard_url)


def _upload_to_storage(html_content: str) -> str:
    """
    将 HTML 内容上传到 S3 对象存储
    返回可访问的签名 URL
    """
    try:
        # 初始化 S3 存储客户端
        storage = S3SyncStorage(
            endpoint_url=os.getenv("COZE_BUCKET_ENDPOINT_URL"),
            access_key="",
            secret_key="",
            bucket_name=os.getenv("COZE_BUCKET_NAME"),
            region="cn-beijing",
        )

        # 生成文件名
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        file_name = f"dashboard_{timestamp}.html"

        # 上传文件
        file_key = storage.upload_file(
            file_content=html_content.encode("utf-8"),
            file_name=file_name,
            content_type="text/html; charset=utf-8",
        )

        # 生成签名 URL（7天有效期）
        dashboard_url = storage.generate_presigned_url(
            key=file_key,
            expire_time=604800,  # 7天
        )

        return dashboard_url

    except Exception as e:
        logger.error(f"Failed to upload to S3: {e}")
        # 如果上传失败，返回空字符串
        return ""