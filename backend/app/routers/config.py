"""Routers for Time Configuration and Dashboard Overview (MongoDB)."""

from concurrent.futures import ThreadPoolExecutor
from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.database import get_db, get_next_sequence
from app.models import clean_doc, utcnow
from app.schemas import DashboardStats, TimeConfigBase, TimeConfigOut, TimetableRunSummary

router = APIRouter(prefix="/api", tags=["Configuration & Dashboard"])

DEFAULT_SLOTS = [
    {"index": 1, "label": "Period 1", "start_time": "09:00", "end_time": "09:50", "is_break": False, "break_name": None},
    {"index": 2, "label": "Period 2", "start_time": "09:50", "end_time": "10:40", "is_break": False, "break_name": None},
    {"index": 3, "label": "Period 3", "start_time": "10:40", "end_time": "11:30", "is_break": False, "break_name": None},
    {"index": 4, "label": "Lunch Break", "start_time": "11:30", "end_time": "12:20", "is_break": True, "break_name": "Lunch Break"},
    {"index": 5, "label": "Period 4", "start_time": "12:20", "end_time": "13:10", "is_break": False, "break_name": None},
    {"index": 6, "label": "Period 5", "start_time": "13:10", "end_time": "14:00", "is_break": False, "break_name": None},
    {"index": 7, "label": "Period 6", "start_time": "14:00", "end_time": "14:50", "is_break": False, "break_name": None},
]


@router.get("/config/time", response_model=TimeConfigOut)
def get_time_config(db: Database = Depends(get_db)):
    cfg = db["time_configs"].find_one(sort=[("id", -1)])
    if not cfg:
        cfg = {
            "id": get_next_sequence(db, "time_configs"),
            "institution_name": "Apex Institute of Technology",
            "working_days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
            "periods_per_day": 6,
            "period_slots": DEFAULT_SLOTS,
            "updated_at": utcnow(),
        }
        db["time_configs"].insert_one(cfg)
    return clean_doc(cfg)


@router.put("/config/time", response_model=TimeConfigOut)
def upsert_time_config(payload: TimeConfigBase, db: Database = Depends(get_db)):
    slots_data = [s.model_dump() for s in payload.period_slots]
    existing = db["time_configs"].find_one(sort=[("id", -1)])
    now = utcnow()
    if not existing:
        doc = {
            "id": get_next_sequence(db, "time_configs"),
            "institution_name": payload.institution_name.strip(),
            "working_days": payload.working_days,
            "periods_per_day": payload.periods_per_day,
            "period_slots": slots_data,
            "updated_at": now,
        }
        db["time_configs"].insert_one(doc)
        return clean_doc(doc)

    # Keep only one canonical config document
    db["time_configs"].delete_many({"id": {"$ne": existing["id"]}})
    db["time_configs"].update_one(
        {"id": existing["id"]},
        {
            "$set": {
                "institution_name": payload.institution_name.strip(),
                "working_days": payload.working_days,
                "periods_per_day": payload.periods_per_day,
                "period_slots": slots_data,
                "updated_at": now,
            }
        },
    )
    updated = db["time_configs"].find_one({"id": existing["id"]})
    return clean_doc(updated)


@router.get("/dashboard", response_model=DashboardStats)
def get_dashboard_stats(db: Database = Depends(get_db)):
    with ThreadPoolExecutor(max_workers=6) as pool:
        f_subjects = pool.submit(lambda: {s["id"]: s for s in db["subjects"].find({}, {"_id": 0, "id": 1, "weekly_hours": 1})})
        f_teachers = pool.submit(lambda: list(db["teachers"].find({}, {"_id": 0, "id": 1, "name": 1, "max_hours_per_week": 1}).sort("name", 1)))
        f_classes = pool.submit(lambda: list(db["class_sections"].find({}, {"_id": 0, "id": 1, "name": 1}).sort("name", 1)))
        f_mappings = pool.submit(lambda: list(db["course_mappings"].find({}, {"_id": 0, "subject_id": 1, "teacher_id": 1, "class_section_id": 1})))
        f_active_run = pool.submit(lambda: db["timetable_runs"].find_one({"is_active": True}, sort=[("id", -1)]))
        f_depts_cnt = pool.submit(lambda: db["departments"].count_documents({}))
        f_rooms = pool.submit(lambda: list(db["rooms"].find({}, {"_id": 0, "room_type": 1})))

        subjects_by_id = f_subjects.result()
        teachers = f_teachers.result()
        classes = f_classes.result()
        mappings = f_mappings.result()
        active_run = f_active_run.result()
        departments_count = f_depts_cnt.result()
        rooms_list = f_rooms.result()

    rooms_count = sum(1 for r in rooms_list if r.get("room_type") == "Classroom")
    labs_count = sum(1 for r in rooms_list if r.get("room_type") == "Lab")

    teacher_hours = {t["id"]: 0 for t in teachers}
    class_hours = {c["id"]: 0 for c in classes}
    total_mapped_hours = 0

    for m in mappings:
        subj = subjects_by_id.get(m["subject_id"])
        if not subj:
            continue
        hrs = int(subj["weekly_hours"])
        total_mapped_hours += hrs
        teacher_hours[m["teacher_id"]] = teacher_hours.get(m["teacher_id"], 0) + hrs
        class_hours[m["class_section_id"]] = class_hours.get(m["class_section_id"], 0) + hrs

    active_run_summary = None
    if active_run:
        entry_count = db["schedule_entries"].count_documents({"timetable_run_id": active_run["id"]})
        active_run_summary = TimetableRunSummary(
            id=active_run["id"],
            name=active_run["name"],
            status=active_run["status"],
            solve_time_ms=active_run["solve_time_ms"],
            objective_score=active_run.get("objective_score"),
            diagnostics=active_run.get("diagnostics"),
            is_active=active_run["is_active"],
            created_at=active_run["created_at"],
            entry_count=entry_count,
        )

    return DashboardStats(
        departments_count=departments_count,
        classes_count=len(classes),
        subjects_count=len(subjects_by_id),
        teachers_count=len(teachers),
        rooms_count=rooms_count,
        labs_count=labs_count,
        mappings_count=len(mappings),
        total_mapped_hours=total_mapped_hours,
        active_run=active_run_summary,
        teacher_workloads=[
            {
                "id": t["id"],
                "name": t["name"],
                "assigned_hours": teacher_hours.get(t["id"], 0),
                "max_hours_per_week": t["max_hours_per_week"],
            }
            for t in teachers
        ],
        class_loads=[
            {
                "id": c["id"],
                "name": c["name"],
                "assigned_hours": class_hours.get(c["id"], 0),
            }
            for c in classes
        ],
    )
