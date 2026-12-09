"""Informes exportables de asistencia."""

import csv
from io import StringIO
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import Attendance, ClassSession, Course, StudentProfile, User
from app.deps.auth import get_current_user, get_db
from app.services.authorization import require_professor_of_course, require_role

router = APIRouter()
CSV_COLUMNS = (
    "student_code",
    "display_name",
    "email",
    "recorded_at",
    "source",
    "distance",
    "reason",
)


@router.get("/courses/{course_id}/attendance.csv")
def export_course_attendance(
    course_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Exporta una fila por asistencia de todas las sesiones del curso."""
    require_role(user, "profesor", "administrador")
    course = require_professor_of_course(db, user, course_id)
    rows = db.execute(
        select(
            StudentProfile.student_number,
            StudentProfile.display_name,
            User.email,
            Attendance.created_at,
            Attendance.source,
            Attendance.distance,
            Attendance.reason,
        )
        .join(Attendance, Attendance.student_id == StudentProfile.user_id)
        .join(ClassSession, ClassSession.id == Attendance.class_session_id)
        .join(Course, Course.id == ClassSession.course_id)
        .join(User, User.id == StudentProfile.user_id)
        .where(Course.id == course.id)
        .order_by(Attendance.created_at, StudentProfile.student_number)
    ).all()
    output = StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(CSV_COLUMNS)
    for row in rows:
        writer.writerow(
            [
                row.student_number,
                row.display_name,
                row.email,
                row.created_at.isoformat(),
                row.source,
                "" if row.distance is None else row.distance,
                row.reason or "",
            ]
        )
    safe_code = quote(course.code, safe="-_.")
    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="attendance_{safe_code}.csv"'},
    )
