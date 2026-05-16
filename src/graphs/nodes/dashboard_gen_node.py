"""
看板生成节点 - Agent节点
生成完整看板 HTML，使用 ECharts CDN + 内联 CSS/JS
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
from graphs.state import DashboardGenInput, DashboardGenOutput

logger = logging.getLogger(__name__)


def dashboard_gen_node(
    state: DashboardGenInput,
    config: RunnableConfig,
    runtime: Runtime[Context],
) -> DashboardGenOutput:
    """
    title: 看板生成
    desc: 生成完整看板 HTML，ECharts CDN + 内联 CSS/JS
    """
    ctx = runtime.context
    logger.info("Generating dashboard HTML...")

    # 读取 LLM 配置文件
    workspace = os.getenv("COZE_WORKSPACE_PATH", "/workspace/projects")
    cfg_path = os.path.join(workspace, "config", "dashboard_gen_llm_cfg.json")
    with open(cfg_path, "r", encoding="utf-8") as f:
        llm_cfg: dict = json.load(f)

    model_cfg: dict = llm_cfg.get("config", {})
    sp_text: str = llm_cfg.get("sp", "")
    up_template: str = llm_cfg.get("up", "")

    # 渲染 up 模板
    template = Template(up_template)
    rendered_up = template.render(
        chart_specs=state.chart_specs,
        analysis_plan=state.analysis_plan,
        metrics=state.metrics,
        dimensions=state.dimensions,
        anomalies=state.anomalies,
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
        temperature=model_cfg.get("temperature", 0.3),
        max_completion_tokens=model_cfg.get("max_completion_tokens", 16384),
    )

    content = response.content
    if isinstance(content, list):
        text_parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                text_parts.append(item.get("text", ""))
            elif isinstance(item, str):
                text_parts.append(item)
        dashboard_html = " ".join(text_parts)
    else:
        dashboard_html = str(content)

    # 清理 markdown 代码块标记
    dashboard_html = re.sub(r"^```html\s*", "", dashboard_html)
    dashboard_html = re.sub(r"\s*```$", "", dashboard_html)
    dashboard_html = dashboard_html.strip()

    # 确保 HTML 包含 ECharts CDN
    if "echarts" not in dashboard_html:
        dashboard_html = _build_fallback_dashboard(state)

    logger.info(f"Dashboard HTML generated, length: {len(dashboard_html)} chars")

    return DashboardGenOutput(dashboard_html=dashboard_html)


def _build_fallback_dashboard(state: DashboardGenInput) -> str:
    """构建备用看板 HTML"""
    metrics = state.metrics or []
    dimensions = state.dimensions or []
    anomalies = state.anomalies or []
    chart_specs = state.chart_specs or []

    # 提取汇总数据
    summary = {}
    if metrics and isinstance(metrics[0], dict):
        summary = metrics[0].get("summary", {})

    # 构建 KPI 卡片
    kpi_cards = ""
    kpi_items = [
        ("💰 总GMV", summary.get("total_gmv", "¥0"), "up"),
        ("📦 总订单", str(summary.get("total_orders", 0)), "up"),
        ("👤 活跃用户", str(summary.get("active_users", 0)), "down"),
        ("📊 客单价", summary.get("avg_order_value", "¥0"), "up"),
        ("🔄 退款率", summary.get("refund_rate", "0%"), "down"),
    ]
    for title, value, trend in kpi_items:
        color = "#2ed573" if trend == "up" else "#ff4757"
        arrow = "↑" if trend == "up" else "↓"
        kpi_cards += f"""
    <div class="card">
      <div class="card-header">{title}</div>
      <div class="card-value">{value}</div>
      <div style="color: {color};">{arrow} 环比</div>
    </div>"""

    # 构建告警条
    alert_bar = ""
    critical_alerts = [a for a in anomalies if isinstance(a, dict) and a.get("severity") == "critical"]
    if critical_alerts:
        alert_items = " | ".join(
            f"🚨 [{a.get('severity','').upper()}] {a.get('metric','')}: {a.get('value','')}"
            for a in critical_alerts[:3]
        )
        alert_bar = f"""
    <div class="full-width alert-bar">
      {alert_items}
    </div>"""

    # 构建图表容器
    chart_containers = ""
    for spec in chart_specs[:6]:
        chart_id = spec.get("id", f"chart-{chart_specs.index(spec)}")
        title = spec.get("title", "图表")
        chart_type = spec.get("type", "bar")
        width_class = "full-width" if chart_type in ("line", "area", "heatmap", "map") else "half-width"
        chart_containers += f"""
    <div class="card {width_class}">
      <div class="card-header">{title}</div>
      <div id="{chart_id}" class="chart-container"></div>
    </div>"""

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>📊 数据看板</title>
  <script src="https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js"></script>
  <style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }}
    .dashboard {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; padding: 24px; background: #0f1923; min-height: 100vh; }}
    .card {{ background: #1a2332; border-radius: 12px; padding: 16px; box-shadow: 0 4px 6px rgba(0,0,0,0.3); }}
    .card-header {{ color: #8b95a5; font-size: 14px; margin-bottom: 8px; }}
    .card-value {{ color: #fff; font-size: 32px; font-weight: bold; }}
    .full-width {{ grid-column: span 3; }}
    .half-width {{ grid-column: span 1; }}
    .alert-bar {{ background: linear-gradient(90deg, #ff4757, #ff6b81); border-radius: 8px; padding: 12px 16px; color: #fff; font-weight: bold; grid-column: span 3; }}
    .chart-container {{ width: 100%; height: 300px; }}
    .light {{ background: #f5f6fa; }}
    .light .card {{ background: #fff; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }}
    .light .card-header {{ color: #666; }}
    .light .card-value {{ color: #333; }}
    @media (max-width: 768px) {{ .dashboard {{ grid-template-columns: 1fr; }} .full-width, .half-width {{ grid-column: span 1; }} }}
  </style>
</head>
<body>
  <div class="dashboard">
    {alert_bar}
    {kpi_cards}
    {chart_containers}
  </div>
  <script>
    var charts = {{}};
    document.querySelectorAll('.chart-container').forEach(function(el) {{
      charts[el.id] = echarts.init(el);
    }});
    // 自动刷新
    setInterval(function() {{ location.reload(); }}, 300000);
  </script>
</body>
</html>"""
    return html