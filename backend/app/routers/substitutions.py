"""Router for Teacher Absence & Substitution Finder (MongoDB)."""

from typing import Dict, List, Set
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.database import Database

from app.database import get_db, get_next_sequence
from app.models import utcnow
from app.schemas import (
    AffectedSlotOut,
    AssignSubstituteRequest,
    FreeTeacherCandidate,
    TeacherAbsenceCreate,
    TeacherAbsenceOut,
)

router = APIRouter(prefix="/api/substitutions", tags=["Substitutions"])


def _build_absence_out(absence: dict, db: Database) -> TeacherAbsenceOut:
    active_run = db["timetable_runs"].find_one({"is_active": True}, sort=[("id", -1)])
    time_config = db["time_configs"].find_one(sort=[("id", -1)])
    slot_map = {s["index"]: s for s in time_config.get("period_slots", [])} if time_config else {}

    teacher_doc = db["teachers"].find_one({"id": absence["teacher_id"]})
    teacher_name = teacher_doc["name"] if teacher_doc else f"Teacher #{absence['teacher_id']}"

    affected_slots: List[AffectedSlotOut] = []

    if active_run:
        all_entries = list(db["schedule_entries"].find({"timetable_run_id": active_run["id"]}))
        all_teachers = list(db["teachers"].find().sort("name", 1))
        classes_map = {c["id"]: c for c in db["class_sections"].find()}
        subjects_map = {s["id"]: s for s in db["subjects"].find()}
        rooms_map = {r["id"]: r for r in db["rooms"].find()}

        absent_on_day: Set[int] = {
            a["teacher_id"]
            for a in db["teacher_absences"].find({"day": absence["day"]}, {"teacher_id": 1})
        }

        busy_at_slot: Dict[int, Set[int]] = {}
        daily_load: Dict[int, int] = {t["id"]: 0 for t in all_teachers}
        weekly_load: Dict[int, int] = {t["id"]: 0 for t in all_teachers}

        for e in all_entries:
            weekly_load[e["teacher_id"]] = weekly_load.get(e["teacher_id"], 0) + 1
            if e["day"] == absence["day"]:
                daily_load[e["teacher_id"]] = daily_load.get(e["teacher_id"], 0) + 1
                busy_at_slot.setdefault(e["period_index"], set()).add(e["teacher_id"])

        saved_subs: Dict[int, dict] = {
            s["schedule_entry_id"]: s
            for s in db["substitution_assignments"].find({"absence_id": absence["id"]})
        }

        teacher_entries = sorted(
            [e for e in all_entries if e["teacher_id"] == absence["teacher_id"] and e["day"] == absence["day"]],
            key=lambda x: x["period_index"],
        )

        for e in teacher_entries:
            cls = classes_map.get(e["class_section_id"])
            subj = subjects_map.get(e["subject_id"])
            rm = rooms_map.get(e["room_id"])
            if not cls or not subj or not rm:
                continue

            slot_meta = slot_map.get(e["period_index"], {})
            busy_teachers = busy_at_slot.get(e["period_index"], set())
            candidates: List[FreeTeacherCandidate] = []

            for t in all_teachers:
                tid = t["id"]
                if tid == absence["teacher_id"] or tid in absent_on_day or tid in busy_teachers:
                    continue
                qualified = e["subject_id"] in (t.get("subject_ids") or [])
                d_load = daily_load.get(tid, 0)
                w_load = weekly_load.get(tid, 0)
                candidates.append(
                    FreeTeacherCandidate(
                        teacher_id=tid,
                        name=t["name"],
                        employee_code=t["employee_code"],
                        qualified_for_subject=qualified,
                        daily_load_on_day=d_load,
                        max_hours_per_day=t["max_hours_per_day"],
                        weekly_load=w_load,
                        max_hours_per_week=t["max_hours_per_week"],
                        within_daily_limit=(d_load + 1) <= t["max_hours_per_day"],
                    )
                )

            candidates.sort(
                key=lambda c: (
                    not c.qualified_for_subject,
                    not c.within_daily_limit,
                    c.daily_load_on_day,
                    c.weekly_load,
                    c.name,
                )
            )

            assigned = saved_subs.get(e["id"])
            sub_name = None
            if assigned:
                sub_t = next((t for t in all_teachers if t["id"] == assigned["substitute_teacher_id"]), None)
                sub_name = sub_t["name"] if sub_t else None

            affected_slots.append(
                AffectedSlotOut(
                    schedule_entry_id=e["id"],
                    day=e["day"],
                    period_index=e["period_index"],
                    period_label=slot_meta.get("label", f"P{e['period_index']}"),
                    start_time=slot_meta.get("start_time", ""),
                    end_time=slot_meta.get("end_time", ""),
                    class_section_id=e["class_section_id"],
                    class_name=cls["name"],
                    subject_id=e["subject_id"],
                    subject_code=subj["code"],
                    subject_name=subj["name"],
                    subject_type=subj["subject_type"],
                    room_name=rm["name"],
                    assigned_substitute_id=assigned["substitute_teacher_id"] if assigned else None,
                    assigned_substitute_name=sub_name,
                    available_teachers=candidates,
                )
            )

    return TeacherAbsenceOut(
        id=absence["id"],
        teacher_id=absence["teacher_id"],
        teacher_name=teacher_name,
        day=absence["day"],
        date_label=absence.get("date_label"),
        reason=absence.get("reason"),
        created_at=absence["created_at"],
        affected_slots=affected_slots,
    )


