"""LLM Prompt 构建工具 — 为 Provider 提供 system/user 提示词。"""

import json
from app.models.schemas import GenerationRequest, LessonPlan, SlideDeck


def build_knowledge_search_prompt(req: GenerationRequest) -> tuple[str, str]:
    system = (
        "你是一位小学教育专家和课程设计顾问，精通中国小学课程标准。"
        "请根据用户给出的课题，搜索并整理出相关的知识点。"
        "严格输出 JSON 格式，不要输出任何额外文字。"
    )
    schema_hint = {
        "topic": "str",
        "grade": "str",
        "subject": "str",
        "knowledge_points": [
            {
                "name": "知识点名称",
                "description": "知识点描述",
                "examples": ["例1", "例2"],
                "difficulty": "基础|中等|提高",
            }
        ],
        "related_topics": ["相关知识点1", "相关知识点2"],
        "teaching_suggestions": ["教学建议1", "教学建议2"],
    }
    user = (
        f"请搜索并整理以下课题的知识点：\n"
        f"年级：{req.grade}\n学科：{req.subject}\n课题：{req.topic}\n"
        f"要求：\n"
        f"- 知识点需符合{req.grade}的课程标准\n"
        f"- 每个知识点要有清晰的描述和生活化的例子\n"
        f"- 标注难度等级（基础/中等/提高）\n"
        f"- 列出相关的拓展知识点\n"
        f"- 给出教学建议\n\n"
        f"JSON schema:\n{json.dumps(schema_hint, ensure_ascii=False)}"
    )
    return system, user


def build_lesson_plan_prompt(req: GenerationRequest) -> tuple[str, str]:
    system = (
        "你是一位经验丰富的小学数学教师和课程设计专家。"
        "请严格按照 JSON 格式输出教案，不要输出任何额外文字。"
    )
    schema_hint = {
        "topic": "str", "grade": "str", "subject": "str",
        "teaching_objectives": ["str"], "key_points": ["str"],
        "difficult_points": ["str"], "teaching_aids": ["str"],
        "teaching_phases": [{"phase_name": "str", "duration_minutes": 0,
                             "content": "str", "activities": ["str"]}],
        "exercises": ["str"], "homework": ["str"], "summary": "str",
    }
    user = (
        f"请为以下课题设计一份教案：\n"
        f"年级：{req.grade}\n学科：{req.subject}\n课题：{req.topic}\n"
        f"知识点：{', '.join(req.knowledge_points)}\n"
        f"风格：{req.style}\n"
        f"目标学生：8-10岁儿童\n"
        f"要求：语言简单、短句、口语化，多使用生活化例子。\n"
        f"教学过程至少包含：导入、新授、例题讲解、课堂互动、巩固练习、课堂总结、作业设计。\n"
        f"是否生成练习题：{'是' if req.generate_exercises else '否'}\n"
        f"是否生成作业：{'是' if req.generate_homework else '否'}\n\n"
        f"请严格按照以下 JSON schema 输出：\n{json.dumps(schema_hint, ensure_ascii=False)}"
    )
    return system, user


def build_latex_prompt(plan: LessonPlan, req: GenerationRequest) -> tuple[str, str]:
    system = (
        "你是一位专业的 LaTeX Beamer 幻灯片设计专家，擅长制作小学数学课件。"
        "请根据教案内容生成完整的、可直接编译的 LaTeX Beamer 源码。\n\n"
        "要求：\n"
        "1. 使用 \\documentclass[aspectratio=169]{beamer}\n"
        "2. 必须包含 \\usepackage{ctex} 以支持中文\n"
        "3. 使用 Madrid 或 Singapore 主题，颜色主题自选适合教学的\n"
        "4. 每页内容要有足够的文字密度，方便讲解展开\n"
        "5. 数学公式使用 $...$ 或 \\[...\\]\n"
        "6. 封面页用 \\titlepage\n"
        "7. 多用 itemize / enumerate 列表\n"
        "8. 适当使用 block / alertblock / exampleblock 等环境\n"
        "9. 字号不要太小，适合投影展示\n"
        "10. 最后一页是课堂总结，倒数第二页是练习题\n"
        "11. 直接输出 LaTeX 代码，不要用 markdown 代码块包裹\n"
        "12. 确保代码完整，包含 \\begin{document} 和 \\end{document}\n"
        "13. 【重要】不要使用 \\pause 命令，每页 frame 必须只生成一页 PDF\n"
        "14. 例题页必须包含完整的题目文字和解题步骤\n"
        "15. 知识点页的关键结论用 \\alert{} 标注\n"
        "16. 【重要】绝对不要使用 \\begin{columns} 或 \\column 命令，"
        "也不要在代码中出现 columns 这个词。所有内容使用从上到下的布局\n"
        "17. 【重要】绝对不要使用 \\includegraphics 或引用任何外部图片文件（如 .png .jpg .pdf），"
        "因为编译环境中不存在这些文件会导致致命错误。需要图片时改用文字描述或 TikZ 绘图\n"
        "18. 每个 \\begin{block/alertblock/exampleblock} 必须有对应的 \\end{block/alertblock/exampleblock}\n"
        "19. 不要嵌套超过两层的列表环境\n"
    )
    user = (
        f"请根据以下教案生成 Beamer LaTeX 幻灯片（约 {req.num_slides} 页）：\n\n"
        f"教案内容：\n{plan.model_dump_json(indent=2)}\n\n"
        f"风格要求：{req.style}\n"
        f"目标学生：{req.grade}（8-10岁）\n"
        f"请直接输出完整的 LaTeX 代码。"
    )
    return system, user


