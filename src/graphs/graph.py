"""
AI 数据看板自动构建工作流 - 主图编排
11 个节点：数据源连接 → Schema分析 → 4路并行(清洗/指标/维度/异常) → 异常判断 → 告警 → 图表选型 → 看板生成 → HTML导出
"""
import logging
from langgraph.graph import StateGraph, END
from graphs.state import (
    GlobalState,
    GraphInput,
    GraphOutput,
    AnomalyJudgeInput,
    AnomalyJudgeOutput,
)

# 导入所有节点函数
from graphs.nodes.data_source_connect_node import data_source_connect_node
from graphs.nodes.schema_analyze_node import schema_analyze_node
from graphs.nodes.data_clean_node import data_clean_node
from graphs.nodes.metric_calc_node import metric_calc_node
from graphs.nodes.dimension_analyze_node import dimension_analyze_node
from graphs.nodes.anomaly_detect_node import anomaly_detect_node
from graphs.nodes.anomaly_judge_node import anomaly_judge_node
from graphs.nodes.alert_notify_node import alert_notify_node
from graphs.nodes.chart_select_node import chart_select_node
from graphs.nodes.dashboard_gen_node import dashboard_gen_node
from graphs.nodes.export_html_node import export_html_node

logger = logging.getLogger(__name__)


# ============================================================
# 条件分支函数：异常严重度判断
# ============================================================
def should_alert(state: AnomalyJudgeOutput) -> str:
    """
    title: 是否需要告警
    desc: 根据异常严重度判断是否需要发送告警
    """
    return state.branch


# ============================================================
# 构建状态图
# ============================================================
builder = StateGraph(
    GlobalState,
    input_schema=GraphInput,
    output_schema=GraphOutput,
)

# ============================================================
# 添加所有节点
# ============================================================

# ① 数据源连接 (Task)
builder.add_node("data_source_connect", data_source_connect_node)

# ② Schema 分析 (Agent - pro)
builder.add_node(
    "schema_analyze",
    schema_analyze_node,
    metadata={"llm_cfg": "config/schema_analyze_llm_cfg.json"},
)

# ③ 数据清洗 (Agent - lite)
builder.add_node(
    "data_clean",
    data_clean_node,
    metadata={"llm_cfg": "config/data_clean_llm_cfg.json"},
)

# ④ 指标计算 (Agent - pro)
builder.add_node(
    "metric_calc",
    metric_calc_node,
    metadata={"llm_cfg": "config/metric_calc_llm_cfg.json"},
)

# ⑤ 维度分析 (Agent - lite)
builder.add_node(
    "dimension_analyze",
    dimension_analyze_node,
    metadata={"llm_cfg": "config/dimension_analyze_llm_cfg.json"},
)

# ⑥ 异常检测 (Agent - pro)
builder.add_node(
    "anomaly_detect",
    anomaly_detect_node,
    metadata={"llm_cfg": "config/anomaly_detect_llm_cfg.json"},
)

# ⑦ 异常严重度判断 (Condition)
builder.add_node("anomaly_judge", anomaly_judge_node)

# ⑧ 告警通知 (Agent)
builder.add_node("alert_notify", alert_notify_node)

# ⑨ 图表选型 (Agent)
builder.add_node("chart_select", chart_select_node)

# ⑩ 看板生成 (Agent - pro)
builder.add_node(
    "dashboard_gen",
    dashboard_gen_node,
    metadata={"llm_cfg": "config/dashboard_gen_llm_cfg.json"},
)

# ⑪ HTML 导出 (Task)
builder.add_node("export_html", export_html_node)


# ============================================================
# 设置入口点
# ============================================================
builder.set_entry_point("data_source_connect")


# ============================================================
# 添加边 - 主流程
# ============================================================

# ① → ②
builder.add_edge("data_source_connect", "schema_analyze")

# ② → ③ (先清洗)
builder.add_edge("schema_analyze", "data_clean")

# ③ → ④⑤⑥ (3路并行：指标计算 / 维度分析 / 异常检测)
builder.add_edge("data_clean", "metric_calc")
builder.add_edge("data_clean", "dimension_analyze")
builder.add_edge("data_clean", "anomaly_detect")

# ④⑤⑥ → ⑦ (汇聚：3个并行节点都完成后进入异常判断)
# 使用列表汇聚，LangGraph 会自动等待所有上游完成
builder.add_edge(["metric_calc", "dimension_analyze", "anomaly_detect"], "anomaly_judge")


# ============================================================
# 条件分支：异常严重度判断
# ============================================================
builder.add_conditional_edges(
    source="anomaly_judge",
    path=should_alert,
    path_map={
        "发送告警": "alert_notify",
        "跳过告警": "chart_select",
    },
)


# ============================================================
# 后续流程
# ============================================================

# ⑧ → ⑨ (告警后继续图表选型)
builder.add_edge("alert_notify", "chart_select")

# ⑨ → ⑩ → ⑪ → END
builder.add_edge("chart_select", "dashboard_gen")
builder.add_edge("dashboard_gen", "export_html")
builder.add_edge("export_html", END)


# ============================================================
# 编译图
# ============================================================
main_graph = builder.compile()

logger.info("Dashboard workflow graph compiled successfully")
print("✅ AI 数据看板自动构建工作流已编译完成")
print(f"   节点数: 11")
print(f"   入口: data_source_connect")
print(f"   出口: export_html → dashboard_url")