"""Safe, reference-preserving deduplication script for MongoDB Atlas (`timetable_db`)."""

from typing import Dict, List
from pymongo.database import Database

from app.database import ensure_indexes, get_database, sync_sequence
from app.models import norm_code, norm_text


def _snapshot_counts(db: Database) -> Dict[str, int]:
    collections = [
        "time_configs",
        "departments",
        "class_sections",
        "subjects",
        "teachers",
        "rooms",
        "course_mappings",
        "timetable_runs",
        "schedule_entries",
        "teacher_absences",
        "substitution_assignments",
    ]
    return {c: db[c].count_documents({}) for c in collections}


def deduplicate_database(db: Database, quiet: bool = False) -> dict:
    """
    Inspect all collections in `db`, remove duplicates using natural unique keys
    (case-insensitive / trimmed), remap all foreign IDs to canonical documents,
    enforce unique indexes, and return before/after counts.
    """
    before = _snapshot_counts(db)
    removed: Dict[str, int] = {k: 0 for k in before}

    # 1. Time Configs: keep single most recent valid document
    cfgs = list(db["time_configs"].find().sort("id", -1))
    valid_cfgs = [c for c in cfgs if c.get("working_days") and c.get("period_slots")]
    if cfgs:
        canonical_cfg = valid_cfgs[0] if valid_cfgs else cfgs[0]
        del_res = db["time_configs"].delete_many({"_id": {"$ne": canonical_cfg["_id"]}})
        removed["time_configs"] += del_res.deleted_count

    # 2. Departments: deduplicate by code_norm or name_norm
    dept_by_code: Dict[str, int] = {}
    dept_by_name: Dict[str, int] = {}
    for d in list(db["departments"].find().sort("id", 1)):
        name_c = " ".join(str(d.get("name", "")).strip().split())
        code_c = " ".join(str(d.get("code", "")).strip().split()).upper()
        name_n = norm_text(name_c)
        code_n = norm_code(code_c)
        canon_id = dept_by_code.get(code_n) or dept_by_name.get(name_n)
        if canon_id is not None and canon_id != d["id"]:
            for col in ["class_sections", "subjects", "teachers", "rooms"]:
                db[col].update_many({"department_id": d["id"]}, {"$set": {"department_id": canon_id}})
            db["departments"].delete_one({"_id": d["_id"]})
            removed["departments"] += 1
        else:
            dept_by_code[code_n] = d["id"]
            dept_by_name[name_n] = d["id"]
            db["departments"].update_one(
                {"_id": d["_id"]},
                {"$set": {"name": name_c, "code": code_c, "name_norm": name_n, "code_norm": code_n}},
            )

    # 3. Rooms: deduplicate by name_norm
    room_by_name: Dict[str, int] = {}
    for r in list(db["rooms"].find().sort("id", 1)):
        name_c = " ".join(str(r.get("name", "")).strip().split())
        name_n = norm_text(name_c)
        canon_id = room_by_name.get(name_n)
        if canon_id is not None and canon_id != r["id"]:
            db["course_mappings"].update_many({"preferred_room_id": r["id"]}, {"$set": {"preferred_room_id": canon_id}})
            db["schedule_entries"].update_many({"room_id": r["id"]}, {"$set": {"room_id": canon_id}})
            db["rooms"].delete_one({"_id": r["_id"]})
            removed["rooms"] += 1
        else:
            room_by_name[name_n] = r["id"]
            db["rooms"].update_one({"_id": r["_id"]}, {"$set": {"name": name_c, "name_norm": name_n}})

    # 4. Subjects: deduplicate by code_norm or name_norm
    subj_by_code: Dict[str, int] = {}
    subj_by_name: Dict[str, int] = {}
    for s in list(db["subjects"].find().sort("id", 1)):
        code_c = " ".join(str(s.get("code", "")).strip().split()).upper()
        name_c = " ".join(str(s.get("name", "")).strip().split())
        code_n = norm_code(code_c)
        name_n = norm_text(name_c)
        canon_id = subj_by_code.get(code_n) or subj_by_name.get(name_n)
        if canon_id is not None and canon_id != s["id"]:
            db["course_mappings"].update_many({"subject_id": s["id"]}, {"$set": {"subject_id": canon_id}})
            db["schedule_entries"].update_many({"subject_id": s["id"]}, {"$set": {"subject_id": canon_id}})
            for t in db["teachers"].find({"subject_ids": s["id"]}):
                new_sids = list(dict.fromkeys([canon_id if x == s["id"] else x for x in t.get("subject_ids", [])]))
                db["teachers"].update_one({"_id": t["_id"]}, {"$set": {"subject_ids": new_sids}})
            db["subjects"].delete_one({"_id": s["_id"]})
            removed["subjects"] += 1
        else:
            subj_by_code[code_n] = s["id"]
            subj_by_name[name_n] = s["id"]
            db["subjects"].update_one(
                {"_id": s["_id"]},
                {"$set": {"code": code_c, "code_norm": code_n, "name": name_c, "name_norm": name_n}},
            )

    # 5. Teachers: deduplicate by employee_code_norm, email_norm, or name_norm
    tch_by_code: Dict[str, int] = {}
    tch_by_email: Dict[str, int] = {}
    tch_by_name: Dict[str, int] = {}
    for t in list(db["teachers"].find().sort("id", 1)):
        emp_c = " ".join(str(t.get("employee_code", "")).strip().split()).upper()
        name_c = " ".join(str(t.get("name", "")).strip().split())
        email_c = str(t.get("email") or "").strip() or None
        emp_n = norm_code(emp_c)
        name_n = norm_text(name_c)
        email_n = norm_text(email_c) if email_c else None

        canon_id = tch_by_code.get(emp_n) or (tch_by_email.get(email_n) if email_n else None) or tch_by_name.get(name_n)
        if canon_id is not None and canon_id != t["id"]:
            canon_doc = db["teachers"].find_one({"id": canon_id})
            if canon_doc:
                merged_sids = list(dict.fromkeys((canon_doc.get("subject_ids") or []) + (t.get("subject_ids") or [])))
                db["teachers"].update_one({"_id": canon_doc["_id"]}, {"$set": {"subject_ids": merged_sids}})
            db["course_mappings"].update_many({"teacher_id": t["id"]}, {"$set": {"teacher_id": canon_id}})
            db["schedule_entries"].update_many({"teacher_id": t["id"]}, {"$set": {"teacher_id": canon_id}})
            db["teacher_absences"].update_many({"teacher_id": t["id"]}, {"$set": {"teacher_id": canon_id}})
            db["substitution_assignments"].update_many({"substitute_teacher_id": t["id"]}, {"$set": {"substitute_teacher_id": canon_id}})
            db["teachers"].delete_one({"_id": t["_id"]})
            removed["teachers"] += 1
        else:
            tch_by_code[emp_n] = t["id"]
            tch_by_name[name_n] = t["id"]
            if email_n:
                tch_by_email[email_n] = t["id"]
            upd = {
                "$set": {
                    "employee_code": emp_c,
                    "employee_code_norm": emp_n,
                    "name": name_c,
                    "name_norm": name_n,
                    "email": email_c,
                }
            }
            if email_n:
                upd["$set"]["email_norm"] = email_n
            else:
                upd["$unset"] = {"email_norm": ""}
            db["teachers"].update_one({"_id": t["_id"]}, upd)

    # 6. Class Sections: deduplicate by name_norm
    cls_by_name: Dict[str, int] = {}
    for c in list(db["class_sections"].find().sort("id", 1)):
        name_c = " ".join(str(c.get("name", "")).strip().split())
        name_n = norm_text(name_c)
        canon_id = cls_by_name.get(name_n)
        if canon_id is not None and canon_id != c["id"]:
            db["course_mappings"].update_many({"class_section_id": c["id"]}, {"$set": {"class_section_id": canon_id}})
            db["schedule_entries"].update_many({"class_section_id": c["id"]}, {"$set": {"class_section_id": canon_id}})
            db["class_sections"].delete_one({"_id": c["_id"]})
            removed["class_sections"] += 1
        else:
            cls_by_name[name_n] = c["id"]
            db["class_sections"].update_one({"_id": c["_id"]}, {"$set": {"name": name_c, "name_norm": name_n}})

    # 7. Course Mappings: deduplicate by (class_section_id, subject_id)
    seen_mappings: Dict[tuple, int] = {}
    for m in list(db["course_mappings"].find().sort("id", 1)):
        key = (m["class_section_id"], m["subject_id"])
        canon_id = seen_mappings.get(key)
        if canon_id is not None and canon_id != m["id"]:
            db["schedule_entries"].update_many({"course_mapping_id": m["id"]}, {"$set": {"course_mapping_id": canon_id}})
            db["course_mappings"].delete_one({"_id": m["_id"]})
            removed["course_mappings"] += 1
        else:
            seen_mappings[key] = m["id"]

    # 8. Teacher Absences: deduplicate by (teacher_id, day)
    seen_abs: Dict[tuple, int] = {}
    for a in list(db["teacher_absences"].find().sort("id", 1)):
        key = (a["teacher_id"], a["day"])
        canon_id = seen_abs.get(key)
        if canon_id is not None and canon_id != a["id"]:
            db["substitution_assignments"].update_many({"absence_id": a["id"]}, {"$set": {"absence_id": canon_id}})
            db["teacher_absences"].delete_one({"_id": a["_id"]})
            removed["teacher_absences"] += 1
        else:
            seen_abs[key] = a["id"]

    # 9. Substitution Assignments: deduplicate by (absence_id, schedule_entry_id)
    seen_subs: Dict[tuple, int] = {}
    for sub in list(db["substitution_assignments"].find().sort("id", 1)):
        key = (sub["absence_id"], sub["schedule_entry_id"])
        if key in seen_subs:
            db["substitution_assignments"].delete_one({"_id": sub["_id"]})
            removed["substitution_assignments"] += 1
        else:
            seen_subs[key] = sub["id"]

    for col in before.keys():
        sync_sequence(db, col)

    ensure_indexes(db)
    after = _snapshot_counts(db)

    report = {
        "before": before,
        "after": after,
        "removed": removed,
        "total_removed": sum(removed.values()),
    }
    if not quiet:
        print("MongoDB Atlas Deduplication Report:")
        for col in before:
            print(f"  {col:26s} | before={before[col]:4d} | removed={removed[col]:4d} | after={after[col]:4d}")
        print(f"Total duplicates removed: {report['total_removed']}")
    return report


if __name__ == "__main__":
    database = get_database()
    deduplicate_database(database, quiet=False)
