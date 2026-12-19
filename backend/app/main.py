import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import Base, engine, get_db
from .models import ResourceRecord, ValidationRun
from .quality import compare_validation_profiles, get_rule_configuration, get_validation_profile, validate_bundle, validate_resource
from .regression import run_validation_regression
from .regression_corpus import REGRESSION_CORPUS, REGRESSION_CORPUS_VERSION


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Healthcare FHIR Quality Platform", version="1.0.0", lifespan=lifespan)
# Set CORS_ORIGINS to a comma-separated list of trusted frontend origins.
# A wildcard is suitable only for this unauthenticated, synthetic-data demo.
cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:4173")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in cors_origins.split(",") if origin.strip()],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/v1/rules")
def list_validation_rules():
    """Expose the effective, versioned local rule configuration (read-only)."""
    try:
        return get_rule_configuration()
    except ValueError as exc:
        raise HTTPException(500, detail=f"Invalid FHIR_RULE_OVERRIDES configuration: {exc}")


@app.get("/api/v1/regression/corpus")
def regression_corpus_info():
    """Describe the built-in synthetic regression corpus without exposing PHI."""
    return {
        "corpus_version": REGRESSION_CORPUS_VERSION,
        "resource_count": len(REGRESSION_CORPUS),
        "resources": [
            {"resourceType": item.get("resourceType"), "id": item.get("id")}
            for item in REGRESSION_CORPUS
        ],
    }


@app.post("/api/v1/regression")
def validation_regression(
    payload: dict | None = None,
    baseline_profile: str = "structural",
    comparison_profile: str = "default",
):
    """Compare validation profile behaviour over the built-in or supplied synthetic corpus."""
    try:
        get_validation_profile(baseline_profile)
        get_validation_profile(comparison_profile)
        resources = payload.get("resources") if isinstance(payload, dict) and payload else None
        if isinstance(payload, dict) and payload and "resources" not in payload:
            raise ValueError("Request body must contain a resources array, or be empty to use the built-in corpus")
        return run_validation_regression(baseline_profile, comparison_profile, resources)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.get("/health")
def health():
    return {"status": "ok", "fhir_version": "R4"}


def _available_references(db: Session) -> set[tuple[str, str]]:
    rows = db.execute(select(ResourceRecord.resource_type, ResourceRecord.resource_id)).all()
    return {(resource_type, resource_id) for resource_type, resource_id in rows}


def _profile_or_400(profile: str) -> str:
    try:
        get_validation_profile(profile)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return profile


def _bundle_result(bundle: dict, db: Session, profile: str = "default") -> dict:
    return validate_bundle(bundle, _available_references(db), _profile_or_400(profile))


@app.post("/api/v1/validate")
def validate(payload: dict, profile: str = "default", db: Session = Depends(get_db)):
    result = validate_resource(payload, _available_references(db), _profile_or_400(profile))
    rid = payload.get("id") or "unidentified"
    db.add(ValidationRun(resource_id=rid, status="valid" if result["valid"] else "invalid",
                         issues=result["issues"], score=result["score"]))
    db.commit()
    return result


@app.post("/api/v1/compare-profiles")
def compare_profiles(
    payload: dict,
    baseline_profile: str = "structural",
    comparison_profile: str = "default",
    db: Session = Depends(get_db),
):
    """Compare two local rule profiles against the exact same submitted resource."""
    try:
        get_validation_profile(baseline_profile)
        get_validation_profile(comparison_profile)
        return compare_validation_profiles(
            payload, baseline_profile, comparison_profile, _available_references(db)
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/v1/validate-bundle")
def validate_bundle_endpoint(payload: dict, profile: str = "default", db: Session = Depends(get_db)):
    result = _bundle_result(payload, db, profile)
    for entry in result["entries"]:
        db.add(ValidationRun(resource_id=entry.get("id") or "unidentified",
                             status="valid" if entry["valid"] else "invalid",
                             issues=entry["issues"], score=entry["score"]))
    db.commit()
    return result


@app.post("/api/v1/resources", status_code=201)
def ingest(payload: dict, profile: str = "default", db: Session = Depends(get_db)):
    result = validate_resource(payload, _available_references(db), _profile_or_400(profile))
    if not payload.get("id"):
        raise HTTPException(422, "FHIR resource id is required")
    if not result["valid"]:
        raise HTTPException(422, detail={"message": "FHIR quality validation failed", **result})
    if db.scalar(select(ResourceRecord).where(ResourceRecord.resource_id == payload["id"])):
        raise HTTPException(409, "Resource id already exists")
    row = ResourceRecord(resource_type=payload["resourceType"], resource_id=payload["id"],
                         payload=payload, quality_score=result["score"])
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Resource id already exists")
    db.refresh(row)
    return {"id": row.resource_id, "resourceType": row.resource_type,
            "quality_score": row.quality_score}


@app.post("/api/v1/bundles", status_code=201)
def ingest_bundle(payload: dict, profile: str = "default", db: Session = Depends(get_db)):
    result = _bundle_result(payload, db, profile)
    if not result["valid"]:
        raise HTTPException(422, detail={"message": "FHIR Bundle quality validation failed", **result})

    resource_ids = [entry["id"] for entry in result["entries"]]
    existing = set(db.scalars(select(ResourceRecord.resource_id).where(
        ResourceRecord.resource_id.in_(resource_ids)
    )).all())
    duplicates = sorted(existing)
    if duplicates:
        raise HTTPException(409, detail={"message": "Resource ids already exist",
                                         "duplicate_ids": duplicates})

    rows = [
        ResourceRecord(resource_type=entry["resourceType"], resource_id=entry["id"],
                       payload=payload["entry"][entry["index"]]["resource"], quality_score=entry["score"])
        for entry in result["entries"]
    ]
    db.add_all(rows)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "One or more resource ids already exist")
    return {"resource_count": len(rows), "resources": [
        {"id": row.resource_id, "resourceType": row.resource_type,
         "quality_score": row.quality_score} for row in rows
    ], "bundle_score": result["score"]}


@app.get("/api/v1/resources")
def list_resources(limit: int = 100, db: Session = Depends(get_db)):
    rows = db.scalars(select(ResourceRecord).order_by(ResourceRecord.id.desc()).limit(
        min(max(limit, 1), 500)
    )).all()
    return [{"id": row.resource_id, "resourceType": row.resource_type,
             "quality_score": row.quality_score, "created_at": row.created_at}
            for row in rows]


@app.get("/api/v1/metrics")
def metrics(db: Session = Depends(get_db)):
    total = db.scalar(select(func.count(ResourceRecord.id))) or 0
    avg = db.scalar(select(func.avg(ResourceRecord.quality_score))) or 0
    runs = db.scalar(select(func.count(ValidationRun.id))) or 0
    invalid = db.scalar(select(func.count(ValidationRun.id)).where(
        ValidationRun.status == "invalid"
    )) or 0
    return {"resources": total, "average_quality": round(float(avg), 1),
            "validation_runs": runs, "invalid_runs": invalid}
