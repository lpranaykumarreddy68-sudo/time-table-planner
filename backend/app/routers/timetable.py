"""Routers for Timetable Generation and Viewing (MongoDB)."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo.database import Database

from app.database import get_db
from app.models import clean_doc
from app.schemas import (
    GenerateRequest,
    ScheduleEntryOut,
    TimeConfigOut,
    TimetableResponse,
    TimetableRunSummary,
)
from app.services.scheduler import SchedulingInfeasibleError, generate_timetable

router = APIRouter(prefix="/api/timetable", tags=["Timetable"])


def _serialize_run(run: dict, entry_count: int) -> TimetableRunSummary:
    return TimetableRunSummary(
        id=run["id"],
        name=run["name"],
        status=run["status"],
        solve_time_ms=run["solve_time_ms"],
        objective_score=run.get("objective_score"),
        diagnostics=run.get("diagnostics"),
        is_active=run["is_active"],
        created_at=run["created_at"],
        entry_count=entry_count,
    )


def _hydrate_entries(db: Database, raw_entries: List[dict]) -> List[ScheduleEntryOut]:
    if not raw_entries:
        return []
    classes_map = {c["id"]: c for c in db["class_sections"].find()}
    subjects_map = {s["id"]: s for s in db["subjects"].find()}
    teachers_map = {t["id"]: t for t in db["teachers"].find()}
    rooms_map = {r["id"]: r for r in db["rooms"].find()}

    result: List[ScheduleEntryOut] = []
    for e in raw_entries:
        cls = classes_map.get(e["class_section_id"])
        subj = subjects_map.get(e["subject_id"])
        tch = teachers_map.get(e["teacher_id"])
        rm = rooms_map.get(e["room_id"])
        if not cls or not subj or not tch or not rm:
            continue
        result.append(
            ScheduleEntryOut(
                id=e["id"],
                timetable_run_id=e["timetable_run_id"],
                class_section_id=e["class_section_id"],
                class_name=cls["name"],
                subject_id=e["subject_id"],
                subject_code=subj["code"],
                subject_name=subj["name"],
                subject_type=subj["subject_type"],
                color_index=subj.get("color_index", 0),
                teacher_id=e["teacher_id"],
                teacher_name=tch["name"],
                room_id=e["room_id"],
                room_name=rm["name"],
                room_type=rm["room_type"],
                day=e["day"],
                day_index=e["day_index"],
                period_index=e["period_index"],
                is_lab_session=e["is_lab_session"],
                lab_block_id=e.get("lab_block_id"),
            )
        )
    return result


@router.post("/generate", response_model=TimetableResponse)
def trigger_generation(payload: GenerateRequest, db: Database = Depends(get_db)):
    try:
        result = generate_timetable(
            db,
            run_name=payload.name,
            time_limit_seconds=payload.time_limit_seconds,
        )
    except SchedulingInfeasibleError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": exc.message,
                "reasons": exc.reasons,
            },
        )

    time_config = clean_doc(db["time_configs"].find_one(sort=[("id", -1)]))
    raw_entries = list(
        db["schedule_entries"]
        .find({"timetable_run_id": result.run["id"]})
        .sort([("day_index", 1), ("period_index", 1)])
    )

    return TimetableResponse(
        run=_serialize_run(result.run, len(raw_entries)),
        time_config=TimeConfigOut.model_validate(time_config) if time_config else None,
        entries=_hydrate_entries(db, raw_entries),
    )


@router.get("/active", response_model=TimetableResponse)
def get_active_timetable(
    class_section_id: Optional[int] = Query(default=None),
    teacher_id: Optional[int] = Query(default=None),
    room_id: Optional[int] = Query(default=None),
    run_id: Optional[int] = Query(default=None),
    db: Database = Depends(get_db),
):
    time_config = clean_doc(db["time_configs"].find_one(sort=[("id", -1)]))
    if run_id is not None:
        run = db["timetable_runs"].find_one({"id": run_id})
    else:
        run = db["timetable_runs"].find_one({"is_active": True}, sort=[("id", -1)])

    if not run:
        return TimetableResponse(
            run=None,
            time_config=TimeConfigOut.model_validate(time_config) if time_config else None,
            entries=[],
        )

    query: dict = {"timetable_run_id": run["id"]}
    if class_section_id is not None:
        query["class_section_id"] = class_section_id
    if teacher_id is not None:
        query["teacher_id"] = teacher_id
    if room_id is not None:
        query["room_id"] = room_id

    raw_entries = list(db["schedule_entries"].find(query).sort([("day_index", 1), ("period_index", 1)]))
    total_count = db["schedule_entries"].count_documents({"timetable_run_id": run["id"]})

    return TimetableResponse(
        run=_serialize_run(run, total_count),
        time_config=TimeConfigOut.model_validate(time_config) if time_config else None,
        entries=_hydrate_entries(db, raw_entries),
    )


@router.get("/runs", response_model=List[TimetableRunSummary])
def list_timetable_runs(db: Database = Depends(get_db)):
    runs = list(db["timetable_runs"].find().sort("created_at", -1))
    out: List[TimetableRunSummary] = []
    for r in runs:
        cnt = db["schedule_entries"].count_documents({"timetable_run_id": r["id"]})
        out.append(_serialize_run(r, cnt))
    return out


@router.put("/runs/{run_id}/activate", response_model=TimetableRunSummary)
def activate_run(run_id: int, db: Database = Depends(get_db)):
    run = db["timetable_runs"].find_one({"id": run_id})
    if not run:
        raise HTTPException(status_code=404, detail="Timetable run not found.")
    db["timetable_runs"].update_many({"is_active": True}, {"$set": {"is_active": False}})
    db["timetable_runs"].update_one({"id": run_id}, {"$set": {"is_active": True}})
    updated = db["timetable_runs"].find_one({"id": run_id})
    cnt = db["schedule_entries"].count_documents({"timetable_run_id": run_id})
    return _serialize_run(updated, cnt)


@router.delete("/runs/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_run(run_id: int, db: Database = Depends(get_db)):
    res = db["timetable_runs"].delete_one({"id": run_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Timetable run not found.")
    db["schedule_entries"].delete_many({"timetable_run_id": run_id})
