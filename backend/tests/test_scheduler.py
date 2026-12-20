"""Integration tests for MongoDB-backed CP-SAT Scheduler, 409 Duplicate Checks, Idempotency, Substitutions, and Exports."""

import copy
from typing import Any, Dict, List, Optional
import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app


def _match(doc: dict, filt: Optional[dict]) -> bool:
    if not filt:
        return True
    for k, v in filt.items():
        if k == "$or":
            if not any(_match(doc, sub) for sub in v):
                return False
        elif isinstance(v, dict):
            val = doc.get(k)
            if "$ne" in v and val == v["$ne"]:
                return False
            if "$in" in v and val not in v["$in"]:
                return False
        else:
            if doc.get(k) != v:
                return False
    return True


class _FakeResult:
    def __init__(self, deleted_count: int = 0):
        self.deleted_count = deleted_count


class _FakeCursor:
    def __init__(self, docs: List[dict]):
        self._docs = docs

    def sort(self, key_or_list, direction: int = 1):
        specs = [(key_or_list, direction)] if isinstance(key_or_list, str) else list(key_or_list)
        result = list(self._docs)
        for key, dir_val in reversed(specs):
            result.sort(key=lambda d: (d.get(key) is None, d.get(key)), reverse=(dir_val < 0))
        return _FakeCursor(result)

    def __iter__(self):
        return iter(self._docs)


class _FakeCollection:
    def __init__(self):
        self.docs: List[dict] = []
        self._oid = 1

    def create_indexes(self, _indexes):
        return []

    def find(self, filt: Optional[dict] = None, projection: Optional[dict] = None) -> _FakeCursor:
        matched = [copy.deepcopy(d) for d in self.docs if _match(d, filt)]
        if projection:
            keep = {k for k, v in projection.items() if v}
            matched = [{k: d[k] for k in keep if k in d} for d in matched]
        return _FakeCursor(matched)

    def find_one(self, filt: Optional[dict] = None, sort=None, projection: Optional[dict] = None) -> Optional[dict]:
        cursor = self.find(filt, projection)
        if sort:
            cursor = cursor.sort(sort)
        items = list(cursor)
        return items[0] if items else None

    def insert_one(self, doc: dict):
        stored = copy.deepcopy(doc)
        if "_id" not in stored:
            stored["_id"] = f"oid_{self._oid}"
            self._oid += 1
        self.docs.append(stored)
        return stored

    def insert_many(self, docs: List[dict]):
        for d in docs:
            self.insert_one(d)

    def _apply_update(self, target: dict, update: dict):
        for k, v in update.get("$set", {}).items():
            target[k] = copy.deepcopy(v)
        for k in update.get("$unset", {}).keys():
            target.pop(k, None)
        for k, inc in update.get("$inc", {}).items():
            target[k] = target.get(k, 0) + inc
        for k, pull_val in update.get("$pull", {}).items():
            if isinstance(target.get(k), list):
                target[k] = [x for x in target[k] if x != pull_val]

    def update_one(self, filt: dict, update: dict, upsert: bool = False):
        for d in self.docs:
            if _match(d, filt):
                self._apply_update(d, update)
                return
        if upsert:
            new_doc = {k: v for k, v in filt.items() if not k.startswith("$") and not isinstance(v, dict)}
            self._apply_update(new_doc, update)
            self.insert_one(new_doc)

    def update_many(self, filt: dict, update: dict):
        for d in self.docs:
            if _match(d, filt):
                self._apply_update(d, update)

    def find_one_and_update(self, filt: dict, update: dict, upsert: bool = False, return_document=None):
        self.update_one(filt, update, upsert=upsert)
        return self.find_one(filt)

    def delete_one(self, filt: dict) -> _FakeResult:
        for i, d in enumerate(self.docs):
            if _match(d, filt):
                self.docs.pop(i)
                return _FakeResult(1)
        return _FakeResult(0)

    def delete_many(self, filt: Optional[dict] = None) -> _FakeResult:
        before = len(self.docs)
        self.docs = [d for d in self.docs if not _match(d, filt)]
        return _FakeResult(before - len(self.docs))

    def count_documents(self, filt: Optional[dict] = None) -> int:
        return sum(1 for d in self.docs if _match(d, filt))


class _FakeDatabase:
    def __init__(self):
        self.name = "timetable_test_db"
        self._cols: Dict[str, _FakeCollection] = {}

    def __getitem__(self, name: str) -> _FakeCollection:
        if name not in self._cols:
            self._cols[name] = _FakeCollection()
        return self._cols[name]


@pytest.fixture()
def client(monkeypatch):
    fake_db = _FakeDatabase()
    monkeypatch.setattr("app.main.get_database", lambda: fake_db)

    def override_get_db():
        yield fake_db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client, fake_db
    app.dependency_overrides.clear()


