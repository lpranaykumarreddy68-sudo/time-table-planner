"""CRUD routers for Departments, Classes, Subjects, Teachers, Rooms, and Course Mappings (MongoDB)."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.database import get_db, get_next_sequence
from app.models import clean_doc, norm_code, norm_text
from app.schemas import (
    ClassSectionCreate,
    ClassSectionOut,
    CourseMappingCreate,
    CourseMappingOut,
    DepartmentCreate,
    DepartmentOut,
    RoomCreate,
    RoomOut,
    SubjectCreate,
    SubjectOut,
    TeacherCreate,
    TeacherOut,
)

router = APIRouter(prefix="/api", tags=["Academic Data"])


def _mapping_to_out(
    m: dict,
    classes_map: dict,
    subjects_map: dict,
    teachers_map: dict,
    rooms_map: dict,
) -> CourseMappingOut:
    cls = classes_map.get(m["class_section_id"])
    subj = subjects_map.get(m["subject_id"])
    tch = teachers_map.get(m["teacher_id"])
    pref = rooms_map.get(m.get("preferred_room_id"))
    return CourseMappingOut(
        id=m["id"],
        class_section_id=m["class_section_id"],
        subject_id=m["subject_id"],
        teacher_id=m["teacher_id"],
        preferred_room_id=m.get("preferred_room_id"),
        class_name=cls["name"] if cls else None,
        subject_code=subj["code"] if subj else None,
        subject_name=subj["name"] if subj else None,
        subject_type=subj["subject_type"] if subj else None,
        weekly_hours=subj["weekly_hours"] if subj else None,
        teacher_name=tch["name"] if tch else None,
        preferred_room_name=pref["name"] if pref else None,
    )


def _hydrated_mapping(db: Database, m: dict) -> CourseMappingOut:
    cls = db["class_sections"].find_one({"id": m["class_section_id"]})
    subj = db["subjects"].find_one({"id": m["subject_id"]})
    tch = db["teachers"].find_one({"id": m["teacher_id"]})
    pref = db["rooms"].find_one({"id": m["preferred_room_id"]}) if m.get("preferred_room_id") is not None else None
    return CourseMappingOut(
        id=m["id"],
        class_section_id=m["class_section_id"],
        subject_id=m["subject_id"],
        teacher_id=m["teacher_id"],
        preferred_room_id=m.get("preferred_room_id"),
        class_name=cls["name"] if cls else None,
        subject_code=subj["code"] if subj else None,
        subject_name=subj["name"] if subj else None,
        subject_type=subj["subject_type"] if subj else None,
        weekly_hours=subj["weekly_hours"] if subj else None,
        teacher_name=tch["name"] if tch else None,
        preferred_room_name=pref["name"] if pref else None,
    )


# ── Departments ─────────────────────────────────────────────────────────────────

@router.get("/departments", response_model=List[DepartmentOut])
def list_departments(db: Database = Depends(get_db)):
    return [clean_doc(d) for d in db["departments"].find().sort("name", 1)]


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(payload: DepartmentCreate, db: Database = Depends(get_db)):
    name = " ".join(payload.name.strip().split())
    code = " ".join(payload.code.strip().split()).upper()
    name_n = norm_text(name)
    code_n = norm_code(code)

    if db["departments"].find_one({"$or": [{"name_norm": name_n}, {"code_norm": code_n}]}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Department '{name}' ({code}) already exists.",
        )

    doc = {
        "id": get_next_sequence(db, "departments"),
        "name": name,
        "code": code,
        "name_norm": name_n,
        "code_norm": code_n,
    }
    try:
        db["departments"].insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Department '{name}' ({code}) already exists.",
        )
    return clean_doc(doc)


@router.put("/departments/{dept_id}", response_model=DepartmentOut)
def update_department(dept_id: int, payload: DepartmentCreate, db: Database = Depends(get_db)):
    if not db["departments"].find_one({"id": dept_id}):
        raise HTTPException(status_code=404, detail="Department not found.")

    name = " ".join(payload.name.strip().split())
    code = " ".join(payload.code.strip().split()).upper()
    name_n = norm_text(name)
    code_n = norm_code(code)

    if db["departments"].find_one({"id": {"$ne": dept_id}, "$or": [{"name_norm": name_n}, {"code_norm": code_n}]}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Another department with name '{name}' or code '{code}' already exists.",
        )

    db["departments"].update_one(
        {"id": dept_id},
        {"$set": {"name": name, "code": code, "name_norm": name_n, "code_norm": code_n}},
    )
    return clean_doc(db["departments"].find_one({"id": dept_id}))


@router.delete("/departments/{dept_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(dept_id: int, db: Database = Depends(get_db)):
    res = db["departments"].delete_one({"id": dept_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Department not found.")
    # Cascade clean classes in this department and null out optional refs
    cls_ids = [c["id"] for c in db["class_sections"].find({"department_id": dept_id}, {"id": 1})]
    if cls_ids:
        db["class_sections"].delete_many({"id": {"$in": cls_ids}})
        db["course_mappings"].delete_many({"class_section_id": {"$in": cls_ids}})
        db["schedule_entries"].delete_many({"class_section_id": {"$in": cls_ids}})
    db["subjects"].update_many({"department_id": dept_id}, {"$set": {"department_id": None}})
    db["teachers"].update_many({"department_id": dept_id}, {"$set": {"department_id": None}})
    db["rooms"].update_many({"department_id": dept_id}, {"$set": {"department_id": None}})


# ── Class Sections ──────────────────────────────────────────────────────────────

@router.get("/classes", response_model=List[ClassSectionOut])
def list_classes(db: Database = Depends(get_db)):
    return [clean_doc(c) for c in db["class_sections"].find().sort("name", 1)]


@router.post("/classes", response_model=ClassSectionOut, status_code=status.HTTP_201_CREATED)
def create_class(payload: ClassSectionCreate, db: Database = Depends(get_db)):
    if not db["departments"].find_one({"id": payload.department_id}):
        raise HTTPException(status_code=400, detail="Invalid department_id.")

    name = " ".join(payload.name.strip().split())
    name_n = norm_text(name)
    if db["class_sections"].find_one({"name_norm": name_n}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Class/Section '{name}' already exists.",
        )

    doc = {
        "id": get_next_sequence(db, "class_sections"),
        "name": name,
        "name_norm": name_n,
        "department_id": payload.department_id,
        "year_or_semester": payload.year_or_semester.strip(),
        "section": payload.section.strip(),
        "student_count": payload.student_count,
    }
    try:
        db["class_sections"].insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Class/Section '{name}' already exists.")
    return clean_doc(doc)


@router.put("/classes/{class_id}", response_model=ClassSectionOut)
def update_class(class_id: int, payload: ClassSectionCreate, db: Database = Depends(get_db)):
    if not db["class_sections"].find_one({"id": class_id}):
        raise HTTPException(status_code=404, detail="Class section not found.")
    if not db["departments"].find_one({"id": payload.department_id}):
        raise HTTPException(status_code=400, detail="Invalid department_id.")

    name = " ".join(payload.name.strip().split())
    name_n = norm_text(name)
    if db["class_sections"].find_one({"id": {"$ne": class_id}, "name_norm": name_n}):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Class/Section '{name}' already exists.")

    db["class_sections"].update_one(
        {"id": class_id},
        {
            "$set": {
                "name": name,
                "name_norm": name_n,
                "department_id": payload.department_id,
                "year_or_semester": payload.year_or_semester.strip(),
                "section": payload.section.strip(),
                "student_count": payload.student_count,
            }
        },
    )
    return clean_doc(db["class_sections"].find_one({"id": class_id}))


@router.delete("/classes/{class_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_class(class_id: int, db: Database = Depends(get_db)):
    res = db["class_sections"].delete_one({"id": class_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Class section not found.")
    db["course_mappings"].delete_many({"class_section_id": class_id})
    db["schedule_entries"].delete_many({"class_section_id": class_id})


# ── Subjects ────────────────────────────────────────────────────────────────────

@router.get("/subjects", response_model=List[SubjectOut])
def list_subjects(db: Database = Depends(get_db)):
    return [clean_doc(s) for s in db["subjects"].find().sort("code", 1)]


@router.post("/subjects", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
def create_subject(payload: SubjectCreate, db: Database = Depends(get_db)):
    code = " ".join(payload.code.strip().split()).upper()
    name = " ".join(payload.name.strip().split())
    code_n = norm_code(code)
    name_n = norm_text(name)

    if db["subjects"].find_one({"$or": [{"code_norm": code_n}, {"name_norm": name_n}]}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Subject with code '{code}' or name '{name}' already exists.",
        )

    doc = {
        "id": get_next_sequence(db, "subjects"),
        "code": code,
        "code_norm": code_n,
        "name": name,
        "name_norm": name_n,
        "subject_type": payload.subject_type,
        "weekly_hours": payload.weekly_hours,
        "lab_block_size": payload.lab_block_size,
        "department_id": payload.department_id,
        "color_index": payload.color_index,
    }
    try:
        db["subjects"].insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Subject with code '{code}' or name '{name}' already exists.",
        )
    return clean_doc(doc)


@router.put("/subjects/{subject_id}", response_model=SubjectOut)
def update_subject(subject_id: int, payload: SubjectCreate, db: Database = Depends(get_db)):
    if not db["subjects"].find_one({"id": subject_id}):
        raise HTTPException(status_code=404, detail="Subject not found.")

    code = " ".join(payload.code.strip().split()).upper()
    name = " ".join(payload.name.strip().split())
    code_n = norm_code(code)
    name_n = norm_text(name)

    if db["subjects"].find_one({"id": {"$ne": subject_id}, "$or": [{"code_norm": code_n}, {"name_norm": name_n}]}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Another subject with code '{code}' or name '{name}' already exists.",
        )

    db["subjects"].update_one(
        {"id": subject_id},
        {
            "$set": {
                "code": code,
                "code_norm": code_n,
                "name": name,
                "name_norm": name_n,
                "subject_type": payload.subject_type,
                "weekly_hours": payload.weekly_hours,
                "lab_block_size": payload.lab_block_size,
                "department_id": payload.department_id,
                "color_index": payload.color_index,
            }
        },
    )
    return clean_doc(db["subjects"].find_one({"id": subject_id}))


@router.delete("/subjects/{subject_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subject(subject_id: int, db: Database = Depends(get_db)):
    res = db["subjects"].delete_one({"id": subject_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Subject not found.")
    db["course_mappings"].delete_many({"subject_id": subject_id})
    db["schedule_entries"].delete_many({"subject_id": subject_id})
    db["teachers"].update_many({}, {"$pull": {"subject_ids": subject_id}})


# ── Teachers ────────────────────────────────────────────────────────────────────

@router.get("/teachers", response_model=List[TeacherOut])
def list_teachers(db: Database = Depends(get_db)):
    return [clean_doc(t) for t in db["teachers"].find().sort("name", 1)]


@router.post("/teachers", response_model=TeacherOut, status_code=status.HTTP_201_CREATED)
def create_teacher(payload: TeacherCreate, db: Database = Depends(get_db)):
    emp_code = " ".join(payload.employee_code.strip().split()).upper()
    name = " ".join(payload.name.strip().split())
    email = payload.email.strip() if payload.email and payload.email.strip() else None

    emp_n = norm_code(emp_code)
    name_n = norm_text(name)
    email_n = norm_text(email) if email else None

    dup_clauses = [{"employee_code_norm": emp_n}, {"name_norm": name_n}]
    if email_n:
        dup_clauses.append({"email_norm": email_n})

    if db["teachers"].find_one({"$or": dup_clauses}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Teacher with employee code '{emp_code}', name '{name}', or email '{email}' already exists.",
        )

    doc = {
        "id": get_next_sequence(db, "teachers"),
        "employee_code": emp_code,
        "employee_code_norm": emp_n,
        "name": name,
        "name_norm": name_n,
        "email": email,
        "department_id": payload.department_id,
        "max_hours_per_day": payload.max_hours_per_day,
        "max_hours_per_week": payload.max_hours_per_week,
        "subject_ids": list(dict.fromkeys(payload.subject_ids)),
    }
    if email_n:
        doc["email_norm"] = email_n

    try:
        db["teachers"].insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Teacher '{name}' ({emp_code}) already exists.",
        )
    return clean_doc(doc)


@router.put("/teachers/{teacher_id}", response_model=TeacherOut)
def update_teacher(teacher_id: int, payload: TeacherCreate, db: Database = Depends(get_db)):
    if not db["teachers"].find_one({"id": teacher_id}):
        raise HTTPException(status_code=404, detail="Teacher not found.")

    emp_code = " ".join(payload.employee_code.strip().split()).upper()
    name = " ".join(payload.name.strip().split())
    email = payload.email.strip() if payload.email and payload.email.strip() else None

    emp_n = norm_code(emp_code)
    name_n = norm_text(name)
    email_n = norm_text(email) if email else None

    dup_clauses = [{"employee_code_norm": emp_n}, {"name_norm": name_n}]
    if email_n:
        dup_clauses.append({"email_norm": email_n})

    if db["teachers"].find_one({"id": {"$ne": teacher_id}, "$or": dup_clauses}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Another teacher with code '{emp_code}', name '{name}', or email '{email}' already exists.",
        )

    update_fields = {
        "employee_code": emp_code,
        "employee_code_norm": emp_n,
        "name": name,
        "name_norm": name_n,
        "email": email,
        "department_id": payload.department_id,
        "max_hours_per_day": payload.max_hours_per_day,
        "max_hours_per_week": payload.max_hours_per_week,
        "subject_ids": list(dict.fromkeys(payload.subject_ids)),
    }
    update_op = {"$set": update_fields}
    if email_n:
        update_fields["email_norm"] = email_n
    else:
        update_op["$unset"] = {"email_norm": ""}

    db["teachers"].update_one({"id": teacher_id}, update_op)
    return clean_doc(db["teachers"].find_one({"id": teacher_id}))


@router.delete("/teachers/{teacher_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_teacher(teacher_id: int, db: Database = Depends(get_db)):
    res = db["teachers"].delete_one({"id": teacher_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Teacher not found.")
    db["course_mappings"].delete_many({"teacher_id": teacher_id})
    db["schedule_entries"].delete_many({"teacher_id": teacher_id})
    abs_ids = [a["id"] for a in db["teacher_absences"].find({"teacher_id": teacher_id}, {"id": 1})]
    if abs_ids:
        db["teacher_absences"].delete_many({"id": {"$in": abs_ids}})
        db["substitution_assignments"].delete_many({"absence_id": {"$in": abs_ids}})
    db["substitution_assignments"].delete_many({"substitute_teacher_id": teacher_id})


# ── Rooms & Labs ────────────────────────────────────────────────────────────────

@router.get("/rooms", response_model=List[RoomOut])
def list_rooms(db: Database = Depends(get_db)):
    return [clean_doc(r) for r in db["rooms"].find().sort([("room_type", 1), ("name", 1)])]


@router.post("/rooms", response_model=RoomOut, status_code=status.HTTP_201_CREATED)
def create_room(payload: RoomCreate, db: Database = Depends(get_db)):
    name = " ".join(payload.name.strip().split())
    name_n = norm_text(name)

    if db["rooms"].find_one({"name_norm": name_n}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Room/Lab '{name}' already exists.",
        )

    doc = {
        "id": get_next_sequence(db, "rooms"),
        "name": name,
        "name_norm": name_n,
        "room_type": payload.room_type,
        "capacity": payload.capacity,
        "department_id": payload.department_id,
    }
    try:
        db["rooms"].insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Room/Lab '{name}' already exists.")
    return clean_doc(doc)


@router.put("/rooms/{room_id}", response_model=RoomOut)
def update_room(room_id: int, payload: RoomCreate, db: Database = Depends(get_db)):
    if not db["rooms"].find_one({"id": room_id}):
        raise HTTPException(status_code=404, detail="Room not found.")

    name = " ".join(payload.name.strip().split())
    name_n = norm_text(name)
    if db["rooms"].find_one({"id": {"$ne": room_id}, "name_norm": name_n}):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Room/Lab '{name}' already exists.")

    db["rooms"].update_one(
        {"id": room_id},
        {
            "$set": {
                "name": name,
                "name_norm": name_n,
                "room_type": payload.room_type,
                "capacity": payload.capacity,
                "department_id": payload.department_id,
            }
        },
    )
    return clean_doc(db["rooms"].find_one({"id": room_id}))


@router.delete("/rooms/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_room(room_id: int, db: Database = Depends(get_db)):
    res = db["rooms"].delete_one({"id": room_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Room not found.")
    db["course_mappings"].update_many({"preferred_room_id": room_id}, {"$set": {"preferred_room_id": None}})
    db["schedule_entries"].delete_many({"room_id": room_id})


# ── Course Mappings ─────────────────────────────────────────────────────────────

@router.get("/mappings", response_model=List[CourseMappingOut])
def list_mappings(db: Database = Depends(get_db)):
    classes_map = {c["id"]: c for c in db["class_sections"].find()}
    subjects_map = {s["id"]: s for s in db["subjects"].find()}
    teachers_map = {t["id"]: t for t in db["teachers"].find()}
    rooms_map = {r["id"]: r for r in db["rooms"].find()}

    rows = list(db["course_mappings"].find().sort("id", 1))
    return [_mapping_to_out(m, classes_map, subjects_map, teachers_map, rooms_map) for m in rows]


@router.post("/mappings", response_model=CourseMappingOut, status_code=status.HTTP_201_CREATED)
def create_mapping(payload: CourseMappingCreate, db: Database = Depends(get_db)):
    if not db["class_sections"].find_one({"id": payload.class_section_id}):
        raise HTTPException(status_code=400, detail="Class section not found.")
    if not db["subjects"].find_one({"id": payload.subject_id}):
        raise HTTPException(status_code=400, detail="Subject not found.")
    if not db["teachers"].find_one({"id": payload.teacher_id}):
        raise HTTPException(status_code=400, detail="Teacher not found.")
    if payload.preferred_room_id is not None and not db["rooms"].find_one({"id": payload.preferred_room_id}):
        raise HTTPException(status_code=400, detail="Preferred room not found.")

    if db["course_mappings"].find_one({
        "class_section_id": payload.class_section_id,
        "subject_id": payload.subject_id,
    }):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This subject is already mapped to the selected class section.",
        )

    doc = {
        "id": get_next_sequence(db, "course_mappings"),
        "class_section_id": payload.class_section_id,
        "subject_id": payload.subject_id,
        "teacher_id": payload.teacher_id,
        "preferred_room_id": payload.preferred_room_id,
    }
    try:
        db["course_mappings"].insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This subject is already mapped to the selected class section.",
        )
    return _hydrated_mapping(db, doc)


@router.put("/mappings/{mapping_id}", response_model=CourseMappingOut)
def update_mapping(mapping_id: int, payload: CourseMappingCreate, db: Database = Depends(get_db)):
    if not db["course_mappings"].find_one({"id": mapping_id}):
        raise HTTPException(status_code=404, detail="Course mapping not found.")

    if db["course_mappings"].find_one({
        "id": {"$ne": mapping_id},
        "class_section_id": payload.class_section_id,
        "subject_id": payload.subject_id,
    }):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This subject is already mapped to the selected class section.",
        )

    db["course_mappings"].update_one(
        {"id": mapping_id},
        {
            "$set": {
                "class_section_id": payload.class_section_id,
                "subject_id": payload.subject_id,
                "teacher_id": payload.teacher_id,
                "preferred_room_id": payload.preferred_room_id,
            }
        },
    )
    return _hydrated_mapping(db, db["course_mappings"].find_one({"id": mapping_id}))


@router.delete("/mappings/{mapping_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_mapping(mapping_id: int, db: Database = Depends(get_db)):
    res = db["course_mappings"].delete_one({"id": mapping_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Course mapping not found.")
