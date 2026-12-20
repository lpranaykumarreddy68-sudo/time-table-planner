"""MongoDB Atlas database connection, sequence counters, and unique index setup."""

import os
import threading
import certifi
from dotenv import load_dotenv
from fastapi import HTTPException, status
from pymongo import ASCENDING, IndexModel, MongoClient, ReturnDocument
from pymongo.database import Database
from pymongo.errors import PyMongoError

load_dotenv()

_client: MongoClient | None = None
_client_uri: str | None = None
_client_lock = threading.Lock()
_indexes_lock = threading.Lock()
_initialized_targets: set[tuple[int, str]] = set()


def _get_mongo_uri() -> str:
    return os.getenv("MONGO_URI", "").strip()


def _get_mongo_db_name() -> str:
    return os.getenv("MONGO_DB_NAME", "timetable_db").strip() or "timetable_db"


def get_client() -> MongoClient:
    """Return a singleton PyMongo MongoClient reused across warm serverless requests."""
    global _client, _client_uri
    uri = _get_mongo_uri()
    if not uri:
        raise RuntimeError(
            "MONGO_URI is not configured. Set MONGO_URI in Vercel Environment Variables or backend/.env."
        )

    if _client is None or _client_uri != uri:
        with _client_lock:
            if _client is None or _client_uri != uri:
                kwargs: dict = {
                    "maxPoolSize": 10,
                    "serverSelectionTimeoutMS": 8000,
                    "connectTimeoutMS": 10000,
                    "retryWrites": True,
                    "retryReads": True,
                }
                if uri.startswith("mongodb+srv://") or "tls=true" in uri.lower() or "ssl=true" in uri.lower():
                    kwargs["tlsCAFile"] = certifi.where()
                _client = MongoClient(uri, **kwargs)
                _client_uri = uri
    return _client


def get_database() -> Database:
    """Return the configured MongoDB database instance."""
    return get_client()[_get_mongo_db_name()]


INDEXES_VERSION = 2


def ensure_indexes_once(db: Database) -> None:
    """Ensure MongoDB indexes are created safely once per cold start (with fast DB version sentinel)."""
    target = (id(getattr(db, "client", None)), getattr(db, "name", _get_mongo_db_name()))
    if target in _initialized_targets:
        return
    with _indexes_lock:
        if target in _initialized_targets:
            return
        meta = db["counters"].find_one({"_id": "__indexes_version"}, projection={"version": 1})
        if not meta or int(meta.get("version", 0)) < INDEXES_VERSION:
            ensure_indexes(db)
            db["counters"].update_one(
                {"_id": "__indexes_version"},
                {"$set": {"version": INDEXES_VERSION}},
                upsert=True,
            )
        _initialized_targets.add(target)


def get_db():
    """FastAPI dependency yielding the active MongoDB database with clean 503 diagnostics."""
    try:
        db = get_database()
        ensure_indexes_once(db)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Database connection failed. Verify MONGO_URI and ensure MongoDB Atlas "
                f"Network Access allows this host (e.g., 0.0.0.0/0 for Vercel). ({type(exc).__name__})"
            ),
        )
    yield db