def test_seed_idempotent_and_generate_zero_conflicts(client):
    test_client, _ = client

    # Seed twice — counts must stay identical (zero duplicates)
    res1 = test_client.post("/api/seed")
    assert res1.status_code == 200
    res2 = test_client.post("/api/seed")
    assert res2.status_code == 200
    assert res1.json()["summary"] == res2.json()["summary"]

    gen_res = test_client.post("/api/timetable/generate", json={"name": "Test Run", "time_limit_seconds": 15})
    assert gen_res.status_code == 200, gen_res.text
    data = gen_res.json()
    assert data["run"]["status"] in ("optimal", "feasible")
    entries = data["entries"]
    assert len(entries) == 72

    teacher_slots = set()
    class_slots = set()
    room_slots = set()
    break_indices = {s["index"] for s in data["time_config"]["period_slots"] if s["is_break"]}

    for e in entries:
        assert e["period_index"] not in break_indices
        t_key = (e["teacher_id"], e["day"], e["period_index"])
        c_key = (e["class_section_id"], e["day"], e["period_index"])
        r_key = (e["room_id"], e["day"], e["period_index"])
        assert t_key not in teacher_slots
        assert c_key not in class_slots
        assert r_key not in room_slots
        teacher_slots.add(t_key)
        class_slots.add(c_key)
        room_slots.add(r_key)

    lab_blocks = {}
    for e in entries:
        if e["is_lab_session"]:
            lab_blocks.setdefault(e["lab_block_id"], []).append(e)
    for blk in lab_blocks.values():
        periods = sorted(x["period_index"] for x in blk)
        for a, b in zip(periods, periods[1:]):
            assert b == a + 1
            assert a not in break_indices and b not in break_indices

    assert test_client.get("/api/exports/csv?view_type=all").status_code == 200
    assert test_client.get("/api/exports/excel?view_type=class&entity_id=1").status_code == 200
    pdf_res = test_client.get("/api/exports/pdf?view_type=class&entity_id=1")
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF")


def test_duplicate_post_returns_409_conflict(client):
    test_client, _ = client
    test_client.post("/api/seed")

    # Duplicate department (case/whitespace variation)
    assert test_client.post("/api/departments", json={"name": "  computer science & engineering ", "code": "cse2"}).status_code == 409
    # Duplicate class
    assert test_client.post(
        "/api/classes",
        json={"name": "cse 2nd year - section a", "department_id": 1, "year_or_semester": "2nd Year", "section": "A", "student_count": 60},
    ).status_code == 409
    # Duplicate subject by code or name
    assert test_client.post(
        "/api/subjects",
        json={"code": "cs201", "name": "New Name", "subject_type": "Theory", "weekly_hours": 3},
    ).status_code == 409
    assert test_client.post(
        "/api/subjects",
        json={"code": "NEW999", "name": "data structures", "subject_type": "Theory", "weekly_hours": 3},
    ).status_code == 409
    # Duplicate teacher by email or name
    assert test_client.post(
        "/api/teachers",
        json={"employee_code": "FAC999", "name": "Unique Teacher", "email": "AARAV@APEX.EDU"},
    ).status_code == 409
    # Duplicate room
    assert test_client.post(
        "/api/rooms",
        json={"name": "lh-101", "room_type": "Classroom", "capacity": 60},
    ).status_code == 409
    # Duplicate mapping
    assert test_client.post(
        "/api/mappings",
        json={"class_section_id": 1, "subject_id": 1, "teacher_id": 1},
    ).status_code == 409


def test_infeasible_teacher_overload_explanation(client):
    test_client, fake_db = client
    test_client.post("/api/seed")

    fake_db["teachers"].update_one({"employee_code": "FAC101"}, {"$set": {"max_hours_per_week": 1}})
    gen_res = test_client.post("/api/timetable/generate", json={"name": "Overload Test", "time_limit_seconds": 10})
    assert gen_res.status_code == 422
    assert "exceeding their maximum weekly limit" in gen_res.json()["detail"]["message"]


def test_substitution_finder(client):
    test_client, _ = client
    test_client.post("/api/seed")
    gen_res = test_client.post("/api/timetable/generate", json={"name": "Sub Test", "time_limit_seconds": 15})
    assert gen_res.status_code == 200
    entries = gen_res.json()["entries"]

    sample_entry = entries[0]
    abs_res = test_client.post(
        "/api/substitutions/absences",
        json={"teacher_id": sample_entry["teacher_id"], "day": sample_entry["day"], "reason": "Conference"},
    )
    assert abs_res.status_code == 201
    abs_data = abs_res.json()
    assert len(abs_data["affected_slots"]) >= 1

    slot0 = abs_data["affected_slots"][0]
    if slot0["available_teachers"]:
        sub_id = slot0["available_teachers"][0]["teacher_id"]
        assign_res = test_client.post(
            "/api/substitutions/assign",
            json={
                "absence_id": abs_data["id"],
                "schedule_entry_id": slot0["schedule_entry_id"],
                "substitute_teacher_id": sub_id,
            },
        )
        assert assign_res.status_code == 200


def test_root_and_missing_mongo_uri_returns_503(monkeypatch):
    import app.database as db_mod
    monkeypatch.delenv("MONGO_URI", raising=False)
    monkeypatch.setattr(db_mod, "_client", None)
    monkeypatch.setattr(db_mod, "_client_uri", None)

    # Clear overrides so real get_db() runs
    app.dependency_overrides.clear()
    with TestClient(app) as tc:
        root_res = tc.get("/")
        assert root_res.status_code == 200
        assert root_res.json()["status"] == "ok"

        docs_res = tc.get("/docs")
        assert docs_res.status_code == 200

        health_res = tc.get("/api/health")
        assert health_res.status_code == 503
        assert "MONGO_URI" in health_res.json()["detail"]
