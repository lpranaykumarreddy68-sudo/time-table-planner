"""Idempotent sample college dataset seeder for MongoDB Atlas."""

import argparse
from pymongo.database import Database

from app.database import ensure_indexes, get_database, get_next_sequence
from app.models import norm_code, norm_text, utcnow


def _upsert_department(db: Database, name: str, code: str) -> int:
    name_c = " ".join(name.strip().split())
    code_c = " ".join(code.strip().split()).upper()
    name_n = norm_text(name_c)
    code_n = norm_code(code_c)

    existing = db["departments"].find_one({"$or": [{"code_norm": code_n}, {"name_norm": name_n}]})
    if existing:
        db["departments"].update_one(
            {"id": existing["id"]},
            {"$set": {"name": name_c, "code": code_c, "name_norm": name_n, "code_norm": code_n}},
        )
        return int(existing["id"])

    new_id = get_next_sequence(db, "departments")
    db["departments"].insert_one({
        "id": new_id,
        "name": name_c,
        "code": code_c,
        "name_norm": name_n,
        "code_norm": code_n,
    })
    return new_id


def _upsert_class(db: Database, name: str, department_id: int, year_or_semester: str, section: str, student_count: int) -> int:
    name_c = " ".join(name.strip().split())
    name_n = norm_text(name_c)
    existing = db["class_sections"].find_one({"name_norm": name_n})
    if existing:
        db["class_sections"].update_one(
            {"id": existing["id"]},
            {
                "$set": {
                    "name": name_c,
                    "name_norm": name_n,
                    "department_id": department_id,
                    "year_or_semester": year_or_semester,
                    "section": section,
                    "student_count": student_count,
                }
            },
        )
        return int(existing["id"])

    new_id = get_next_sequence(db, "class_sections")
    db["class_sections"].insert_one({
        "id": new_id,
        "name": name_c,
        "name_norm": name_n,
        "department_id": department_id,
        "year_or_semester": year_or_semester,
        "section": section,
        "student_count": student_count,
    })
    return new_id


def _upsert_room(db: Database, name: str, room_type: str, capacity: int, department_id: int) -> int:
    name_c = " ".join(name.strip().split())
    name_n = norm_text(name_c)
    existing = db["rooms"].find_one({"name_norm": name_n})
    if existing:
        db["rooms"].update_one(
            {"id": existing["id"]},
            {
                "$set": {
                    "name": name_c,
                    "name_norm": name_n,
                    "room_type": room_type,
                    "capacity": capacity,
                    "department_id": department_id,
                }
            },
        )
        return int(existing["id"])

    new_id = get_next_sequence(db, "rooms")
    db["rooms"].insert_one({
        "id": new_id,
        "name": name_c,
        "name_norm": name_n,
        "room_type": room_type,
        "capacity": capacity,
        "department_id": department_id,
    })
    return new_id


def _upsert_subject(
    db: Database,
    code: str,
    name: str,
    subject_type: str,
    weekly_hours: int,
    lab_block_size: int,
    department_id: int,
    color_index: int,
) -> int:
    code_c = " ".join(code.strip().split()).upper()
    name_c = " ".join(name.strip().split())
    code_n = norm_code(code_c)
    name_n = norm_text(name_c)

    existing = db["subjects"].find_one({"$or": [{"code_norm": code_n}, {"name_norm": name_n}]})
    if existing:
        db["subjects"].update_one(
            {"id": existing["id"]},
            {
                "$set": {
                    "code": code_c,
                    "code_norm": code_n,
                    "name": name_c,
                    "name_norm": name_n,
                    "subject_type": subject_type,
                    "weekly_hours": weekly_hours,
                    "lab_block_size": lab_block_size,
                    "department_id": department_id,
                    "color_index": color_index,
                }
            },
        )
        return int(existing["id"])

    new_id = get_next_sequence(db, "subjects")
    db["subjects"].insert_one({
        "id": new_id,
        "code": code_c,
        "code_norm": code_n,
        "name": name_c,
        "name_norm": name_n,
        "subject_type": subject_type,
        "weekly_hours": weekly_hours,
        "lab_block_size": lab_block_size,
        "department_id": department_id,
        "color_index": color_index,
    })
    return new_id


def _upsert_teacher(
    db: Database,
    employee_code: str,
    name: str,
    email: str,
    department_id: int,
    max_hours_per_day: int,
    max_hours_per_week: int,
    subject_ids: list[int],
) -> int:
    emp_c = " ".join(employee_code.strip().split()).upper()
    name_c = " ".join(name.strip().split())
    email_c = email.strip() if email else None
    emp_n = norm_code(emp_c)
    name_n = norm_text(name_c)
    email_n = norm_text(email_c) if email_c else None

    clauses = [{"employee_code_norm": emp_n}, {"name_norm": name_n}]
    if email_n:
        clauses.append({"email_norm": email_n})

    existing = db["teachers"].find_one({"$or": clauses})
    fields = {
        "employee_code": emp_c,
        "employee_code_norm": emp_n,
        "name": name_c,
        "name_norm": name_n,
        "email": email_c,
        "department_id": department_id,
        "max_hours_per_day": max_hours_per_day,
        "max_hours_per_week": max_hours_per_week,
        "subject_ids": list(dict.fromkeys(subject_ids)),
    }
    if email_n:
        fields["email_norm"] = email_n

    if existing:
        db["teachers"].update_one({"id": existing["id"]}, {"$set": fields})
        return int(existing["id"])

    new_id = get_next_sequence(db, "teachers")
    fields["id"] = new_id
    db["teachers"].insert_one(fields)
    return new_id