@router.get("", response_model=List[TeacherAbsenceOut])
def list_absences(db: Database = Depends(get_db)):
    absences = list(db["teacher_absences"].find().sort("created_at", -1))
    return [_build_absence_out(a, db) for a in absences]


@router.post("/absences", response_model=TeacherAbsenceOut, status_code=status.HTTP_201_CREATED)
def mark_teacher_absent(payload: TeacherAbsenceCreate, db: Database = Depends(get_db)):
    teacher = db["teachers"].find_one({"id": payload.teacher_id})
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found.")

    time_config = db["time_configs"].find_one(sort=[("id", -1)])
    if time_config and payload.day not in (time_config.get("working_days") or []):
        raise HTTPException(
            status_code=400,
            detail=f"'{payload.day}' is not in the configured working days ({', '.join(time_config['working_days'])}).",
        )

    existing = db["teacher_absences"].find_one({"teacher_id": payload.teacher_id, "day": payload.day})
    if existing:
        db["teacher_absences"].update_one(
            {"id": existing["id"]},
            {"$set": {"date_label": payload.date_label, "reason": payload.reason}},
        )
        updated = db["teacher_absences"].find_one({"id": existing["id"]})
        return _build_absence_out(updated, db)

    doc = {
        "id": get_next_sequence(db, "teacher_absences"),
        "teacher_id": payload.teacher_id,
        "day": payload.day,
        "date_label": payload.date_label,
        "reason": payload.reason,
        "created_at": utcnow(),
    }
    db["teacher_absences"].insert_one(doc)
    return _build_absence_out(doc, db)


@router.post("/assign", response_model=TeacherAbsenceOut)
def assign_substitute(payload: AssignSubstituteRequest, db: Database = Depends(get_db)):
    absence = db["teacher_absences"].find_one({"id": payload.absence_id})
    if not absence:
        raise HTTPException(status_code=404, detail="Absence record not found.")

    entry = db["schedule_entries"].find_one({"id": payload.schedule_entry_id})
    if not entry:
        raise HTTPException(status_code=404, detail="Schedule entry not found.")

    sub_teacher = db["teachers"].find_one({"id": payload.substitute_teacher_id})
    if not sub_teacher:
        raise HTTPException(status_code=404, detail="Substitute teacher not found.")

    conflict = db["schedule_entries"].find_one({
        "timetable_run_id": entry["timetable_run_id"],
        "day": entry["day"],
        "period_index": entry["period_index"],
        "teacher_id": payload.substitute_teacher_id,
    })
    if conflict:
        cls = db["class_sections"].find_one({"id": conflict["class_section_id"]})
        cls_name = cls["name"] if cls else f"Class #{conflict['class_section_id']}"
        raise HTTPException(
            status_code=400,
            detail=f"{sub_teacher['name']} is already teaching {cls_name} in that period.",
        )

    existing = db["substitution_assignments"].find_one({
        "absence_id": payload.absence_id,
        "schedule_entry_id": payload.schedule_entry_id,
    })
    if existing:
        db["substitution_assignments"].update_one(
            {"id": existing["id"]},
            {"$set": {"substitute_teacher_id": payload.substitute_teacher_id}},
        )
    else:
        db["substitution_assignments"].insert_one({
            "id": get_next_sequence(db, "substitution_assignments"),
            "absence_id": payload.absence_id,
            "schedule_entry_id": payload.schedule_entry_id,
            "substitute_teacher_id": payload.substitute_teacher_id,
            "created_at": utcnow(),
        })

    return _build_absence_out(absence, db)


@router.delete("/absences/{absence_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_absence(absence_id: int, db: Database = Depends(get_db)):
    res = db["teacher_absences"].delete_one({"id": absence_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Absence record not found.")
    db["substitution_assignments"].delete_many({"absence_id": absence_id})
