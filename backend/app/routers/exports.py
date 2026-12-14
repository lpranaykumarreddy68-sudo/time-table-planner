"""Export routers for CSV, Excel (.xlsx), and PDF timetables (MongoDB)."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pymongo.database import Database

from app.database import get_db
from app.models import clean_doc
from app.services.exporter import generate_csv_bytes, generate_excel_bytes, generate_pdf_bytes

router = APIRouter(prefix="/api/exports", tags=["Exports"])


def _load_export_context(db: Database, run_id: Optional[int]):
    time_config = clean_doc(db["time_configs"].find_one(sort=[("id", -1)]))
    if not time_config:
        raise HTTPException(status_code=400, detail="Time configuration not found.")

    if run_id is not None:
        run = clean_doc(db["timetable_runs"].find_one({"id": run_id}))
    else:
        run = clean_doc(db["timetable_runs"].find_one({"is_active": True}, sort=[("id", -1)]))

    if not run:
        raise HTTPException(status_code=404, detail="No generated timetable found to export.")

    classes_map = {c["id"]: c for c in db["class_sections"].find()}
    subjects_map = {s["id"]: s for s in db["subjects"].find()}
    teachers_map = {t["id"]: t for t in db["teachers"].find()}
    rooms_map = {r["id"]: r for r in db["rooms"].find()}

    raw_entries = list(db["schedule_entries"].find({"timetable_run_id": run["id"]}))
    entries: List[dict] = []
    for e in raw_entries:
        cls = classes_map.get(e["class_section_id"])
        subj = subjects_map.get(e["subject_id"])
        tch = teachers_map.get(e["teacher_id"])
        rm = rooms_map.get(e["room_id"])
        if not cls or not subj or not tch or not rm:
            continue
        entries.append({
            "id": e["id"],
            "timetable_run_id": e["timetable_run_id"],
            "class_section_id": e["class_section_id"],
            "class_name": cls["name"],
            "subject_id": e["subject_id"],
            "subject_code": subj["code"],
            "subject_name": subj["name"],
            "subject_type": subj["subject_type"],
            "teacher_id": e["teacher_id"],
            "teacher_name": tch["name"],
            "room_id": e["room_id"],
            "room_name": rm["name"],
            "day": e["day"],
            "day_index": e["day_index"],
            "period_index": e["period_index"],
            "is_lab_session": e["is_lab_session"],
        })

    return run, time_config, entries


@router.get("/csv")
def export_csv(
    view_type: str = Query(default="all", pattern="^(all|class|teacher|room)$"),
    entity_id: Optional[int] = Query(default=None),
    run_id: Optional[int] = Query(default=None),
    db: Database = Depends(get_db),
):
    run, time_config, entries = _load_export_context(db, run_id)
    content = generate_csv_bytes(run, time_config, entries, view_type=view_type, entity_id=entity_id)
    filename = f"timetable_{view_type}.csv"
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/excel")
def export_excel(
    view_type: str = Query(default="class", pattern="^(all|class|teacher|room)$"),
    entity_id: Optional[int] = Query(default=None),
    run_id: Optional[int] = Query(default=None),
    db: Database = Depends(get_db),
):
    run, time_config, entries = _load_export_context(db, run_id)
    content = generate_excel_bytes(run, time_config, entries, view_type=view_type, entity_id=entity_id)
    filename = f"timetable_{view_type}.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/pdf")
def export_pdf(
    view_type: str = Query(default="class", pattern="^(all|class|teacher|room)$"),
    entity_id: Optional[int] = Query(default=None),
    run_id: Optional[int] = Query(default=None),
    db: Database = Depends(get_db),
):
    run, time_config, entries = _load_export_context(db, run_id)
    content = generate_pdf_bytes(run, time_config, entries, view_type=view_type, entity_id=entity_id)
    filename = f"timetable_{view_type}.pdf"
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
