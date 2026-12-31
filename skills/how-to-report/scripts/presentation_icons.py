"""Bounded discovery of independently extracted user PPT vector icons + 82-icon semantic registry & SVG renderer."""
from __future__ import annotations

import copy
import difflib
from functools import lru_cache
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from report_ppt import TemplateInputError


# High-frequency LLM-guessed icon aliases -> verified canonical keys in SEMANTIC_ICONS
_COMMON_ICON_ALIASES: dict[str, str] = {
    "activity": "trend-up",
    "pulse": "trend-up",
    "trending-up": "trend-up",
    "trending-down": "trend-down",
    "analytics": "bar-chart",
    "chart": "bar-chart",
    "bar": "bar-chart",
    "line": "line-chart",
    "pie": "pie-chart",
    "donut": "donut-chart",
    "doughnut": "donut-chart",
    "dollar-sign": "dollar",
    "money": "dollar",
    "currency": "dollar",
    "users": "team",
    "people": "team",
    "user": "person",
    "check-circle": "check",
    "check-circle-2": "check",
    "shield-check": "shield",
    "alert": "warning",
    "alert-triangle": "warning",
    "alert-circle": "warning",
    "zap": "bolt",
    "lightning": "bolt",
    "file-text": "document",
    "file": "document",
    "folder": "document",
    "folder-open": "document",
    "doc": "document",
    "docs": "document",
    "book": "document",
    "books": "document",
    "clipboard": "task",
    "check-square": "task",
    "list": "task",
    "settings": "gear",
    "cog": "gear",
    "layers": "stack",
    "target": "bullseye",
    "award": "star",
    "trophy": "star",
    "sparkles": "star",
    "gauge": "dashboard",
    "speedometer": "dashboard",
    "cpu-chip": "cpu",
    "bot": "cpu",
    "robot": "cpu",
    "ai": "cpu",
    "bell": "warning",
    "shield-alert": "shield",
    "bus": "truck",
    "calendar-days": "calendar",
    "message": "comment",
    "message-square": "comment",
    "message-circle": "comment",
    "chat": "comment",
    "envelope": "mail",
}


ICON_ROOT = Path(__file__).resolve().parents[1] / "assets" / "templates" / "business-blue-v1" / "icons"

SEMANTIC_ICON_CATEGORIES = {
    "business": "业务与组织",
    "finance": "财务与交易",
    "analytics": "数据与分析",
    "tech": "系统与技术",
    "process": "流程与行动",
    "governance": "风控与决策",
    "strategy": "目标与策略",
    "ops": "物流、文档与沟通",
}

