"""
AI 数据看板自动构建工作流 - 状态定义
包含全局状态、图出入参、11个节点独立的出入参定义
"""
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field


# ============================================================
# 全局状态（LangGraph 自动合并节点输出）
# ============================================================
class GlobalState(BaseModel):
    """全局过程状态"""
    conn_str: str = Field(default="", description="数据源连接信息")
    business_scene: str = Field(default="", description="看板主题/业务场景")
    table_schema: dict = Field(default={}, description="数据源表结构")
    sample_data: list = Field(default=[], description="样本数据")
    analysis_plan: dict = Field(default={}, description="分析计划")
    raw_data: str = Field(default="", description="原始数据文本")
    cleaned_data: str = Field(default="", description="清洗后的数据")
    clean_stats: dict = Field(default={}, description="清洗统计")
    metrics: list = Field(default=[], description="指标计算结果")
    dimensions: list = Field(default=[], description="维度分析结果")
    anomalies: list = Field(default=[], description="异常检测结果")
    alert_sent: bool = Field(default=False, description="是否已发送告警")
    chart_specs: list = Field(default=[], description="图表规格")
    dashboard_html: str = Field(default="", description="看板HTML内容")
    dashboard_url: str = Field(default="", description="看板访问URL")


# ============================================================
# 工作流输入 / 输出
# ============================================================
class GraphInput(BaseModel):
    """工作流的输入"""
    conn_str: str = Field(..., description="数据源连接信息，如数据库URL/CSV路径/API地址")
    business_scene: str = Field(..., description="看板主题/业务场景，如'电商销售分析'")
    table_schema: Optional[dict] = Field(default=None, description="可选的预定义表结构（如不提供则自动发现）")
    sample_data: Optional[list] = Field(default=None, description="可选的预定义样本数据")


class GraphOutput(BaseModel):
    """工作流的输出"""
    dashboard_url: str = Field(..., description="看板访问URL")
    alerts: list = Field(default=[], description="异常告警列表")
    stats: dict = Field(default={}, description="数据统计摘要")
    alert_sent: bool = Field(default=False, description="是否已发送告警通知")


# ============================================================
# 节点 ① data_source_connect - 数据源连接
# ============================================================
class DataSourceConnectInput(BaseModel):
    """数据源连接节点的输入"""
    conn_str: str = Field(..., description="数据源连接信息")
    business_scene: str = Field(..., description="看板主题/业务场景")
    table_schema: Optional[dict] = Field(default=None, description="可选的预定义表结构")
    sample_data: Optional[list] = Field(default=None, description="可选的预定义样本数据")


class DataSourceConnectOutput(BaseModel):
    """数据源连接节点的输出"""
    table_schema: dict = Field(..., description="数据源表结构")
    sample_data: list = Field(..., description="样本数据")
    raw_data: str = Field(default="", description="原始数据文本表示")


# ============================================================
# 节点 ② schema_analyze - Schema 分析（Agent）
# ============================================================
class SchemaAnalyzeInput(BaseModel):
    """Schema分析节点的输入"""
    table_schema: dict = Field(..., description="数据源表结构")
    sample_data: list = Field(..., description="样本数据")
    business_scene: str = Field(..., description="看板主题/业务场景")


class SchemaAnalyzeOutput(BaseModel):
    """Schema分析节点的输出"""
    analysis_plan: dict = Field(..., description="分析计划，含KPI、维度、异常规则等")


# ============================================================
# 节点 ③ data_clean - 数据清洗（Agent）
# ============================================================
class DataCleanInput(BaseModel):
    """数据清洗节点的输入"""
    raw_data: str = Field(..., description="原始数据文本")
    analysis_plan: dict = Field(..., description="分析计划")


class DataCleanOutput(BaseModel):
    """数据清洗节点的输出"""
    cleaned_data: str = Field(..., description="清洗后的数据")
    clean_stats: dict = Field(default={}, description="清洗统计信息")