def build_narration_prompt(deck: SlideDeck, req: GenerationRequest) -> tuple[str, str]:
    system = (
        "你是一位小学数学视频旁白撰稿人。你的任务是为PPT的每一页撰写讲解词，"
        "这些讲解词将在播放对应PPT页面时同步朗读。\n\n"
        "严格输出 JSON。\n\n"
        "【核心要求 - 必须严格遵守】\n"
        "1. 每页讲解词必须与该页PPT上展示的具体内容严格对应\n"
        "2. 讲解的顺序要与PPT上的内容布局一致（从上到下、从左到右）\n"
        "3. 如果PPT上有公式或换算关系，讲稿中必须直接引用并讲解\n"
        "4. 如果PPT上有例题，必须逐步讲解解题过程，引用PPT上的数字和步骤\n"
        "5. 遇到PPT上的【强调】内容，要在讲稿中特别指出让同学们注意\n"
        "6. 绝对不能讲PPT页面上没有出现的内容\n"
        "7. 每页讲稿要完整覆盖该页PPT上所有要点，不要遗漏\n"
        "8. 语气要像老师在课堂上对着PPT讲课\n\n"
        "每页PPT的内容在下面的 'title' 和 'body_bullets' 字段中给出。"
        "body_bullets 就是PPT页面上展示的文字内容，你必须逐条讲解它们。\n\n"
        "停顿设置：\n"
        "- pause_after_sec 表示本页讲完后到下一页开始前的停顿时间（秒）\n"
        "- 封面页停顿 2 秒，内容页停顿 1 秒，练习页停顿 1.5 秒\n\n"
        "风格：口语化，适合8-10岁儿童，多用 '同学们'、'我们一起来看'、'你发现了吗' 等互动语句。"
    )
    schema_hint = {
        "topic": "str",
        "pages": [{
            "slide_number": 1,
            "narration_text": "str",
            "estimated_duration_sec": 30,
            "pause_after_sec": 1.0,
        }],
    }
    user = (
        f"以下是每页PPT的实际内容（title 是页面标题，body_bullets 是页面上的文字）：\n\n"
        f"{deck.model_dump_json(indent=2)}\n\n"
        f"请严格按照上面的内容，为每一页生成对应的讲解词。"
        f"每页讲解词必须直接针对该页 body_bullets 中的内容展开。\n\n"
        f"JSON schema:\n{json.dumps(schema_hint, ensure_ascii=False)}"
    )
    return system, user


def build_slide_deck_prompt(plan: LessonPlan, req: GenerationRequest) -> tuple[str, str]:
    system = (
        "你是一位小学数学PPT课件设计专家。请根据教案生成结构化PPT页面脚本，严格输出JSON。"
        "不要输出Markdown，不要输出LaTeX，不要引用外部图片。"
        "页面内容会直接交给python-pptx和Pillow渲染，所以每个字段都必须是简短、清晰、可展示的文本。"
    )
    slide_schema = {
        "topic": "str",
        "slides": [{
            "slide_number": 1, "slide_type": "cover|intro|knowledge|example|exercise|summary|homework",
            "title": "str", "learning_goal": "str",
            "body_bullets": ["str"], "example": "str",
            "teacher_note": "str", "narration_text": "str",
            "visual_hint": "str", "estimated_duration_sec": 30,
            "beats": [{
                "beat_id": "slide-1-beat-1",
                "title": "str",
                "body_bullets": ["str"],
                "visual": {
                    "kind": "clock|timeline",
                    "clock": {
                        "hour": 8, "minute": 30, "second": 0,
                        "highlight_hand": "hour|minute|second|",
                        "show_second_hand": True, "show_digital_time": True,
                    },
                    "timeline": {
                        "unit": "hour|minute|second",
                        "start_value": 0, "end_value": 60,
                        "tick_interval": 5, "highlight_value": 30,
                    },
                },
                "narration_text": "str",
                "estimated_duration_sec": 15,
                "pause_after_sec": 0.5,
            }],
        }],
    }
    user = (
        f"教案内容：\n{plan.model_dump_json(indent=2)}\n\n"
        f"要求：\n"
        f"- 必须正好生成 {req.num_slides} 页，slide_number 从 1 连续编号到 {req.num_slides}\n"
        f"- 第1页 slide_type=cover，最后1页 slide_type=summary\n"
        f"- 中间页按 intro / knowledge / example / exercise 组织，必要时加入 homework\n"
        f"- 一个页面只讲一个重点，title 不超过18个汉字\n"
        f"- body_bullets 每页 3-5 条，每条不超过24个汉字，不能堆长段落\n"
        f"- example 只在例题页或练习页填写，必须是可直接展示的一句话\n"
        f"- learning_goal 用一句话说明本页目标，可以为空字符串\n"
        f"- narration_text 要口语化、亲和，且只讲本页出现的内容\n"
        f"- estimated_duration_sec 控制在20-45秒\n"
        f"- 不要使用Markdown项目符号、LaTeX命令、HTML标签或外部图片路径\n\n"
        f"JSON schema:\n{json.dumps(slide_schema, ensure_ascii=False)}"
    )
    system += (
        "\nFor every concept slide, output 2-4 teaching beats. A beat is one visible "
        "PPT state and one narration segment. Use only the registered clock and timeline "
        "visuals; never request an image, SVG, coordinates, or drawing code. The narration "
        "must name only values and labels visible in that beat."
    )
    user += (
        "\nBeat rules:\n"
        "- beat_id must be unique across the deck.\n"
        "- A clock visual includes clock only; a timeline visual includes timeline only.\n"
        "- For clock lessons, show the relevant hour/minute/second hands and state their values.\n"
        "- Every beat must have a non-empty narration_text and last 10-60 seconds.\n"
        "- Cover and summary may omit beats; content slides should use them.\n"
    )
    return system, user