# 82 visually verified native vector icons (74 from PPT图标.pptx + 8 HTR flat IT-architecture vector icons).
# Format: semantic_key -> (source_key, category, label_cn, tuple_of_search_tags)
SEMANTIC_ICONS: dict[str, dict] = {
    # 1. Business & Org (10)
    "briefcase": {"source_key": "ppt-icons-p02-shape-38", "category": "business", "label_cn": "业务/项目", "tags": ("业务", "项目", "商机", "工作", "商业", "business", "project", "work")},
    "building": {"source_key": "ppt-icons-p03-shape-64", "category": "business", "label_cn": "企业/总部", "tags": ("企业", "公司", "总部", "园区", "机构", "客户", "enterprise", "company", "org")},
    "bank": {"source_key": "ppt-icons-p01-shape-82", "category": "business", "label_cn": "机构/治理", "tags": ("银行", "财政", "治理", "国企", "总部", "制度", "bank", "institution", "governance")},
    "store": {"source_key": "ppt-icons-p11-shape-11", "category": "business", "label_cn": "门店/渠道", "tags": ("门店", "渠道", "零售", "网点", "代理", "store", "channel", "retail")},
    "team": {"source_key": "ppt-icons-p08-shape-33", "category": "business", "label_cn": "团队/部门", "tags": ("团队", "部门", "协同", "组织", "人力", "群组", "team", "group", "department", "users", "people", "employees")},
    "person": {"source_key": "ppt-icons-p08-shape-51", "category": "business", "label_cn": "用户/责任人", "tags": ("用户", "个人", "负责人", "责任人", "员工", "角色", "person", "user", "owner")},
    "user-add": {"source_key": "ppt-icons-p08-shape-36", "category": "business", "label_cn": "拉新/扩编", "tags": ("拉新", "新增客户", "拓客", "扩编", "招募", "注册", "signup", "acquisition")},
    "id-card": {"source_key": "ppt-icons-p01-shape-117", "category": "business", "label_cn": "主体/一码通", "tags": ("主体", "一码通", "主数据", "资质", "身份", "核验", "identity", "kyc")},
    "school": {"source_key": "ppt-icons-p09-shape-79", "category": "business", "label_cn": "培训/成长", "tags": ("培训", "学习", "教培", "知识", "成长", "认证", "training", "education")},
    "home": {"source_key": "ppt-icons-p06-shape-9", "category": "business", "label_cn": "总览/主阵地", "tags": ("首页", "总览", "大盘", "主阵地", "home", "overview")},
    # 2. Finance & Commerce (8)
    "dollar": {"source_key": "ppt-icons-p01-shape-129", "category": "finance", "label_cn": "金额/成本", "tags": ("成本", "费用", "金额", "营收", "收入", "降本", "cost", "revenue", "money")},
    "coin": {"source_key": "ppt-icons-p07-shape-51", "category": "finance", "label_cn": "预算/利润", "tags": ("预算", "利润", "收益", "回款", "立项", "投入", "budget", "profit", "roi", "coin", "coins", "points")},
    "wallet": {"source_key": "ppt-icons-p01-shape-83", "category": "finance", "label_cn": "资金/现金流", "tags": ("资金", "现金流", "账户", "付款", "余额", "wallet", "cash", "fund")},
    "card": {"source_key": "ppt-icons-p08-shape-25", "category": "finance", "label_cn": "结算/支付", "tags": ("结算", "支付", "开票", "交易", "收单", "payment", "settlement", "billing")},
    "receipt": {"source_key": "ppt-icons-p09-shape-39", "category": "finance", "label_cn": "账单/凭证", "tags": ("账单", "发票", "单据", "凭证", "核销", "对账", "invoice", "receipt", "voucher")},
    "cart": {"source_key": "ppt-icons-p10-shape-42", "category": "finance", "label_cn": "采购/订单", "tags": ("采购", "订单", "电商", "下单", "采买", "procurement", "order", "commerce")},
    "bag": {"source_key": "ppt-icons-p07-shape-10", "category": "finance", "label_cn": "商品/销售", "tags": ("商品", "销售", "消费", "客单", "转化", "sales", "product", "bag")},
    "tag": {"source_key": "ppt-icons-p07-shape-9", "category": "finance", "label_cn": "定价/标签", "tags": ("定价", "价格", "标签", "促销", "分层", "pricing", "tag", "discount")},
    # 3. Data & Analytics (9)
    "bar-chart": {"source_key": "ppt-icons-p04-shape-13", "category": "analytics", "label_cn": "对比/规模", "tags": ("对比", "规模", "排名", "柱图", "指标", "统计", "compare", "metrics", "ranking")},
    "line-chart": {"source_key": "ppt-icons-p11-shape-49", "category": "analytics", "label_cn": "趋势/波动", "tags": ("趋势", "走势", "周期", "波动", "曲线", "trend", "timeseries")},
    "pie-chart": {"source_key": "ppt-icons-p09-shape-11", "category": "analytics", "label_cn": "占比/份额", "tags": ("占比", "份额", "构成", "比例", "结构", "share", "composition", "mix")},
    "donut-chart": {"source_key": "ppt-icons-p04-shape-11", "category": "analytics", "label_cn": "达成/覆盖率", "tags": ("达成率", "覆盖率", "进度", "完成率", "占比", "coverage", "rate")},
    "trend-up": {"source_key": "ppt-icons-p11-shape-68", "category": "analytics", "label_cn": "增长/提效", "tags": ("增长", "提升", "提效", "上扬", "增收", "增效", "growth", "increase", "up", "arrow-up", "upward")},
    "trend-down": {"source_key": "ppt-icons-p11-shape-70", "category": "analytics", "label_cn": "下降/折损", "tags": ("下降", "流失", "折损", "降耗", "收缩", "压缩", "drop", "churn", "decrease", "arrow-down", "downward")},
    "filter": {"source_key": "ppt-icons-p04-shape-55", "category": "analytics", "label_cn": "漏斗/清洗", "tags": ("漏斗", "清洗", "筛选", "转化", "过滤", "funnel", "clean", "conversion")},
    "dashboard": {"source_key": "ppt-icons-p01-shape-145", "category": "analytics", "label_cn": "监控/效能", "tags": ("监控", "看板", "效能", "性能", "时效", "响应", "dashboard", "performance", "monitor", "gauge", "meter", "speed")},
    "sigma": {"source_key": "ppt-icons-p05-shape-120", "category": "analytics", "label_cn": "汇总/测算", "tags": ("汇总", "测算", "公式", "合计", "核算", "模型", "formula", "total", "calc")},
    # 4. Tech, Cloud & Infra (19)
    "cloud": {"source_key": "ppt-icons-p12-shape-47", "category": "tech", "label_cn": "云平台/SaaS", "tags": ("云", "云平台", "云端", "saas", "托管", "cloud")},
    "cloud-up": {"source_key": "ppt-icons-p03-shape-5", "category": "tech", "label_cn": "发布/上云", "tags": ("发布", "上云", "部署", "上传", "割接", "deploy", "release", "upload")},
    "cloud-check": {"source_key": "ppt-icons-p03-shape-9", "category": "tech", "label_cn": "校验/同步完成", "tags": ("校验", "核验通过", "同步完成", "云校验", "verified", "synced")},
    "server": {"source_key": "ppt-icons-p03-shape-68", "category": "tech", "label_cn": "服务器/主机", "tags": ("服务器", "主机", "中台", "机柜", "节点", "应用服", "server", "host", "node")},
    "database": {"source_key": "htr-icons-database", "category": "tech", "label_cn": "数据库/关系库", "tags": ("数据库", "主库", "数据湖", "数仓", "存储", "关系库", "mysql", "postgres", "oracle", "database", "db", "storage")},
    "firewall": {"source_key": "htr-icons-firewall", "category": "tech", "label_cn": "防火墙/WAF", "tags": ("防火墙", "waf", "边界防护", "隔离墙", "dmz", "安全网关", "firewall", "perimeter")},
    "load-balancer": {"source_key": "htr-icons-load-balancer", "category": "tech", "label_cn": "负载均衡/分流", "tags": ("负载均衡", "slb", "nginx", "流量分发", "入口分流", "load-balancer", "lb", "balancer", "ingress")},
    "api-gateway": {"source_key": "htr-icons-api-gateway", "category": "tech", "label_cn": "API网关/总线", "tags": ("api网关", "接口网关", "服务总线", "esb", "统一入口", "api-gateway", "apigw", "proxy")},
    "external-app": {"source_key": "htr-icons-external-app", "category": "tech", "label_cn": "外部应用/第三方", "tags": ("外部应用", "第三方", "外部系统", "伙伴系统", "外部接入", "external-app", "external", "third-party")},
    "container": {"source_key": "htr-icons-container", "category": "tech", "label_cn": "容器/微服务", "tags": ("容器", "微服务", "docker", "k8s", "kubernetes", "pod", "集群服务", "container", "microservice")},
    "message-queue": {"source_key": "htr-icons-message-queue", "category": "tech", "label_cn": "消息队列/事件总线", "tags": ("消息队列", "事件总线", "异步队列", "kafka", "mq", "消息中间件", "message-queue", "queue", "event-bus")},
    "cache": {"source_key": "htr-icons-cache", "category": "tech", "label_cn": "缓存/高速内存", "tags": ("缓存", "高速内存", "redis", "cdn", "内存库", "cache", "memory")},
    "cpu": {"source_key": "ppt-icons-p07-shape-41", "category": "tech", "label_cn": "算力/AI引擎", "tags": ("引擎", "算法", "算力", "芯片", "智能", "规则引擎", "ai", "cpu", "engine")},
    "code": {"source_key": "ppt-icons-p03-shape-4", "category": "tech", "label_cn": "研发/API接口", "tags": ("研发", "开发", "接口", "代码", "协议", "api", "code", "dev")},
    "layers": {"source_key": "ppt-icons-p06-shape-48", "category": "tech", "label_cn": "架构/分层", "tags": ("架构", "分层", "平台", "底座", "栈", "体系", "architecture", "layers", "stack")},
    "device-pc": {"source_key": "ppt-icons-p03-shape-46", "category": "tech", "label_cn": "ERP/工作台", "tags": ("erp", "工作台", "后台", "系统", "桌面", "门户", "portal", "system", "desktop")},
    "mobile": {"source_key": "ppt-icons-p08-shape-44", "category": "tech", "label_cn": "移动端/App", "tags": ("移动端", "手机", "小程序", "终端", "app", "mobile", "client")},
    "network": {"source_key": "ppt-icons-p03-shape-62", "category": "tech", "label_cn": "网络/拓扑", "tags": ("网络", "拓扑", "节点", "分发", "互联", "network", "topology", "nodes")},
    "router": {"source_key": "ppt-icons-p09-shape-67", "category": "tech", "label_cn": "网关/PLC接入", "tags": ("网关", "边缘", "plc", "设备", "接入", "产线", "硬件", "gateway", "iot", "hardware")},
    # 5. Process, Action & Control (10)
    "gear": {"source_key": "ppt-icons-p10-shape-27", "category": "process", "label_cn": "规则/运维", "tags": ("规则", "机制", "配置", "运维", "自动", "管理", "gear", "settings", "ops")},
    "wrench": {"source_key": "ppt-icons-p02-shape-40", "category": "process", "label_cn": "改造/实施", "tags": ("改造", "修复", "维修", "实施", "排查", "治理", "fix", "retrofit", "build")},
    "sliders": {"source_key": "ppt-icons-p10-shape-17", "category": "process", "label_cn": "调优/参数", "tags": ("调优", "参数", "策略", "权重", "阈值", "tune", "controls", "params")},
    "bolt": {"source_key": "ppt-icons-p05-shape-82", "category": "process", "label_cn": "自动化/提速", "tags": ("自动化", "提速", "闪电", "高效", "实时", "触发", "fast", "auto", "trigger")},
    "cycle": {"source_key": "ppt-icons-p09-shape-34", "category": "process", "label_cn": "循环/复盘", "tags": ("循环", "飞轮", "迭代", "复盘", "回环", "持续", "cycle", "loop", "iterate")},
    "sync": {"source_key": "ppt-icons-p01-shape-136", "category": "process", "label_cn": "同步/流转", "tags": ("同步", "流转", "对接", "刷新", "联动", "sync", "refresh", "exchange")},
    "fork": {"source_key": "ppt-icons-p02-shape-50", "category": "process", "label_cn": "分岔/分流", "tags": ("分岔", "分流", "方案", "备选", "路由", "fork", "branch", "route")},
    "merge": {"source_key": "ppt-icons-p07-shape-39", "category": "process", "label_cn": "归并/整合", "tags": ("归并", "合并", "统一", "整合", "收敛", "merge", "unify", "consolidate")},
    "arrow-right": {"source_key": "ppt-icons-p01-shape-121", "category": "process", "label_cn": "推进/下一步", "tags": ("推进", "流向", "下一步", "演进", "切换", "next", "arrow", "flow")},
    "link": {"source_key": "ppt-icons-p06-shape-58", "category": "process", "label_cn": "打通/关联", "tags": ("打通", "关联", "连接", "集成", "耦合", "link", "connect", "integrate")},
    # 6. Governance, Risk & Decision (10)
    "shield": {"source_key": "ppt-icons-p12-shape-7", "category": "governance", "label_cn": "风控/兜底", "tags": ("风控", "安全", "合规", "兜底", "防护", "白名单", "护栏", "security", "risk-control", "shield")},
    "lock": {"source_key": "ppt-icons-p07-shape-16", "category": "governance", "label_cn": "锁定/冻结", "tags": ("锁定", "冻结", "封版", "权限", "加密", "封控", "lock", "freeze", "protect")},
    "key": {"source_key": "ppt-icons-p12-shape-34", "category": "governance", "label_cn": "准入/授权", "tags": ("准入", "授权", "密钥", "关键", "解锁", "闸门", "key", "access", "gate")},
    "gavel": {"source_key": "ppt-icons-p05-shape-117", "category": "governance", "label_cn": "决策/拍板", "tags": ("决策", "拍板", "审批", "裁决", "法务", "评审", "decision", "approve", "legal", "scale", "balance", "tradeoff")},
    "check": {"source_key": "ppt-icons-p02-shape-68", "category": "governance", "label_cn": "完成/达标", "tags": ("完成", "达标", "通过", "已落地", "确认", "check", "done", "pass")},
    "check-circle": {"source_key": "ppt-icons-p02-shape-69", "category": "governance", "label_cn": "验收/受控", "tags": ("验收", "受控", "过关", "放行", "正常", "verified", "ok", "approved")},
    "warning": {"source_key": "ppt-icons-p12-shape-51", "category": "governance", "label_cn": "风险/瓶颈", "tags": ("风险", "瓶颈", "告警", "异常", "滞后", "卡点", "warning", "risk", "alert", "alert-triangle", "caution")},
    "alert-octagon": {"source_key": "ppt-icons-p09-shape-59", "category": "governance", "label_cn": "阻断/熔断", "tags": ("阻断", "熔断", "事故", "停机", "严重", "红线", "blocker", "critical", "stop")},
    "block": {"source_key": "ppt-icons-p01-shape-137", "category": "governance", "label_cn": "禁止/拦截", "tags": ("禁止", "拦截", "拒绝", "剔除", "排除", "block", "reject", "ban", "slash", "prohibit")},
    "info": {"source_key": "ppt-icons-p04-shape-22", "category": "governance", "label_cn": "口径/前提", "tags": ("口径", "前提", "假设", "说明", "边界", "备注", "info", "note", "assumption")},
    # 7. Strategy, Plan & Time (8)
    "target": {"source_key": "ppt-icons-p07-shape-56", "category": "strategy", "label_cn": "目标/KPI", "tags": ("目标", "kpi", "精准", "聚焦", "锚点", "target", "goal", "focus")},
    "flag": {"source_key": "ppt-icons-p04-shape-65", "category": "strategy", "label_cn": "里程碑/节点", "tags": ("里程碑", "节点", "上线", "阶段", "闸门", "milestone", "launch", "stage")},
    "bulb": {"source_key": "ppt-icons-p06-shape-62", "category": "strategy", "label_cn": "洞察/方案", "tags": ("洞察", "思路", "方案", "建议", "创新", "破局", "idea", "insight", "solution")},
    "star": {"source_key": "ppt-icons-p10-shape-68", "category": "strategy", "label_cn": "核心/优先", "tags": ("核心", "重点", "优先", "标杆", "高优", "推荐", "star", "priority", "core")},
    "compass": {"source_key": "ppt-icons-p04-shape-30", "category": "strategy", "label_cn": "战略/方向", "tags": ("战略", "方向", "导航", "规划", "定位", "strategy", "direction", "guide")},
    "flame": {"source_key": "ppt-icons-p12-shape-59", "category": "strategy", "label_cn": "高优/急迫", "tags": ("热点", "急迫", "痛点", "攻坚", "高发", "hot", "urgent", "pain")},
    "calendar": {"source_key": "ppt-icons-p03-shape-43", "category": "strategy", "label_cn": "排期/季度", "tags": ("排期", "日程", "季度", "计划", "路线图", "日期", "calendar", "schedule", "plan")},
    "clock": {"source_key": "ppt-icons-p09-shape-80", "category": "strategy", "label_cn": "时效/截止", "tags": ("时效", "工期", "截止", "耗时", "延时", "sla", "clock", "time", "deadline")},
    # 8. Ops, Logistics, Docs & Comms (8)
    "truck": {"source_key": "ppt-icons-p07-shape-4", "category": "ops", "label_cn": "供应链/履约", "tags": ("供应链", "物流", "履约", "交付", "运输", "发货", "supply", "logistics", "delivery")},
    "globe": {"source_key": "ppt-icons-p06-shape-35", "category": "ops", "label_cn": "全局/大区", "tags": ("全局", "大区", "全国", "区域", "全量", "跨区", "global", "region", "all")},
    "map-pin": {"source_key": "ppt-icons-p08-shape-43", "category": "ops", "label_cn": "现场/定位", "tags": ("现场", "定位", "基地", "门店", "区域", "location", "site", "pin")},
    "document": {"source_key": "ppt-icons-p03-shape-48", "category": "ops", "label_cn": "合同/文档", "tags": ("合同", "文档", "报告", "材料", "档案", "台账", "document", "contract", "doc")},
    "task": {"source_key": "ppt-icons-p03-shape-32", "category": "ops", "label_cn": "清单/核验", "tags": ("清单", "任务", "核验", "盘点", "检查", "待办", "task", "checklist", "audit")},
    "search": {"source_key": "ppt-icons-p10-shape-12", "category": "ops", "label_cn": "审计/排查", "tags": ("审计", "排查", "检索", "诊断", "抽检", "发现", "search", "diagnose", "inspect")},
    "comment": {"source_key": "ppt-icons-p03-shape-21", "category": "ops", "label_cn": "沟通/反馈", "tags": ("沟通", "反馈", "评论", "答疑", "对齐", "comment", "feedback", "chat")},
    "mail": {"source_key": "ppt-icons-p07-shape-25", "category": "ops", "label_cn": "通知/报送", "tags": ("通知", "邮件", "报送", "推送", "触达", "mail", "notify", "message")},
}