def _upsert_mapping(db: Database, class_section_id: int, subject_id: int, teacher_id: int) -> int:
    existing = db["course_mappings"].find_one({
        "class_section_id": class_section_id,
        "subject_id": subject_id,
    })
    if existing:
        db["course_mappings"].update_one(
            {"id": existing["id"]},
            {"$set": {"teacher_id": teacher_id}},
        )
        return int(existing["id"])

    new_id = get_next_sequence(db, "course_mappings")
    db["course_mappings"].insert_one({
        "id": new_id,
        "class_section_id": class_section_id,
        "subject_id": subject_id,
        "teacher_id": teacher_id,
        "preferred_room_id": None,
    })
    return new_id


def seed_sample_data(db: Database, reset: bool = False) -> dict:
    """
    Populate realistic multi-section college data into MongoDB Atlas.
    Strictly idempotent when reset=False (upserts by natural unique keys, never creating duplicates).
    """
    ensure_indexes(db)

    if reset:
        for col in [
            "substitution_assignments",
            "teacher_absences",
            "schedule_entries",
            "timetable_runs",
            "course_mappings",
            "teachers",
            "subjects",
            "class_sections",
            "rooms",
            "departments",
            "time_configs",
            "counters",
        ]:
            db[col].delete_many({})

    # 1. Time Structure (singleton upsert)
    slots = [
        {"index": 1, "label": "P1", "start_time": "09:00", "end_time": "09:50", "is_break": False, "break_name": None},
        {"index": 2, "label": "P2", "start_time": "09:50", "end_time": "10:40", "is_break": False, "break_name": None},
        {"index": 3, "label": "P3", "start_time": "10:40", "end_time": "11:30", "is_break": False, "break_name": None},
        {"index": 4, "label": "Lunch", "start_time": "11:30", "end_time": "12:20", "is_break": True, "break_name": "Lunch Break"},
        {"index": 5, "label": "P4", "start_time": "12:20", "end_time": "13:10", "is_break": False, "break_name": None},
        {"index": 6, "label": "P5", "start_time": "13:10", "end_time": "14:00", "is_break": False, "break_name": None},
        {"index": 7, "label": "P6", "start_time": "14:00", "end_time": "14:50", "is_break": False, "break_name": None},
    ]
    existing_cfg = db["time_configs"].find_one(sort=[("id", -1)])
    if existing_cfg:
        db["time_configs"].delete_many({"id": {"$ne": existing_cfg["id"]}})
        db["time_configs"].update_one(
            {"id": existing_cfg["id"]},
            {
                "$set": {
                    "institution_name": "Apex Institute of Technology",
                    "working_days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
                    "periods_per_day": 6,
                    "period_slots": slots,
                    "updated_at": utcnow(),
                }
            },
        )
    else:
        db["time_configs"].insert_one({
            "id": get_next_sequence(db, "time_configs"),
            "institution_name": "Apex Institute of Technology",
            "working_days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
            "periods_per_day": 6,
            "period_slots": slots,
            "updated_at": utcnow(),
        })

    # 2. Departments
    cse_id = _upsert_department(db, "Computer Science & Engineering", "CSE")
    ece_id = _upsert_department(db, "Electronics & Communication", "ECE")

    # 3. Classes / Sections
    cse_2a = _upsert_class(db, "CSE 2nd Year - Section A", cse_id, "2nd Year", "A", 60)
    cse_2b = _upsert_class(db, "CSE 2nd Year - Section B", cse_id, "2nd Year", "B", 58)
    cse_3a = _upsert_class(db, "CSE 3rd Year - Section A", cse_id, "3rd Year", "A", 55)
    ece_2a = _upsert_class(db, "ECE 2nd Year - Section A", ece_id, "2nd Year", "A", 52)

    # 4. Rooms & Labs
    _upsert_room(db, "LH-101", "Classroom", 70, cse_id)
    _upsert_room(db, "LH-102", "Classroom", 70, cse_id)
    _upsert_room(db, "LH-201", "Classroom", 65, cse_id)
    _upsert_room(db, "LH-202", "Classroom", 65, ece_id)
    _upsert_room(db, "CS-Lab-1", "Lab", 64, cse_id)
    _upsert_room(db, "CS-Lab-2", "Lab", 64, cse_id)
    _upsert_room(db, "EC-Lab-1", "Lab", 60, ece_id)

    # 5. Subjects
    ds = _upsert_subject(db, "CS201", "Data Structures", "Theory", 4, 1, cse_id, 0)
    dbms = _upsert_subject(db, "CS202", "Database Systems", "Theory", 4, 1, cse_id, 1)
    os_sub = _upsert_subject(db, "CS203", "Operating Systems", "Theory", 4, 1, cse_id, 2)
    math3 = _upsert_subject(db, "MA201", "Discrete Mathematics", "Theory", 4, 1, cse_id, 3)
    cn = _upsert_subject(db, "CS301", "Computer Networks", "Theory", 4, 1, cse_id, 4)
    ai = _upsert_subject(db, "CS302", "Artificial Intelligence", "Theory", 4, 1, cse_id, 5)
    se = _upsert_subject(db, "CS303", "Software Engineering", "Theory", 3, 1, cse_id, 6)
    sig = _upsert_subject(db, "EC201", "Signals & Systems", "Theory", 4, 1, ece_id, 7)
    dld = _upsert_subject(db, "EC202", "Digital Logic Design", "Theory", 4, 1, ece_id, 8)

    ds_lab = _upsert_subject(db, "CS201L", "Data Structures Lab", "Lab", 2, 2, cse_id, 9)
    dbms_lab = _upsert_subject(db, "CS202L", "DBMS Lab", "Lab", 2, 2, cse_id, 10)
    cn_lab = _upsert_subject(db, "CS301L", "Networks Lab", "Lab", 3, 3, cse_id, 11)
    dld_lab = _upsert_subject(db, "EC202L", "Digital Logic Lab", "Lab", 2, 2, ece_id, 12)

    # 6. Teachers
    t1 = _upsert_teacher(db, "FAC101", "Dr. Aarav Sharma", "aarav@apex.edu", cse_id, 4, 18, [ds, ds_lab])
    t2 = _upsert_teacher(db, "FAC102", "Prof. Meera Nair", "meera@apex.edu", cse_id, 4, 18, [dbms, dbms_lab])
    t3 = _upsert_teacher(db, "FAC103", "Dr. Rohan Verma", "rohan@apex.edu", cse_id, 4, 18, [os_sub, se])
    t4 = _upsert_teacher(db, "FAC104", "Prof. Kavita Iyer", "kavita@apex.edu", cse_id, 4, 18, [math3])
    t5 = _upsert_teacher(db, "FAC105", "Dr. Vikram Rao", "vikram@apex.edu", cse_id, 4, 18, [cn, cn_lab])
    t6 = _upsert_teacher(db, "FAC106", "Prof. Ananya Gupta", "ananya@apex.edu", cse_id, 4, 18, [ai, ds])
    t7 = _upsert_teacher(db, "FAC107", "Dr. Siddharth Bose", "siddharth@apex.edu", ece_id, 4, 18, [sig, dld])
    t8 = _upsert_teacher(db, "FAC108", "Prof. Priya Menon", "priya@apex.edu", ece_id, 4, 16, [dld, dld_lab, math3])
    t9 = _upsert_teacher(db, "FAC109", "Prof. Arjun Kulkarni", "arjun@apex.edu", cse_id, 4, 16, [os_sub, dbms, se])

    # 7. Course Mappings
    mapping_specs = [
        # CSE 2A
        (cse_2a, ds, t1), (cse_2a, dbms, t2), (cse_2a, os_sub, t3),
        (cse_2a, math3, t4), (cse_2a, ds_lab, t1), (cse_2a, dbms_lab, t2),
        # CSE 2B
        (cse_2b, ds, t6), (cse_2b, dbms, t9), (cse_2b, os_sub, t3),
        (cse_2b, math3, t4), (cse_2b, ds_lab, t1), (cse_2b, dbms_lab, t2),
        # CSE 3A
        (cse_3a, cn, t5), (cse_3a, ai, t6), (cse_3a, se, t9),
        (cse_3a, dbms, t2), (cse_3a, cn_lab, t5),
        # ECE 2A
        (ece_2a, sig, t7), (ece_2a, dld, t8), (ece_2a, math3, t4),
        (ece_2a, dld_lab, t8),
    ]
    for c_id, s_id, t_id in mapping_specs:
        _upsert_mapping(db, c_id, s_id, t_id)

    return {
        "departments": db["departments"].count_documents({}),
        "classes": db["class_sections"].count_documents({}),
        "rooms": db["rooms"].count_documents({}),
        "subjects": db["subjects"].count_documents({}),
        "teachers": db["teachers"].count_documents({}),
        "course_mappings": db["course_mappings"].count_documents({}),
    }


def main():
    parser = argparse.ArgumentParser(description="Idempotently seed sample college data into MongoDB Atlas.")
    parser.add_argument("--reset", action="store_true", help="Clear all collections before seeding.")
    parser.add_argument("--generate", action="store_true", help="Also run the CP-SAT solver after seeding.")
    args = parser.parse_args()

    db = get_database()
    summary = seed_sample_data(db, reset=args.reset)
    print(f"Seeded sample college data into MongoDB Atlas: {summary}")
    if args.generate:
        from app.services.scheduler import generate_timetable
        res = generate_timetable(db, run_name="Seeded Master Timetable")
        print(
            f"Generated timetable run #{res.run['id']} ({res.run['status']}) with "
            f"{res.entries_count} entries in {res.run['solve_time_ms']} ms."
        )


if __name__ == "__main__":
    main()