# ============================================================
# 节点 ④ metric_calc - 指标计算（Agent）
# ============================================================
class MetricCalcInput(BaseModel):
    """指标计算节点的输入"""
    cleaned_data: str = Field(..., description="清洗后的数据")
    analysis_plan: dict = Field(..., description="分析计划")


class MetricCalcOutput(BaseModel):
    """指标计算节点的输出"""
    metrics: list = Field(..., description="指标计算结果列表")


# ============================================================
# 节点 ⑤ dimension_analyze - 维度分析（Agent）
# ============================================================
class DimensionAnalyzeInput(BaseModel):
    """维度分析节点的输入"""
    cleaned_data: str = Field(..., description="清洗后的数据")
    analysis_plan: dict = Field(..., description="分析计划")


class DimensionAnalyzeOutput(BaseModel):
    """维度分析节点的输出"""
    dimensions: list = Field(..., description="维度分析结果列表")


# ============================================================
# 节点 ⑥ anomaly_detect - 异常检测（Agent）
# ============================================================
class AnomalyDetectInput(BaseModel):
    """异常检测节点的输入"""
    cleaned_data: str = Field(..., description="清洗后的数据")
    analysis_plan: dict = Field(..., description="分析计划")


class AnomalyDetectOutput(BaseModel):
    """异常检测节点的输出"""
    anomalies: list = Field(..., description="异常检测结果列表")


# ============================================================
# 节点 ⑦ anomaly_judge - 异常严重度判断（Condition）
# ============================================================
class AnomalyJudgeInput(BaseModel):
    """异常判断节点的输入"""
    anomalies: list = Field(..., description="异常检测结果列表")


class AnomalyJudgeOutput(BaseModel):
    """异常判断节点的输出"""
    has_critical: bool = Field(default=False, description="是否存在严重异常")
    branch: str = Field(default="跳过告警", description="分支选择结果")


# ============================================================
# 节点 ⑧ alert_notify - 告警通知（Agent）
# ============================================================
class AlertNotifyInput(BaseModel):
    """告警通知节点的输入"""
    anomalies: list = Field(..., description="异常检测结果列表")


class AlertNotifyOutput(BaseModel):
    """告警通知节点的输出"""
    alert_sent: bool = Field(..., description="是否已发送告警通知")


# ============================================================
# 节点 ⑨ chart_select - 图表选型（Agent）
# ============================================================
class ChartSelectInput(BaseModel):
    """图表选型节点的输入"""
    metrics: list = Field(..., description="指标计算结果")
    dimensions: list = Field(..., description="维度分析结果")
    anomalies: list = Field(..., description="异常检测结果")
    analysis_plan: dict = Field(..., description="分析计划")


class ChartSelectOutput(BaseModel):
    """图表选型节点的输出"""
    chart_specs: list = Field(..., description="图表规格列表")


# ============================================================
# 节点 ⑩ dashboard_gen - 看板生成（Agent）
# ============================================================
class DashboardGenInput(BaseModel):
    """看板生成节点的输入"""
    chart_specs: list = Field(..., description="图表规格列表")
    analysis_plan: dict = Field(..., description="分析计划")
    metrics: list = Field(..., description="指标计算结果")
    dimensions: list = Field(..., description="维度分析结果")
    anomalies: list = Field(..., description="异常检测结果")


class DashboardGenOutput(BaseModel):
    """看板生成节点的输出"""
    dashboard_html: str = Field(..., description="看板HTML内容")


# ============================================================
# 节点 ⑪ export_html - HTML导出（Task）
# ============================================================
class ExportHtmlInput(BaseModel):
    """HTML导出节点的输入"""
    dashboard_html: str = Field(..., description="看板HTML内容")


class ExportHtmlOutput(BaseModel):
    """HTML导出节点的输出"""
    dashboard_url: str = Field(..., description="看板访问URL")