@lru_cache(maxsize=1)
def _load_raw_registry() -> dict:
    return json.loads((ICON_ROOT / "catalog.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=128)
def _parse_icon_geometry(svg_filename: str) -> tuple[tuple[float, float, float, float], list[tuple[str, str]]]:
    """Read an icon SVG file once and return (viewBox, [(transform_str, path_d), ...])."""
    root = ET.parse(ICON_ROOT / svg_filename).getroot()
    vb_parts = [float(v) for v in (root.get("viewBox") or "0 0 44 44").split()]
    if len(vb_parts) != 4:
        vb = (0.0, 0.0, 44.0, 44.0)
    else:
        vb = (vb_parts[0], vb_parts[1], vb_parts[2], vb_parts[3])
    items: list[tuple[str, str]] = []

    def _collect(elem, acc_tr: list[str]):
        tr = (elem.get("transform") or "").strip()
        cur = acc_tr + ([tr] if tr else [])
        tag = elem.tag.rsplit("}", 1)[-1]
        if tag == "path":
            d = (elem.get("d") or "").strip()
            if d:
                items.append((" ".join(cur), d))
        for ch in elem:
            _collect(ch, cur)

    for child in root:
        _collect(child, [])
    return vb, items


def resolve_icon_key(name: str, *, strict: bool = True) -> tuple[str, str, str] | None:
    """Resolve semantic key, Chinese/English tag, or raw ppt-icons-* key -> (canonical_name, source_key, filename)."""
    if not isinstance(name, str) or not name.strip():
        if strict:
            raise TemplateInputError("icon name must be a nonempty string")
        return None
    raw_name = name.strip()
    low = raw_name.casefold()
    registry = _load_raw_registry()

    # 1. Exact semantic icon key
    if low in SEMANTIC_ICONS:
        src_key = SEMANTIC_ICONS[low]["source_key"]
        return low, src_key, registry[src_key]["file"]

    # 1b. High-frequency LLM alias map (zero-friction recovery for common icon names like 'activity')
    alias_target = _COMMON_ICON_ALIASES.get(low)
    if alias_target and alias_target in SEMANTIC_ICONS:
        src_key = SEMANTIC_ICONS[alias_target]["source_key"]
        return alias_target, src_key, registry[src_key]["file"]

    # 2. Exact catalog.json key (82 curated source icons + 24 legacy aliases)
    if raw_name in registry:
        rec = registry[raw_name]
        src_key = rec.get("alias_of") or raw_name
        return raw_name, src_key, rec["file"]

    # 3. Exact tag match (Chinese or English)
    for skey, meta in SEMANTIC_ICONS.items():
        if low == meta["label_cn"].casefold() or any(low == t.casefold() for t in meta["tags"]):
            src_key = meta["source_key"]
            return skey, src_key, registry[src_key]["file"]

    # 4. Substring tag match (e.g., "风控校验" -> shield)
    inferred = infer_semantic_icon(raw_name)
    if inferred:
        src_key = SEMANTIC_ICONS[inferred]["source_key"]
        return inferred, src_key, registry[src_key]["file"]

    if strict:
        all_keys = sorted(SEMANTIC_ICONS.keys())
        close = difflib.get_close_matches(low, all_keys, n=4, cutoff=0.45)
        if not close:
            close = ["bar-chart", "trend-up", "shield", "warning"]
        sample = ", ".join(all_keys[:20])
        raise TemplateInputError(
            f"unknown icon {name!r}; did_you_mean={close}; "
            f"common valid icons ({len(SEMANTIC_ICONS)} total): {sample}"
        )
    return None


def infer_semantic_icon(text: str) -> str | None:
    """Deterministically infer the best matching semantic icon from a Chinese/English label, or None."""
    if not isinstance(text, str) or not text.strip():
        return None
    low = text.casefold()
    best_key = None
    best_score = 0
    for skey, meta in SEMANTIC_ICONS.items():
        score = 0
        for tag in meta["tags"]:
            t = tag.casefold()
            if t in low:
                # Longer specific tags (e.g. "一码通", "供应链", "数据库") beat short generic ones.
                score = max(score, len(t) * 2 + (4 if len(t) >= 2 else 0))
        if score > best_score:
            best_score = score
            best_key = skey
    return best_key if best_score >= 4 else None


def render_icon_svg_fragment(
    name: str,
    *,
    cx: float | None = None,
    cy: float | None = None,
    x: float | None = None,
    y: float | None = None,
    size: float = 24.0,
    color: str = "#0077C8",
    opacity: float | None = None,
    badge_fill: str | None = None,
    badge_stroke: str | None = None,
    badge_rx: float | None = None,
    badge_pad: float = 6.0,
    strict: bool = True,
) -> str:
    """Return inline pure-vector SVG `<g>` fragment for a real icon from PPT图标.pptx.

    Coordinates: supply either (cx, cy) for center placement or (x, y) for top-left placement.
    Lowering via `presentation_canvas_svg.py` converts all paths to native PowerPoint freeform shapes.
    """
    resolved = resolve_icon_key(name, strict=strict)
    if resolved is None:
        return ""
    canonical, _src_key, filename = resolved
    vb, paths = _parse_icon_geometry(filename)
    vx, vy, vw, vh = vb
    sz = max(8.0, float(size))

    if cx is not None and cy is not None:
        box_x = float(cx) - sz / 2.0
        box_y = float(cy) - sz / 2.0
    else:
        box_x = float(x or 0.0)
        box_y = float(y or 0.0)
        cx = box_x + sz / 2.0
        cy = box_y + sz / 2.0

    parts = [f'<g data-htr-icon="{canonical}">']
    if badge_fill or badge_stroke:
        bw = sz + badge_pad * 2.0
        bx = cx - bw / 2.0
        by = cy - bw / 2.0
        bf = badge_fill or "none"
        bs = f' stroke="{badge_stroke}" stroke-width="1.2"' if badge_stroke else ""
        if badge_rx is None:
            parts.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{bw / 2.0:.2f}" fill="{bf}"{bs}/>')
        else:
            parts.append(
                f'<rect x="{bx:.2f}" y="{by:.2f}" width="{bw:.2f}" height="{bw:.2f}" '
                f'rx="{float(badge_rx):.2f}" fill="{bf}"{bs}/>'
            )

    sc = sz / max(vw, vh, 1e-6)
    ix = box_x + (sz - vw * sc) / 2.0 - vx * sc
    iy = box_y + (sz - vh * sc) / 2.0 - vy * sc
    op_attr = f' fill-opacity="{float(opacity):.3f}"' if opacity is not None and float(opacity) < 0.999 else ""

    parts.append(f'<g transform="translate({ix:.3f} {iy:.3f}) scale({sc:.6f})">')
    for inner_tr, d in paths:
        if inner_tr:
            parts.append(f'<g transform="{inner_tr}"><path d="{d}" fill="{color}" stroke="none"{op_attr}/></g>')
        else:
            parts.append(f'<path d="{d}" fill="{color}" stroke="none"{op_attr}/>')
    parts.append("</g></g>")
    return "".join(parts)


def render_icon_standalone_svg(
    name: str,
    *,
    size: float = 28.0,
    color: str = "#0077C8",
    badge_fill: str | None = None,
    badge_stroke: str | None = None,
    badge_rx: float | None = None,
    badge_pad: float = 6.0,
) -> tuple[str, float, float]:
    """Return complete standalone `<svg>` markup + (width, height) for embedding as a layout canvas_svg leaf."""
    sz = max(12.0, float(size))
    pad = float(badge_pad) if (badge_fill or badge_stroke) else 2.0
    dim = round(sz + pad * 2.0, 2)
    frag = render_icon_svg_fragment(
        name,
        cx=dim / 2.0,
        cy=dim / 2.0,
        size=sz,
        color=color,
        badge_fill=badge_fill,
        badge_stroke=badge_stroke,
        badge_rx=badge_rx,
        badge_pad=pad - 1.0 if (badge_fill or badge_stroke) else 0.0,
    )
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {dim:g} {dim:g}" width="{dim:g}" height="{dim:g}">{frag}</svg>'
    return svg, dim, dim


def semantic_icon_catalog(*, category: str = "", query: str = "") -> dict:
    """Return the curated 82-icon semantic registry for `discover --icons` and Contact Sheet generation."""
    cat_filter = (category or "").strip().lower()
    q_filter = (query or "").strip().casefold()
    items = []
    for skey, meta in SEMANTIC_ICONS.items():
        if cat_filter and meta["category"] != cat_filter:
            continue
        blob = f"{skey} {meta['category']} {SEMANTIC_ICON_CATEGORIES[meta['category']]} {meta['label_cn']} {' '.join(meta['tags'])}".casefold()
        if q_filter and q_filter not in blob:
            continue
        items.append({
            "name": skey,
            "label_cn": meta["label_cn"],
            "category": meta["category"],
            "category_cn": SEMANTIC_ICON_CATEGORIES[meta["category"]],
            "source_key": meta["source_key"],
            "tags": list(meta["tags"]),
        })
    return {
        "count": len(items),
        "total_semantic_icons": len(SEMANTIC_ICONS),
        "total_raw_source_icons": len(SEMANTIC_ICONS),
        "categories": SEMANTIC_ICON_CATEGORIES,
        "contact_sheet": "assets/design-system/contact-sheets/11-semantic-icons-gallery.png",
        "usage": {
            "in_ui_blocks": "Pass `icon: \"<name>\"` (or Chinese keyword like `icon: \"风控\"`) on kpi_strip items, step_sequence steps, chevron_flow stages, house_pillars pillars, architecture_frame layers, org_chart nodes, mind_map branches, hub_spoke, callout_banner, etc.",
            "in_custom_svg": "Write `<icon name=\"shield\" cx=\"60\" cy=\"48\" size=\"24\" color=\"#0077C8\" badge-fill=\"#EBF5FC\"/>` anywhere inside `ui.custom_svg` or `canvas_svg`; exported as 100% native editable PowerPoint vector shapes.",
        },
        "icons": items,
    }


def icon_catalog(key=None, tokens=None, *, offset=0, limit=20, query="", name=None):
    """Describe one icon or page through real source assets; aliases count separately."""
    if name is not None:
        if key is not None:
            raise TemplateInputError("icons: provide key or name, not both")
        key = name
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise TemplateInputError("icons.offset: expected a nonnegative integer")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise TemplateInputError("icons.limit: expected an integer from 1 to 100")
    if not isinstance(query, str) or len(query) > 200:
        raise TemplateInputError("icons.query: expected a string of at most 200 characters")
    registry = _load_raw_registry()
    items = []
    for identifier, record in registry.items():
        item = copy.deepcopy(record)
        item.update(key=identifier, name=identifier)
        item.setdefault("title", identifier)
        item.setdefault("tags", [identifier] if not identifier.startswith("ppt-icons-") else [])
        item["asset"] = "assets/templates/business-blue-v1/icons/" + record["file"]
        item["preview"] = item["asset"]
        item.setdefault("source", {"slide": record["source_slide"], "shape_id": record["source_shape_id"], "sha256": record["source_sha256"]})
        item["editability"] = "inline SVG vector paths; native PPT freeform geometry after export; no editable text"
        item["usage"] = {
            "ui_block_field": "icon (on kpi_strip, step_sequence, chevron_flow, house_pillars, architecture_frame, org_chart, mind_map, hub_spoke, callout_banner, etc.)",
            "custom_svg_macro": '<icon name="<key>" cx="60" cy="48" size="24" color="#0077C8"/>',
            "template_field": "content.items[].icon_key",
            "value": identifier,
            "color": "theme primary or explicit hex/token",
            "fit": "contain",
        }
        items.append(item)
    if key is not None:
        if not isinstance(key, str) or key not in registry:
            raise TemplateInputError(f"icons: unknown key {key!r}")
        return next(item for item in items if item["key"] == key)
    terms = query.casefold().split()
    matches = [item for item in items if all(term in json.dumps(item, ensure_ascii=False).casefold() for term in terms)]
    source_count = sum(identifier.startswith(("ppt-icons-", "htr-icons-")) for identifier in registry)
    return {"contract_version": "0.1", "source_asset_count": source_count,
            "legacy_alias_count": len(registry) - source_count, "semantic_icon_count": len(SEMANTIC_ICONS),
            "semantic_icon_names": sorted(SEMANTIC_ICONS.keys()),
            "hint": "Pass any key from semantic_icon_names directly into UI block `icon` fields (or run `discover --icons` for Chinese/English tags).",
            "total": len(matches), "offset": offset, "limit": limit, "items": matches[offset:offset + limit],
            "gallery": "assets/design-system/contact-sheets/11-semantic-icons-gallery.png",
            "semantic_contact_sheet": "assets/design-system/contact-sheets/11-semantic-icons-gallery.png",
            "capabilities": {"independent_vector_assets": True, "theme_color": "primary or explicit token/hex",
                             "semantic_names": f"{len(SEMANTIC_ICONS)} curated semantic names (8 categories) + 24 legacy aliases",
                             "arbitrary_scene_icon_leaf": True,
                             "canvas_svg_icon_macro": True}}
