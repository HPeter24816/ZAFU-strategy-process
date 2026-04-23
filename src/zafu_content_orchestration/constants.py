from __future__ import annotations

from typing import Literal


DuplicateStatus = Literal["canonical", "exact_duplicate", "variant_candidate"]
TextStatus = Literal[
    "clean_text",
    "noisy_text",
    "ocr_required",
    "image_only",
    "discarded_visual",
]
TextSource = Literal["native", "ocr", "merged", "empty"]
OCRStatus = Literal[
    "not_needed",
    "used",
    "fallback_native",
    "failed",
    "skipped_unconfigured",
]
OCRInterface = Literal["chat.completions"]
ContentType = Literal["guide", "service", "process", "faq", "tool", "map", "topic", "notice"]
CoverageStatus = Literal[
    "covered",
    "partially_reused",
    "excluded",
    "exact_duplicate",
    "variant_pending",
    "variant_superseded",
]
ValidationIssueType = Literal[
    "duplicate",
    "conflict",
    "timeliness",
    "contact",
    "path",
    "numeric",
    "reuse_from_new_student",
]

TOPIC_CONTENT_TYPES: dict[tuple[str, str], ContentType] = {
    ("campus-guide", "campus-map"): "map",
    ("campus-guide", "arrival-transport"): "guide",
    ("campus-guide", "library-learning-space"): "guide",
    ("campus-guide", "sports-venues"): "guide",
    ("daily-life", "dormitory"): "service",
    ("daily-life", "canteen"): "guide",
    ("daily-life", "convenience-services"): "guide",
    ("daily-life", "medical"): "service",
    ("service-hall", "logistics-hall"): "service",
    ("service-hall", "campus-card"): "service",
    ("service-hall", "repair"): "service",
    ("service-hall", "utilities"): "service",
    ("study-growth", "course-selection"): "guide",
    ("study-growth", "grades-credits"): "guide",
    ("study-growth", "major-transfer"): "guide",
    ("study-growth", "innovation"): "guide",
    ("study-growth", "competition-practice"): "guide",
    ("study-growth", "funding"): "guide",
    ("digital-campus", "smart-app"): "tool",
    ("digital-campus", "account-identity"): "tool",
    ("digital-campus", "systems-directory"): "tool",
    ("topics", "term-notices"): "topic",
    ("topics", "holiday-stay"): "topic",
    ("topics", "graduation-leaving"): "topic",
    ("topics", "campus-notices"): "topic",
}

LIKELY_TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "campus-map": ("地图", "东湖", "衣锦"),
    "arrival-transport": ("交通", "到校", "搬迁"),
    "library-learning-space": ("图书馆", "学习空间"),
    "sports-venues": ("运动", "体育"),
    "dormitory": ("宿舍", "公寓", "寝室"),
    "canteen": ("食堂", "美食"),
    "convenience-services": ("便利", "生活服务", "赏花"),
    "medical": ("医保", "就医"),
    "logistics-hall": ("后勤服务", "办事大厅"),
    "campus-card": ("一卡通", "校园卡"),
    "repair": ("报修",),
    "utilities": ("水电", "空调", "热水", "设备"),
    "course-selection": ("选课",),
    "grades-credits": ("成绩", "绩点", "学分", "第二课堂"),
    "major-transfer": ("转专业",),
    "innovation": ("创新创业", "学分认定"),
    "competition-practice": ("竞赛", "社会实践", "证书"),
    "funding": ("奖助学金", "资助", "奖学金"),
    "smart-app": ("智慧浙农林", "APP"),
    "account-identity": ("学号", "账号", "登录", "身份"),
    "systems-directory": ("系统", "教务", "入口"),
    "term-notices": ("教务通知", "选课安排", "转专业通知", "学分认定"),
    "holiday-stay": ("留校", "寒假", "暑期"),
    "graduation-leaving": ("毕业", "离校", "退费"),
    "campus-notices": ("交通管制", "搬迁", "运行通知"),
}

NEW_STUDENT_ONLY_HINTS = ("新生", "报到", "军训")

NOISE_PATTERNS = (
    "www.wechat2pdf.com",
    "微信文章在线转PDF",
    "www.print-online.net",
    "八分一⻚,品质打印",
    "美团外卖节超省领券",
    "dpurl.cn/",
)

CONTENT_TYPE_REQUIRED_BLOCKS: dict[ContentType, tuple[str, ...]] = {
    "guide": ("intro", "table", "faq"),
    "service": ("intro", "checklist", "steps", "table", "faq"),
    "process": ("intro", "checklist", "steps", "warning", "faq"),
    "faq": ("intro", "faq"),
    "tool": ("intro", "table"),
    "map": ("intro", "table", "faq"),
    "topic": ("intro", "table", "warning", "faq"),
    "notice": ("table", "warning"),
}

TOPIC_STUB_HEADINGS: dict[ContentType, tuple[str, ...]] = {
    "guide": ("页面简介", "关键信息", "使用说明", "常见问题"),
    "service": ("页面简介", "办理前准备", "办理流程", "常见问题"),
    "process": ("页面简介", "办理前准备", "办理流程", "特别提醒"),
    "faq": ("页面简介", "常见问题", "补充说明", "相关入口"),
    "tool": ("页面简介", "入口与路径", "功能说明", "常见问题"),
    "map": ("页面简介", "位置与路线", "使用说明", "常见问题"),
    "topic": ("专题简介", "当前适用范围", "重点提醒", "常见问题"),
    "notice": ("通知概览", "生效时间", "重点提醒", "相关入口"),
}