def get_next_sequence(db: Database, name: str) -> int:
    """Atomically generate an integer ID for the given collection name."""
    doc = db["counters"].find_one_and_update(
        {"_id": name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return int(doc["seq"])


def get_next_sequence_batch(db: Database, name: str, count: int) -> int:
    """Atomically reserve `count` consecutive integer IDs and return the first ID."""
    if count <= 0:
        return 0
    doc = db["counters"].find_one_and_update(
        {"_id": name},
        {"$inc": {"seq": count}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    end_id = int(doc["seq"])
    return end_id - count + 1


def sync_sequence(db: Database, collection_name: str) -> None:
    """Ensure the counter for a collection is at least its current max `id`."""
    top = db[collection_name].find_one(sort=[("id", -1)], projection={"id": 1})
    max_id = int(top["id"]) if top and "id" in top else 0
    existing = db["counters"].find_one({"_id": collection_name})
    if not existing or int(existing.get("seq", 0)) < max_id:
        db["counters"].update_one(
            {"_id": collection_name},
            {"$set": {"seq": max_id}},
            upsert=True,
        )


def ensure_indexes(db: Database) -> None:
    """Create unique and query indexes across all timetable collections."""
    db["time_configs"].create_indexes([
        IndexModel([("id", ASCENDING)], unique=True, name="uq_time_configs_id"),
    ])

    db["departments"].create_indexes([
        IndexModel([("id", ASCENDING)], unique=True, name="uq_departments_id"),
        IndexModel([("code_norm", ASCENDING)], unique=True, name="uq_departments_code_norm"),
        IndexModel([("name_norm", ASCENDING)], unique=True, name="uq_departments_name_norm"),
    ])

    db["class_sections"].create_indexes([
        IndexModel([("id", ASCENDING)], unique=True, name="uq_classes_id"),
        IndexModel([("name_norm", ASCENDING)], unique=True, name="uq_classes_name_norm"),
    ])

    db["subjects"].create_indexes([
        IndexModel([("id", ASCENDING)], unique=True, name="uq_subjects_id"),
        IndexModel([("code_norm", ASCENDING)], unique=True, name="uq_subjects_code_norm"),
        IndexModel([("name_norm", ASCENDING)], unique=True, name="uq_subjects_name_norm"),
    ])

    db["teachers"].create_indexes([
        IndexModel([("id", ASCENDING)], unique=True, name="uq_teachers_id"),
        IndexModel([("employee_code_norm", ASCENDING)], unique=True, name="uq_teachers_emp_code_norm"),
        IndexModel([("name_norm", ASCENDING)], unique=True, name="uq_teachers_name_norm"),
        IndexModel(
            [("email_norm", ASCENDING)],
            unique=True,
            sparse=True,
            name="uq_teachers_email_norm",
        ),
    ])

    db["rooms"].create_indexes([
        IndexModel([("id", ASCENDING)], unique=True, name="uq_rooms_id"),
        IndexModel([("name_norm", ASCENDING)], unique=True, name="uq_rooms_name_norm"),
    ])

    db["course_mappings"].create_indexes([
        IndexModel([("id", ASCENDING)], unique=True, name="uq_mappings_id"),
        IndexModel(
            [("class_section_id", ASCENDING), ("subject_id", ASCENDING)],
            unique=True,
            name="uq_mappings_class_subject",
        ),
    ])

    db["timetable_runs"].create_indexes([
        IndexModel([("id", ASCENDING)], unique=True, name="uq_runs_id"),
    ])

    db["schedule_entries"].create_indexes([
        IndexModel([("id", ASCENDING)], unique=True, name="uq_entries_id"),
        IndexModel([("timetable_run_id", ASCENDING)], name="idx_entries_run"),
        IndexModel(
            [("timetable_run_id", ASCENDING), ("class_section_id", ASCENDING)],
            name="idx_entries_run_class",
        ),
        IndexModel(
            [("timetable_run_id", ASCENDING), ("teacher_id", ASCENDING)],
            name="idx_entries_run_teacher",
        ),
        IndexModel(
            [("timetable_run_id", ASCENDING), ("room_id", ASCENDING)],
            name="idx_entries_run_room",
        ),
    ])

    db["teacher_absences"].create_indexes([
        IndexModel([("id", ASCENDING)], unique=True, name="uq_absences_id"),
        IndexModel(
            [("teacher_id", ASCENDING), ("day", ASCENDING)],
            unique=True,
            name="uq_absences_teacher_day",
        ),
    ])

    db["substitution_assignments"].create_indexes([
        IndexModel([("id", ASCENDING)], unique=True, name="uq_subs_id"),
        IndexModel(
            [("absence_id", ASCENDING), ("schedule_entry_id", ASCENDING)],
            unique=True,
            name="uq_subs_absence_slot",
        ),
    ])
