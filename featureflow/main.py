import hashlib
import hmac
import logging
import secrets
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from featureflow.core.config import get_settings
from featureflow.database.models import (
    AuditEvent,
    ConfigurationRevision,
    Environment,
    EnvironmentFlagConfig,
    FeatureFlag,
    SDKKey,
    TargetingRule,
    now_utc,
)
from featureflow.database.session import get_db
from featureflow_sdk.evaluator import MAX_CONDITIONS, MAX_RULES, OPERATORS, evaluate_flag

logging.basicConfig(
    level=get_settings().log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s"
)
logger = logging.getLogger("featureflow")


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EnvironmentCreate(APIModel):
    name: str = Field(min_length=2, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    description: str = ""


class EnvironmentPatch(APIModel):
    name: str | None = Field(default=None, min_length=2, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    description: str | None = None
    active: bool | None = None


class FlagCreate(APIModel):
    key: str = Field(min_length=2, max_length=100, pattern=r"^[a-z][a-z0-9_]*$")
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    type: str = "BOOLEAN"
    owner: str = ""
    tags: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("type")
    @classmethod
    def valid_type(cls, value: str) -> str:
        if value not in {"BOOLEAN", "JSON"}:
            raise ValueError("type must be BOOLEAN or JSON")
        return value


class FlagPatch(APIModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    owner: str | None = None
    tags: list[str] | None = Field(default=None, max_length=30)


class Condition(APIModel):
    attribute: str = Field(min_length=1, max_length=100)
    operator: str
    value: Any = None

    @field_validator("operator")
    @classmethod
    def valid_operator(cls, value: str) -> str:
        if value not in OPERATORS:
            raise ValueError(f"operator must be one of {sorted(OPERATORS)}")
        return value


class RuleInput(APIModel):
    name: str = Field(min_length=1, max_length=120)
    priority: int = Field(default=0, ge=0)
    enabled: bool = True
    conditions: list[Condition] = Field(default_factory=list, max_length=MAX_CONDITIONS)
    rollout_percentage: float | None = Field(default=None, ge=0, le=100)
    result_value: Any = None
    stickiness_attribute: str | None = Field(default=None, max_length=100)


class RulePatch(APIModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    priority: int | None = Field(default=None, ge=0)
    enabled: bool | None = None
    conditions: list[Condition] | None = Field(default=None, max_length=MAX_CONDITIONS)
    rollout_percentage: float | None = Field(default=None, ge=0, le=100)
    result_value: Any = None
    stickiness_attribute: str | None = Field(default=None, max_length=100)


class ConfigPut(APIModel):
    enabled: bool
    default_value: Any
    rollout_percentage: float | None = Field(default=None, ge=0, le=100)
    stickiness_attribute: str = Field(default="user_id", min_length=1, max_length=100)
    expected_version: int | None = Field(default=None, ge=1)
    rules: list[RuleInput] = Field(default_factory=list, max_length=MAX_RULES)


class RollbackInput(APIModel):
    expected_version: int | None = Field(default=None, ge=1)


class RuleReorder(APIModel):
    environment_id: str
    rule_ids: list[str] = Field(min_length=1, max_length=MAX_RULES)
    expected_version: int | None = Field(default=None, ge=1)


class SimulateInput(APIModel):
    environment_id: str
    flag_key: str
    context: dict[str, Any] = Field(default_factory=dict)
    rollout_percentage: float | None = Field(default=None, ge=0, le=100)
    user_count: int = Field(default=0, ge=0, le=10_000)


def _admin(
    x_admin_api_key: str | None = Header(default=None, alias="X-Admin-API-Key"),
) -> str:
    expected = get_settings().admin_api_key
    if not x_admin_api_key or not hmac.compare_digest(x_admin_api_key, expected):
        raise HTTPException(status_code=401, detail="Invalid administrator credential.")
    return "admin"


def _not_found(value: Any, label: str) -> Any:
    if value is None:
        raise HTTPException(status_code=404, detail=f"{label} not found.")
    return value


def _env(db: Session, environment_id: str, lock: bool = False) -> Environment:
    query = select(Environment).where(Environment.id == environment_id)
    if lock:
        query = query.with_for_update()
    return _not_found(db.scalar(query), "Environment")


def _flag(db: Session, flag_id: str) -> FeatureFlag:
    return _not_found(db.get(FeatureFlag, flag_id), "Feature flag")


def _config(db: Session, environment_id: str, flag_id: str) -> EnvironmentFlagConfig:
    return _not_found(
        db.scalar(
            select(EnvironmentFlagConfig)
            .options(
                joinedload(EnvironmentFlagConfig.flag), joinedload(EnvironmentFlagConfig.rules)
            )
            .where(
                EnvironmentFlagConfig.environment_id == environment_id,
                EnvironmentFlagConfig.flag_id == flag_id,
            )
        ),
        "Environment flag configuration",
    )


def _config_dict(config: EnvironmentFlagConfig) -> dict[str, Any]:
    return {
        "key": config.flag.key,
        "type": config.flag.flag_type,
        "enabled": config.enabled,
        "default_value": config.default_value,
        "rollout_percentage": config.rollout_percentage,
        "stickiness_attribute": config.stickiness_attribute,
        "rules": [
            {
                "name": rule.name,
                "priority": rule.priority,
                "enabled": rule.enabled,
                "conditions": rule.conditions,
                "rollout_percentage": rule.rollout_percentage,
                "result_value": rule.result_value,
                "stickiness_attribute": rule.stickiness_attribute,
            }
            for rule in sorted(config.rules, key=lambda row: (row.priority, row.id))
        ],
    }


def _snapshot(db: Session, environment_id: str) -> dict[str, Any]:
    configs = (
        db.scalars(
            select(EnvironmentFlagConfig)
            .options(
                joinedload(EnvironmentFlagConfig.flag), joinedload(EnvironmentFlagConfig.rules)
            )
            .where(EnvironmentFlagConfig.environment_id == environment_id)
        )
        .unique()
        .all()
    )
    return {config.flag.key: _config_dict(config) for config in configs if not config.flag.archived}


def _record_change(
    db: Session,
    environment: Environment,
    *,
    action: str,
    flag_id: str | None,
    previous: dict[str, Any] | None,
    actor: str,
    description: str,
) -> None:
    environment.config_version += 1
    environment.updated_at = now_utc()
    db.flush()
    snapshot = _snapshot(db, environment.id)
    db.add(
        ConfigurationRevision(
            environment_id=environment.id,
            version=environment.config_version,
            snapshot=snapshot,
            actor=actor,
            description=description,
        )
    )
    db.add(
        AuditEvent(
            environment_id=environment.id,
            flag_id=flag_id,
            action=action,
            previous_state=previous,
            new_state=snapshot,
            actor=actor,
        )
    )


def _create_key() -> tuple[str, str]:
    raw = f"ff_{secrets.token_urlsafe(32)}"
    return raw, hashlib.sha256(raw.encode()).hexdigest()


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield


app = FastAPI(
    title="FeatureFlow API",
    version="0.1.0",
    description="Feature flag control plane and environment-scoped SDK configuration API.",
    lifespan=lifespan,
)


@app.exception_handler(IntegrityError)
def integrity_error_handler(_: Request, exc: IntegrityError) -> JSONResponse:
    logger.info("Database constraint rejected a request: %s", exc.__class__.__name__)
    return JSONResponse(
        status_code=409, content={"detail": "A unique or relational constraint was violated."}
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
def ready(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        db.execute(select(1))
    except Exception as exc:
        logger.exception("Readiness database check failed")
        raise HTTPException(status_code=503, detail="Database unavailable.") from exc
    return {"status": "ready"}


@app.get("/api/environments")
def list_environments(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: str = Depends(_admin),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(Environment).order_by(Environment.name).limit(limit).offset(offset)
    ).all()
    return [_environment_out(row) for row in rows]


def _environment_out(env: Environment) -> dict[str, Any]:
    return {
        "id": env.id,
        "name": env.name,
        "description": env.description,
        "active": env.active,
        "config_version": env.config_version,
        "rollout_salt": env.rollout_salt,
        "created_at": env.created_at.isoformat(),
        "updated_at": env.updated_at.isoformat(),
    }


@app.post("/api/environments", status_code=201)
def create_environment(
    data: EnvironmentCreate, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    row = Environment(
        name=data.name.lower(), description=data.description, rollout_salt=secrets.token_hex(16)
    )
    db.add(row)
    db.flush()
    db.add(
        ConfigurationRevision(
            environment_id=row.id,
            version=1,
            snapshot={},
            actor="admin",
            description="Environment created",
        )
    )
    db.add(
        AuditEvent(
            environment_id=row.id, action="environment.created", new_state=_environment_out(row)
        )
    )
    db.commit()
    return _environment_out(row)


@app.get("/api/environments/{environment_id}")
def get_environment(
    environment_id: str, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return _environment_out(_env(db, environment_id))


@app.patch("/api/environments/{environment_id}")
def patch_environment(
    environment_id: str,
    data: EnvironmentPatch,
    _: str = Depends(_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    row = _env(db, environment_id)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    db.commit()
    return _environment_out(row)


@app.delete("/api/environments/{environment_id}", status_code=204)
def delete_environment(
    environment_id: str, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> Response:
    row = _env(db, environment_id)
    if row.name in {"development", "staging", "production"}:
        raise HTTPException(status_code=409, detail="Default environments cannot be deleted.")
    db.delete(row)
    db.commit()
    return Response(status_code=204)


@app.post("/api/environments/{environment_id}/clone", status_code=201)
def clone_environment(
    environment_id: str,
    data: EnvironmentCreate,
    _: str = Depends(_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    source = _env(db, environment_id)
    clone = Environment(
        name=data.name.lower(), description=data.description, rollout_salt=secrets.token_hex(16)
    )
    db.add(clone)
    db.flush()
    source_configs = (
        db.scalars(
            select(EnvironmentFlagConfig)
            .options(joinedload(EnvironmentFlagConfig.rules))
            .where(EnvironmentFlagConfig.environment_id == source.id)
        )
        .unique()
        .all()
    )
    for source_config in source_configs:
        copied = EnvironmentFlagConfig(
            environment_id=clone.id,
            flag_id=source_config.flag_id,
            enabled=source_config.enabled,
            default_value=source_config.default_value,
            rollout_percentage=source_config.rollout_percentage,
            stickiness_attribute=source_config.stickiness_attribute,
        )
        db.add(copied)
        db.flush()
        for rule in source_config.rules:
            copied.rules.append(
                TargetingRule(
                    name=rule.name,
                    priority=rule.priority,
                    enabled=rule.enabled,
                    conditions=rule.conditions,
                    rollout_percentage=rule.rollout_percentage,
                    stickiness_attribute=rule.stickiness_attribute,
                    result_value=rule.result_value,
                )
            )
    db.flush()
    db.add(
        ConfigurationRevision(
            environment_id=clone.id,
            version=1,
            snapshot=_snapshot(db, clone.id),
            description=f"Cloned from {source.name}",
        )
    )
    db.add(
        AuditEvent(
            environment_id=clone.id,
            action="environment.cloned",
            new_state={"source_environment_id": source.id},
        )
    )
    db.commit()
    return _environment_out(clone)


@app.get("/api/flags")
def list_flags(
    include_archived: bool = False,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: str = Depends(_admin),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    query = select(FeatureFlag).order_by(FeatureFlag.key)
    if not include_archived:
        query = query.where(FeatureFlag.archived.is_(False))
    query = query.limit(limit).offset(offset)
    return [_flag_out(row) for row in db.scalars(query).all()]


def _flag_out(flag: FeatureFlag) -> dict[str, Any]:
    return {
        "id": flag.id,
        "key": flag.key,
        "name": flag.name,
        "description": flag.description,
        "type": flag.flag_type,
        "owner": flag.owner,
        "tags": flag.tags,
        "archived": flag.archived,
        "created_at": flag.created_at.isoformat(),
        "updated_at": flag.updated_at.isoformat(),
    }


@app.post("/api/flags", status_code=201)
def create_flag(
    data: FlagCreate, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    flag = FeatureFlag(
        key=data.key,
        name=data.name,
        description=data.description,
        flag_type=data.type,
        owner=data.owner,
        tags=data.tags,
    )
    db.add(flag)
    db.flush()
    for env in db.scalars(select(Environment)).all():
        initial_value = False if data.type == "BOOLEAN" else {}
        config = EnvironmentFlagConfig(
            environment_id=env.id, flag=flag, enabled=False, default_value=initial_value
        )
        db.add(config)
        db.flush()
        _record_change(
            db,
            env,
            action="flag.created",
            flag_id=flag.id,
            previous=None,
            actor="admin",
            description=f"Created flag {flag.key}",
        )
    db.add(AuditEvent(action="flag.created", flag_id=flag.id, new_state=_flag_out(flag)))
    db.commit()
    return _flag_out(flag)


@app.get("/api/flags/{flag_id}")
def get_flag(
    flag_id: str, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return _flag_out(_flag(db, flag_id))


@app.patch("/api/flags/{flag_id}")
def patch_flag(
    flag_id: str, data: FlagPatch, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    flag = _flag(db, flag_id)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(flag, key, value)
    db.commit()
    return _flag_out(flag)


@app.delete("/api/flags/{flag_id}", status_code=204)
def delete_flag(flag_id: str, _: str = Depends(_admin), db: Session = Depends(get_db)) -> Response:
    flag = _flag(db, flag_id)
    envs = db.scalars(select(Environment).with_for_update()).all()
    previous_by_environment = {env.id: _snapshot(db, env.id) for env in envs}
    db.delete(flag)
    db.flush()
    for env in envs:
        _record_change(
            db,
            env,
            action="flag.deleted",
            flag_id=None,
            previous=previous_by_environment[env.id],
            actor="admin",
            description=f"Deleted flag {flag.key}",
        )
    db.commit()
    return Response(status_code=204)


@app.post("/api/flags/{flag_id}/archive")
def archive_flag(
    flag_id: str, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> dict[str, bool]:
    flag = _flag(db, flag_id)
    flag.archived = True
    flag.updated_at = now_utc()
    configs = db.scalars(
        select(EnvironmentFlagConfig).where(EnvironmentFlagConfig.flag_id == flag.id)
    ).all()
    for config in configs:
        env = _env(db, config.environment_id, lock=True)
        previous = _config_dict(_config(db, env.id, flag.id))
        config.enabled = False
        _record_change(
            db,
            env,
            action="flag.archived",
            flag_id=flag.id,
            previous=previous,
            actor="admin",
            description=f"Archived flag {flag.key}",
        )
    db.commit()
    return {"archived": True}


@app.get("/api/environments/{environment_id}/flags")
def list_environment_flags(
    environment_id: str, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    _env(db, environment_id)
    configs = (
        db.scalars(
            select(EnvironmentFlagConfig)
            .options(
                joinedload(EnvironmentFlagConfig.flag), joinedload(EnvironmentFlagConfig.rules)
            )
            .where(EnvironmentFlagConfig.environment_id == environment_id)
        )
        .unique()
        .all()
    )
    return [_config_dict(config) | {"flag_id": config.flag_id} for config in configs]


@app.get("/api/environments/{environment_id}/flags/{flag_id}")
def get_environment_flag(
    environment_id: str, flag_id: str, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return _config_dict(_config(db, environment_id, flag_id))


@app.put("/api/environments/{environment_id}/flags/{flag_id}")
def put_environment_flag(
    environment_id: str,
    flag_id: str,
    data: ConfigPut,
    actor: str = Depends(_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    env = _env(db, environment_id, lock=True)
    flag = _flag(db, flag_id)
    if data.expected_version is not None and data.expected_version != env.config_version:
        raise HTTPException(
            status_code=409,
            detail=f"Configuration version is {env.config_version}, not {data.expected_version}.",
        )
    if flag.flag_type == "BOOLEAN" and not isinstance(data.default_value, bool):
        raise HTTPException(
            status_code=422, detail="Boolean flags require a boolean default_value."
        )
    if flag.flag_type == "BOOLEAN" and any(
        rule.result_value is not None and not isinstance(rule.result_value, bool)
        for rule in data.rules
    ):
        raise HTTPException(
            status_code=422, detail="Boolean flag rules require boolean result_value values."
        )
    config = db.scalar(
        select(EnvironmentFlagConfig).where(
            EnvironmentFlagConfig.environment_id == env.id, EnvironmentFlagConfig.flag_id == flag.id
        )
    )
    is_new = config is None
    if is_new:
        config = EnvironmentFlagConfig(environment_id=env.id, flag_id=flag.id)
        db.add(config)
        db.flush()
    previous = None if is_new else _config_dict(_config(db, env.id, flag.id))
    config.enabled = data.enabled
    config.default_value = data.default_value
    config.rollout_percentage = data.rollout_percentage
    config.stickiness_attribute = data.stickiness_attribute
    config.rules.clear()
    for rule in data.rules:
        config.rules.append(TargetingRule(**rule.model_dump()))
    db.flush()
    _record_change(
        db,
        env,
        action="configuration.updated",
        flag_id=flag.id,
        previous=previous,
        actor=actor,
        description=f"Updated {flag.key}",
    )
    db.commit()
    return _config_dict(_config(db, env.id, flag.id)) | {"version": env.config_version}


@app.get("/api/flags/{flag_id}/rules")
def get_flag_rules(
    flag_id: str, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    _flag(db, flag_id)
    rules = db.scalars(
        select(TargetingRule)
        .join(EnvironmentFlagConfig)
        .where(EnvironmentFlagConfig.flag_id == flag_id)
        .order_by(EnvironmentFlagConfig.environment_id, TargetingRule.priority)
    ).all()
    return [_rule_out(rule) for rule in rules]


def _rule_out(rule: TargetingRule) -> dict[str, Any]:
    return {
        "id": rule.id,
        "config_id": rule.config_id,
        "name": rule.name,
        "priority": rule.priority,
        "enabled": rule.enabled,
        "conditions": rule.conditions,
        "rollout_percentage": rule.rollout_percentage,
        "result_value": rule.result_value,
        "stickiness_attribute": rule.stickiness_attribute,
    }


@app.post("/api/flags/{flag_id}/rules", status_code=201)
def create_rule(
    flag_id: str,
    environment_id: str,
    data: RuleInput,
    actor: str = Depends(_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    env = _env(db, environment_id, lock=True)
    config = _config(db, env.id, flag_id)
    if config.flag.flag_type == "BOOLEAN" and (
        data.result_value is not None and not isinstance(data.result_value, bool)
    ):
        raise HTTPException(
            status_code=422, detail="Boolean flag rules require boolean result_value values."
        )
    if len(config.rules) >= MAX_RULES:
        raise HTTPException(status_code=422, detail=f"Maximum of {MAX_RULES} rules reached.")
    previous = _config_dict(config)
    rule = TargetingRule(**data.model_dump())
    config.rules.append(rule)
    db.flush()
    _record_change(
        db,
        env,
        action="rule.created",
        flag_id=flag_id,
        previous=previous,
        actor=actor,
        description=f"Created rule {data.name}",
    )
    db.commit()
    return _rule_out(rule)


@app.patch("/api/rules/{rule_id}")
def patch_rule(
    rule_id: str, data: RulePatch, actor: str = Depends(_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    rule = _not_found(db.get(TargetingRule, rule_id), "Rule")
    config = _config(db, rule.config.environment_id, rule.config.flag_id)
    env = _env(db, config.environment_id, lock=True)
    updates = data.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=422, detail="At least one rule field must be provided.")
    if config.flag.flag_type == "BOOLEAN" and (
        updates.get("result_value") is not None and not isinstance(updates["result_value"], bool)
    ):
        raise HTTPException(
            status_code=422, detail="Boolean flag rules require boolean result_value values."
        )
    previous = _config_dict(config)
    for key, value in updates.items():
        setattr(rule, key, value)
    _record_change(
        db,
        env,
        action="rule.updated",
        flag_id=config.flag_id,
        previous=previous,
        actor=actor,
        description=f"Updated rule {rule.name}",
    )
    db.commit()
    return _rule_out(rule)


@app.post("/api/rules/reorder")
def reorder_rules(
    data: RuleReorder, actor: str = Depends(_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    if len(set(data.rule_ids)) != len(data.rule_ids):
        raise HTTPException(status_code=422, detail="rule_ids must not contain duplicates.")
    rules = db.scalars(select(TargetingRule).where(TargetingRule.id.in_(data.rule_ids))).all()
    if len(rules) != len(data.rule_ids):
        raise HTTPException(status_code=404, detail="One or more rules were not found.")
    config_ids = {rule.config_id for rule in rules}
    if len(config_ids) != 1:
        raise HTTPException(
            status_code=422, detail="All reordered rules must belong to one configuration."
        )
    config = _not_found(db.get(EnvironmentFlagConfig, next(iter(config_ids))), "Configuration")
    env = _env(db, data.environment_id, lock=True)
    if config.environment_id != env.id:
        raise HTTPException(
            status_code=422, detail="Rules do not belong to the requested environment."
        )
    current_rules = db.scalars(
        select(TargetingRule).where(TargetingRule.config_id == config.id)
    ).all()
    if {rule.id for rule in current_rules} != set(data.rule_ids):
        raise HTTPException(
            status_code=422, detail="rule_ids must include every rule in this configuration."
        )
    if data.expected_version is not None and data.expected_version != env.config_version:
        raise HTTPException(
            status_code=409,
            detail=f"Configuration version is {env.config_version}, not {data.expected_version}.",
        )
    previous = _config_dict(_config(db, env.id, config.flag_id))
    rules_by_id = {rule.id: rule for rule in current_rules}
    for priority, rule_id in enumerate(data.rule_ids):
        rules_by_id[rule_id].priority = priority
    _record_change(
        db,
        env,
        action="rules.reordered",
        flag_id=config.flag_id,
        previous=previous,
        actor=actor,
        description="Reordered targeting rules",
    )
    db.commit()
    return {
        "version": env.config_version,
        "rules": [_rule_out(rule) for rule in sorted(current_rules, key=lambda row: row.priority)],
    }


@app.delete("/api/rules/{rule_id}", status_code=204)
def delete_rule(
    rule_id: str, actor: str = Depends(_admin), db: Session = Depends(get_db)
) -> Response:
    rule = _not_found(db.get(TargetingRule, rule_id), "Rule")
    config = _config(db, rule.config.environment_id, rule.config.flag_id)
    env = _env(db, config.environment_id, lock=True)
    previous = _config_dict(config)
    config.rules.remove(rule)
    db.flush()
    _record_change(
        db,
        env,
        action="rule.deleted",
        flag_id=config.flag_id,
        previous=previous,
        actor=actor,
        description=f"Deleted rule {rule.name}",
    )
    db.commit()
    return Response(status_code=204)


@app.get("/api/environments/{environment_id}/sdk-keys")
def list_sdk_keys(
    environment_id: str, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    _env(db, environment_id)
    rows = db.scalars(select(SDKKey).where(SDKKey.environment_id == environment_id)).all()
    return [
        {
            "id": row.id,
            "name": row.name,
            "active": row.active,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


@app.post("/api/environments/{environment_id}/sdk-keys", status_code=201)
def create_sdk_key(
    environment_id: str,
    name: str = Query(default="SDK key", max_length=120),
    _: str = Depends(_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _env(db, environment_id)
    raw, hashed = _create_key()
    row = SDKKey(environment_id=environment_id, name=name, key_hash=hashed)
    db.add(row)
    db.commit()
    return {
        "id": row.id,
        "name": row.name,
        "sdk_key": raw,
        "created_at": row.created_at.isoformat(),
    }


@app.post("/api/sdk-keys/{key_id}/rotate")
def rotate_sdk_key(
    key_id: str, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    row = _not_found(db.get(SDKKey, key_id), "SDK key")
    row.active = False
    row.revoked_at = now_utc()
    raw, hashed = _create_key()
    replacement = SDKKey(environment_id=row.environment_id, name=row.name, key_hash=hashed)
    db.add(replacement)
    db.commit()
    return {"id": replacement.id, "name": replacement.name, "sdk_key": raw}


@app.post("/api/sdk-keys/{key_id}/revoke")
def revoke_sdk_key(
    key_id: str, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> dict[str, bool]:
    row = _not_found(db.get(SDKKey, key_id), "SDK key")
    row.active = False
    row.revoked_at = now_utc()
    db.commit()
    return {"revoked": True}


def _authenticate_sdk(db: Session, authorization: str | None) -> SDKKey:
    token = authorization.removeprefix("Bearer ").strip() if authorization else ""
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    row = db.scalar(select(SDKKey).where(SDKKey.key_hash == token_hash, SDKKey.active.is_(True)))
    if row is None:
        raise HTTPException(status_code=401, detail="Invalid or revoked SDK key.")
    return row


@app.get("/sdk/v1/config")
def sdk_config(
    response: Response,
    if_none_match: str | None = Header(default=None, alias="If-None-Match"),
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Any:
    key = _authenticate_sdk(db, authorization)
    env = _env(db, key.environment_id)
    etag = f'"{env.id}-{env.config_version}"'
    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = "private, no-cache"
    if if_none_match == etag:
        response.status_code = 304
        return Response(
            status_code=304, headers={"ETag": etag, "Cache-Control": "private, no-cache"}
        )
    return {
        "environment": env.name,
        "version": env.config_version,
        "rollout_salt": env.rollout_salt,
        "flags": _snapshot(db, env.id),
    }


@app.get("/sdk/v1/health")
def sdk_health(
    authorization: str | None = Header(default=None), db: Session = Depends(get_db)
) -> dict[str, Any]:
    key = _authenticate_sdk(db, authorization)
    env = _env(db, key.environment_id)
    return {"environment": env.name, "version": env.config_version, "status": "ok"}


@app.get("/api/environments/{environment_id}/revisions")
def list_revisions(
    environment_id: str, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    _env(db, environment_id)
    rows = db.scalars(
        select(ConfigurationRevision)
        .where(ConfigurationRevision.environment_id == environment_id)
        .order_by(ConfigurationRevision.version.desc())
    ).all()
    return [_revision_out(row, include_snapshot=False) for row in rows]


def _revision_out(row: ConfigurationRevision, include_snapshot: bool = True) -> dict[str, Any]:
    result = {
        "id": row.id,
        "environment_id": row.environment_id,
        "version": row.version,
        "actor": row.actor,
        "description": row.description,
        "created_at": row.created_at.isoformat(),
    }
    if include_snapshot:
        result["snapshot"] = row.snapshot
    return result


@app.get("/api/revisions/{revision_id}")
def get_revision(
    revision_id: str, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return _revision_out(_not_found(db.get(ConfigurationRevision, revision_id), "Revision"))


@app.post("/api/revisions/{revision_id}/rollback")
def rollback_revision(
    revision_id: str,
    data: RollbackInput,
    actor: str = Depends(_admin),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    revision = _not_found(db.get(ConfigurationRevision, revision_id), "Revision")
    env = _env(db, revision.environment_id, lock=True)
    if data.expected_version is not None and data.expected_version != env.config_version:
        raise HTTPException(
            status_code=409,
            detail=f"Configuration version is {env.config_version}, not {data.expected_version}.",
        )
    previous = _snapshot(db, env.id)
    current_configs = (
        db.scalars(
            select(EnvironmentFlagConfig)
            .options(joinedload(EnvironmentFlagConfig.flag))
            .where(EnvironmentFlagConfig.environment_id == env.id)
        )
        .unique()
        .all()
    )
    restored_keys = set(revision.snapshot)
    for current in current_configs:
        if current.flag.key not in restored_keys:
            current.enabled = False
            current.default_value = False if current.flag.flag_type == "BOOLEAN" else {}
            current.rollout_percentage = None
            current.rules.clear()
    for flag_key, value in revision.snapshot.items():
        flag = db.scalar(select(FeatureFlag).where(FeatureFlag.key == flag_key))
        if flag is None:
            continue
        config = db.scalar(
            select(EnvironmentFlagConfig).where(
                EnvironmentFlagConfig.environment_id == env.id,
                EnvironmentFlagConfig.flag_id == flag.id,
            )
        )
        if config is None:
            config = EnvironmentFlagConfig(environment_id=env.id, flag_id=flag.id)
            db.add(config)
            db.flush()
        config.enabled = value["enabled"]
        config.default_value = value["default_value"]
        config.rollout_percentage = value.get("rollout_percentage")
        config.stickiness_attribute = value.get("stickiness_attribute", "user_id")
        config.rules.clear()
        for item in value.get("rules", []):
            config.rules.append(
                TargetingRule(
                    name=item["name"],
                    priority=item["priority"],
                    enabled=item["enabled"],
                    conditions=item["conditions"],
                    rollout_percentage=item.get("rollout_percentage"),
                    stickiness_attribute=item.get("stickiness_attribute"),
                    result_value=item.get("result_value"),
                )
            )
    db.flush()
    _record_change(
        db,
        env,
        action="configuration.rollback",
        flag_id=None,
        previous=previous,
        actor=actor,
        description=f"Rolled back to revision {revision.version}",
    )
    db.commit()
    return {"version": env.config_version, "rolled_back_to": revision.version}


@app.get("/api/audit")
def list_audit(
    environment_id: str | None = None,
    flag_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: str = Depends(_admin),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    query = select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(limit).offset(offset)
    if environment_id:
        query = query.where(AuditEvent.environment_id == environment_id)
    if flag_id:
        query = query.where(AuditEvent.flag_id == flag_id)
    return [
        {
            "id": item.id,
            "environment_id": item.environment_id,
            "flag_id": item.flag_id,
            "action": item.action,
            "previous_state": item.previous_state,
            "new_state": item.new_state,
            "actor": item.actor,
            "created_at": item.created_at.isoformat(),
        }
        for item in db.scalars(query).all()
    ]


@app.post("/api/simulator/evaluate")
def simulate(
    data: SimulateInput, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    env = _env(db, data.environment_id)
    flag = db.scalar(select(FeatureFlag).where(FeatureFlag.key == data.flag_key))
    if flag is None:
        raise HTTPException(status_code=404, detail="Feature flag not found.")
    config = db.scalar(
        select(EnvironmentFlagConfig).where(
            EnvironmentFlagConfig.environment_id == env.id, EnvironmentFlagConfig.flag_id == flag.id
        )
    )
    wire = _config_dict(_config(db, env.id, flag.id)) if config else None
    if wire and data.rollout_percentage is not None:
        wire["rollout_percentage"] = data.rollout_percentage
    return evaluate_flag(
        flag_key=data.flag_key,
        flag=wire,
        context=data.context,
        default=False,
        salt=env.rollout_salt,
    )


def _simulated_as_enabled(details: dict[str, Any], flag_type: str) -> bool:
    if flag_type == "JSON":
        return details.get("reason") in {"rule_match", "default_value", "rollout_match"}
    return details.get("value") is True


@app.post("/api/simulator/bulk-evaluate")
def bulk_simulate(
    data: SimulateInput, _: str = Depends(_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    if data.user_count < 1:
        raise HTTPException(status_code=422, detail="user_count must be at least one.")
    env = _env(db, data.environment_id)
    flag = db.scalar(select(FeatureFlag).where(FeatureFlag.key == data.flag_key))
    if flag is None:
        raise HTTPException(status_code=404, detail="Feature flag not found.")
    config = db.scalar(
        select(EnvironmentFlagConfig).where(
            EnvironmentFlagConfig.environment_id == env.id, EnvironmentFlagConfig.flag_id == flag.id
        )
    )
    wire = _config_dict(_config(db, env.id, flag.id)) if config else None
    if wire and data.rollout_percentage is not None:
        wire["rollout_percentage"] = data.rollout_percentage
    result = []
    for index in range(data.user_count):
        context = dict(data.context)
        context["user_id"] = f"sim-user-{index:06d}"
        details = evaluate_flag(
            flag_key=data.flag_key, flag=wire, context=context, default=False, salt=env.rollout_salt
        )
        result.append({"user_id": context["user_id"], **details})
    enabled = sum(_simulated_as_enabled(item, flag.flag_type) for item in result)
    expected = (
        data.rollout_percentage
        if data.rollout_percentage is not None
        else (wire or {}).get("rollout_percentage")
    )
    return {
        "total": len(result),
        "enabled": enabled,
        "disabled": len(result) - enabled,
        "actual_percentage": enabled * 100 / len(result),
        "expected_percentage": expected,
        "difference_percentage": (
            enabled * 100 / len(result) - expected if expected is not None else None
        ),
        "evaluations": result,
    }
