"""对规则/LLM 产出的粗粒度 SQL 做安全、小范围的事后纠偏。"""

import re

from app.services.nl2sql_planner import SqlPlan

# 用户问成绩、分数、绩点等时，单表查 students 往往无法满足语义；改为关联成绩链路的只读查询。
SCORE_KEYWORDS = ("分数", "成绩", "绩点", "总评", "多少分", "考了多少")

# 已包含成绩/选课链路时不再覆盖，避免误伤 LLM 产出的多表 SQL。
def _sql_already_covers_grades_chain(sql: str) -> bool:
    s = sql.lower()
    return bool(
        re.search(r"\bgrades\b", s)
        or re.search(r"\benrollments?\b", s)
        or "total_score" in s
        or "grade_id" in s
    )


def apply_score_intent_select_rewrite(user_text: str, plan: SqlPlan) -> SqlPlan:
    if plan.intent != "select":
        return plan
    if not any(k in user_text for k in SCORE_KEYWORDS):
        return plan
    if _sql_already_covers_grades_chain(plan.sql_candidate):
        return plan
    sql_l = plan.sql_candidate.lower()
    if plan.table_name != "students" and "from students" not in sql_l:
        # 避免把已指向课程/班级等其他表的“成绩”问句整段换桩。
        return plan

    # 使用单一占位 :q，可在学号/姓名上匹配，配合 build_query_params 中的解析逻辑。
    sql = (
        "SELECT s.student_name, s.student_no, c.course_name, g.total_score, g.usual_score, "
        "g.midterm_score, g.final_score, g.gpa_point "
        "FROM students s "
        "INNER JOIN enrollments e ON e.student_id = s.student_id "
        "INNER JOIN grades g ON g.enrollment_id = e.enrollment_id "
        "INNER JOIN course_offerings co ON co.offering_id = e.offering_id "
        "INNER JOIN courses c ON c.course_id = co.course_id "
        "WHERE s.student_name = :q OR s.student_no = :q "
        "LIMIT 20"
    )
    return SqlPlan(
        intent=plan.intent,
        sql_candidate=sql,
        risk_level=plan.risk_level,
        reasoning_summary="已按“成绩/分数”问句重写成关联学生、选课与成绩表的只读查询。",
        table_name=plan.table_name,
        matched_columns=plan.matched_columns,
    )
