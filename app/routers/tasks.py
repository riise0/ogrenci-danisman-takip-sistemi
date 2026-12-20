"""Görev, dosya teslimi ve geri bildirim sayfaları (FR-04, FR-05, FR-06)."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app import services, task_services
from app.database import get_db
from app.deps import current_user, flash, redirect, render, require_role
from app.models.enums import FeedbackDecision, UserRole
from app.timeutil import parse_local

router = APIRouter()


def load(finder, db: Session, user, record_id: int):
    """Görevi ya da teslimi getirir; yetki yoksa 403, kayıt yoksa 404 döner (FR-07)."""
    try:
        return finder(db, user, record_id)
    except services.AccessError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except services.ServiceError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/student/tasks")
def student_tasks(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if user is None:
        return redirect("/login")
    require_role(user, UserRole.student)
    group = services.get_student_group(db, user.id)
    tasks = task_services.list_group_tasks(db, group.id) if group else []
    return render(request, "student_tasks.html", {"user": user, "group": group, "tasks": tasks})


@router.get("/advisor/tasks")
def advisor_tasks(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if user is None:
        return redirect("/login")
    require_role(user, UserRole.advisor)
    context = {
        "user": user,
        "groups": services.list_advisor_groups(db, user.id),
        "tasks": task_services.list_advisor_tasks(db, user.id),
    }
    return render(request, "advisor_tasks.html", context)


@router.post("/advisor/tasks")
def create_task(
    request: Request,
    group_id: int = Form(0),
    title: str = Form(""),
    description: str = Form(""),
    due_at: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    require_role(user, UserRole.advisor)
    try:
        task_services.create_task(db, user, group_id, title, description, parse_local(due_at))
    except services.ServiceError as exc:
        flash(request, str(exc))
    return redirect("/advisor/tasks")


@router.get("/tasks/{task_id}")
def task_detail(request: Request, task_id: int, db: Session = Depends(get_db)):
    """Görev ayrıntısı: öğrenci teslim eder, danışman değerlendirir. İkisi de geçmişi görür."""
    user = current_user(request, db)
    if user is None:
        return redirect("/login")
    task = load(task_services.get_task, db, user, task_id)
    return render(request, "task_detail.html", {"user": user, "task": task})


@router.post("/tasks/{task_id}/start")
def start_task(request: Request, task_id: int, db: Session = Depends(get_db)):
    user = current_user(request, db)
    require_role(user, UserRole.student)
    load(task_services.get_task, db, user, task_id)
    try:
        task_services.start_task(db, user, task_id)
    except services.ServiceError as exc:
        flash(request, str(exc))
    return redirect(f"/tasks/{task_id}")


@router.post("/tasks/{task_id}/submissions")
def submit_file(
    request: Request,
    task_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    require_role(user, UserRole.student)
    load(task_services.get_task, db, user, task_id)
    try:
        task_services.submit_file(db, user, task_id, file.filename or "", file.file.read())
    except services.ServiceError as exc:
        flash(request, str(exc))
    return redirect(f"/tasks/{task_id}")


@router.post("/submissions/{submission_id}/feedback")
def give_feedback(
    request: Request,
    submission_id: int,
    decision: str = Form(""),
    comment: str = Form(""),
    db: Session = Depends(get_db),
):
    user = current_user(request, db)
    require_role(user, UserRole.advisor)
    submission = load(task_services.get_submission, db, user, submission_id)
    try:
        task_services.give_feedback(db, user, submission_id, FeedbackDecision(decision), comment)
    except ValueError:
        flash(request, "Geçerli bir karar seçin.")
    except services.ServiceError as exc:
        flash(request, str(exc))
    return redirect(f"/tasks/{submission.task_id}")


@router.get("/submissions/{submission_id}/download")
def download(request: Request, submission_id: int, db: Session = Depends(get_db)):
    user = current_user(request, db)
    if user is None:
        return redirect("/login")
    submission = load(task_services.get_submission, db, user, submission_id)
    return FileResponse(submission.file_path, filename=submission.file_name)
