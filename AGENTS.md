## 项目概述
- **名称**: AI 数据看板自动构建工作流
- **功能**: 输入数据源连接信息和业务场景，自动完成数据连接、Schema分析、数据清洗、指标计算、维度分析、异常检测、图表选型、看板HTML生成，最终输出可访问的看板URL

### 节点清单
| 节点名 | 文件位置 | 类型 | 功能描述 | 分支逻辑 | 配置文件 |
|-------|---------|------|---------|---------|---------|
| data_source_connect | `nodes/data_source_connect_node.py` | task | 连接数据源，预览数据结构，自动发现表结构/字段类型/样本 | - | - |
| schema_analyze | `nodes/schema_analyze_node.py` | agent | 分析数据结构，确定KPI、维度、时间粒度、业务上下文 | - | `config/schema_analyze_llm_cfg.json` |
| data_clean | `nodes/data_clean_node.py` | agent | 数据清洗：缺失值、异常值、格式标准化、去重 | - | `config/data_clean_llm_cfg.json` |
| metric_calc | `nodes/metric_calc_node.py` | agent | 指标计算：汇总、聚合、比率、趋势 | - | `config/metric_calc_llm_cfg.json` |
| dimension_analyze | `nodes/dimension_analyze_node.py` | agent | 维度分析：分群、对比、漏斗、RFM | - | `config/dimension_analyze_llm_cfg.json` |
| anomaly_detect | `nodes/anomaly_detect_node.py` | agent | 异常检测：统计异常、趋势异常、规则异常 | - | `config/anomaly_detect_llm_cfg.json` |
| anomaly_judge | `nodes/anomaly_judge_node.py` | condition | 检查异常中是否有critical级别 | "发送告警"→alert_notify, "跳过告警"→chart_select | - |
| alert_notify | `nodes/alert_notify_node.py` | agent | 根据异常生成告警通知 | - | - |
| chart_select | `nodes/chart_select_node.py` | agent | 根据数据特征匹配最佳图表类型 | - | - |
| dashboard_gen | `nodes/dashboard_gen_node.py` | agent | 生成完整看板HTML（ECharts CDN + 内联CSS/JS） | - | `config/dashboard_gen_llm_cfg.json` |
| export_html | `nodes/export_html_node.py` | task | HTML上传到对象存储，返回可访问URL | - | - |

**类型说明**: task(task节点) / agent(大模型) / condition(条件分支)

## 子图清单
无子图（工作流为有向无环图DAG）

## 技能使用
- 节点`schema_analyze`使用LLM技能（doubao-seed-2-0-pro-260215）
- 节点`data_clean`使用LLM技能（doubao-seed-2-0-lite-260215）
- 节点`metric_calc`使用LLM技能（doubao-seed-2-0-pro-260215）
- 节点`dimension_analyze`使用LLM技能（doubao-seed-2-0-lite-260215）
- 节点`anomaly_detect`使用LLM技能（doubao-seed-2-0-pro-260215）
- 节点`chart_select`使用LLM技能（doubao-seed-2-0-lite-260215）
- 节点`dashboard_gen`使用LLM技能（doubao-seed-2-0-pro-260215）
- 节点`export_html`使用对象存储技能（S3SyncStorage）

## 工作流拓扑
```
data_source_connect → schema_analyze → data_clean → (metric_calc, dimension_analyze, anomaly_detect) [3路并行]
→ anomaly_judge → (alert_notify [条件: critical>0] | 跳过) → chart_select → dashboard_gen → export_html → END
```