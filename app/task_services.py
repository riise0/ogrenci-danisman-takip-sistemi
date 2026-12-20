"""İş kuralları: görevler, dosya teslimleri, geri bildirim ve proje bilgisi (FR-04, FR-05, FR-06, FR-08)."""

import re
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config, services
from app.models import Feedback, Project, ProjectGroup, Submission, Task, User
from app.models.enums import FeedbackDecision, ProjectStatus, TaskStatus, UserRole
from app.services import AccessError, ServiceError
from app.timeutil import now_utc

# Q-03 kararı: izin verilen dosya türleri ve en büyük dosya boyutu.
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".zip", ".txt", ".png", ".jpg"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


# ---------- Yetki kontrolü (FR-07, BR-02, BR-03) ----------


def can_access_group(db: Session, user: User, group: ProjectGroup) -> bool:
    """Öğrenci yalnızca kendi grubuna, danışman yalnızca sorumlu olduğu gruba erişir."""
    if user.role == UserRole.advisor:
        return group.advisor_id == user.id
    own_group = services.get_student_group(db, user.id)
    return own_group is not None and own_group.id == group.id


def get_task(db: Session, user: User, task_id: int) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise ServiceError("Görev bulunamadı.")
    if not can_access_group(db, user, task.group):
        raise AccessError("Bu göreve erişim yetkiniz yok.")
    return task


def get_submission(db: Session, user: User, submission_id: int) -> Submission:
    submission = db.get(Submission, submission_id)
    if submission is None:
        raise ServiceError("Teslim bulunamadı.")
    if not can_access_group(db, user, submission.task.group):
        raise AccessError("Bu teslime erişim yetkiniz yok.")
    return submission


# ---------- Görevler (FR-04) ----------


def create_task(
    db: Session, advisor: User, group_id: int, title: str, description: str, due_at: datetime
) -> Task:
    """Danışman, sorumlu olduğu bir gruba görev atar."""
    group = db.get(ProjectGroup, group_id)
    if advisor.role != UserRole.advisor or group is None or group.advisor_id != advisor.id:
        raise ServiceError("Yalnızca sorumlu olduğunuz gruplara görev atayabilirsiniz.")
    title = title.strip()
    if not title:
        raise ServiceError("Görev başlığı boş olamaz.")
    if due_at <= now_utc():
        raise ServiceError("Teslim tarihi gelecekte olmalıdır.")

    task = Task(
        group_id=group.id,
        assigned_by=advisor.id,
        title=title,
        description=description.strip() or None,
        due_at=due_at,
    )
    db.add(task)
    db.commit()
    return task


def list_group_tasks(db: Session, group_id: int) -> list[Task]:
    return list(db.scalars(select(Task).where(Task.group_id == group_id).order_by(Task.due_at)))


def list_advisor_tasks(db: Session, advisor_id: int) -> list[Task]:
    return list(
        db.scalars(
            select(Task)
            .join(ProjectGroup)
            .where(ProjectGroup.advisor_id == advisor_id)
            .order_by(Task.due_at)
        )
    )


def start_task(db: Session, student: User, task_id: int) -> Task:
    """Öğrenci görev üzerinde çalışmaya başladığını bildirir."""
    task = get_task(db, student, task_id)
    if student.role != UserRole.student:
        raise ServiceError("Görevi yalnızca öğrenciler başlatabilir.")
    if task.status != TaskStatus.todo:
        raise ServiceError("Bu görev zaten başlatılmış.")
    task.status = TaskStatus.in_progress
    db.commit()
    return task


# ---------- Dosya teslimi (FR-05, BR-04) ----------


def _safe_name(file_name: str) -> str:
    """Dosya adındaki klasör yolunu ve özel karakterleri temizler."""
    name = Path(file_name.replace("\\", "/")).name
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)


def submit_file(db: Session, student: User, task_id: int, file_name: str, content: bytes) -> Submission:
    """Öğrenci göreve dosya teslim eder. Her teslim yeni bir sürümdür; eskiler silinmez."""
    task = get_task(db, student, task_id)
    if student.role != UserRole.student:
        raise ServiceError("Dosyayı yalnızca öğrenciler teslim edebilir.")
    if task.status in (TaskStatus.approved, TaskStatus.cancelled):
        raise ServiceError("Onaylanmış ya da iptal edilmiş bir göreve teslim yapılamaz.")

    safe_name = _safe_name(file_name)
    if Path(safe_name).suffix.lower() not in ALLOWED_EXTENSIONS:
        izinli = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise ServiceError(f"Bu dosya türü kabul edilmiyor. İzin verilen türler: {izinli}")
    if not content:
        raise ServiceError("Boş dosya yüklenemez.")
    if len(content) > MAX_FILE_SIZE:
        raise ServiceError("Dosya en fazla 10 MB olabilir.")

    version_no = len(task.submissions) + 1
    folder = Path(config.UPLOAD_DIR) / f"task_{task.id}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"v{version_no}_{safe_name}"
    path.write_bytes(content)

    submission = Submission(
        uploaded_by=student.id,
        version_no=version_no,
        file_name=Path(file_name.replace("\\", "/")).name,
        file_path=str(path),
    )
    task.submissions.append(submission)
    task.status = TaskStatus.submitted
    db.commit()
    return submission


# ---------- Geri bildirim (FR-06) ----------


def give_feedback(
    db: Session, advisor: User, submission_id: int, decision: FeedbackDecision, comment: str
) -> Feedback:
    """Danışman son teslimi onaylar ya da düzeltme ister."""
    submission = get_submission(db, advisor, submission_id)
    task = submission.task
    if advisor.role != UserRole.advisor:
        raise ServiceError("Teslimi yalnızca danışman değerlendirebilir.")
    if submission.feedback:
        raise ServiceError("Bu teslim zaten değerlendirilmiş.")
    if submission.id != task.submissions[-1].id:
        raise ServiceError("Yalnızca son teslim değerlendirilebilir.")
    comment = comment.strip()
    if decision == FeedbackDecision.revision_requested and not comment:
        raise ServiceError("Düzeltme isterken açıklama yazmalısınız.")

    feedback = Feedback(advisor_id=advisor.id, decision=decision, comment=comment or None)
    submission.feedback.append(feedback)
    if decision == FeedbackDecision.approved:
        task.status = TaskStatus.approved
    else:
        task.status = TaskStatus.revision_requested
    db.commit()
    return feedback


# ---------- Proje bilgisi (FR-08) ----------


def save_project(db: Session, student: User, title: str, description: str) -> Project:
    """Öğrenci, grubunun proje başlığını ve açıklamasını kaydeder ya da günceller."""
    group = services.get_student_group(db, student.id)
    if student.role != UserRole.student or group is None:
        raise ServiceError("Proje bilgisi için önce bir gruba üye olmalısınız.")
    title = title.strip()
    if not title:
        raise ServiceError("Proje başlığı boş olamaz.")

    project = group.project
    if project is None:
        project = Project(group_id=group.id, status=ProjectStatus.active)
        db.add(project)
    project.title = title
    project.description = description.strip() or None
    db.commit()
    return project
