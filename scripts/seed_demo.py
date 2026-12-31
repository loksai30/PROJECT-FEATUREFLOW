import os
from pathlib import Path

from sqlalchemy import select

from featureflow.database.models import (
    AuditEvent,
    ConfigurationRevision,
    Environment,
    EnvironmentFlagConfig,
    FeatureFlag,
    SDKKey,
    TargetingRule,
)
from featureflow.database.session import SessionLocal
from featureflow.main import _create_key, _snapshot

DEFAULTS = {
    "development": ("Local development environment", 100.0),
    "staging": ("Pre-production verification environment", 50.0),
    "production": ("Customer-facing production environment", 10.0),
}
FLAGS = [
    ("new_checkout", "New checkout", "Progressive checkout experience", "BOOLEAN"),
    ("new_search", "New search", "Updated search experience", "BOOLEAN"),
    ("dark_mode", "Dark mode", "Dark theme preference support", "BOOLEAN"),
    ("free_shipping_banner", "Free shipping banner", "Promotional shipping banner", "BOOLEAN"),
    ("checkout_configuration", "Checkout configuration", "Checkout UI configuration", "JSON"),
]


def seed() -> None:
    key_path = Path(os.getenv("DEMO_SDK_KEY_FILE", ".demo-sdk-key"))
    key_path.parent.mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        environments: dict[str, Environment] = {}
        for name, (description, _) in DEFAULTS.items():
            env = db.scalar(select(Environment).where(Environment.name == name))
            if env is None:
                env = Environment(
                    name=name, description=description, rollout_salt=f"featureflow-{name}-salt"
                )
                db.add(env)
                db.flush()
                db.add(
                    ConfigurationRevision(
                        environment_id=env.id,
                        version=1,
                        snapshot={},
                        actor="seed",
                        description="Seeded default environment",
                    )
                )
            environments[name] = env

        flags: dict[str, FeatureFlag] = {}
        for key, name, description, kind in FLAGS:
            flag = db.scalar(select(FeatureFlag).where(FeatureFlag.key == key))
            if flag is None:
                flag = FeatureFlag(
                    key=key,
                    name=name,
                    description=description,
                    flag_type=kind,
                    owner="FeatureFlow demo",
                    tags=["demo"],
                )
                db.add(flag)
                db.flush()
            flags[key] = flag

        for env_name, env in environments.items():
            for key, flag in flags.items():
                config = db.scalar(
                    select(EnvironmentFlagConfig).where(
                        EnvironmentFlagConfig.environment_id == env.id,
                        EnvironmentFlagConfig.flag_id == flag.id,
                    )
                )
                if config is None:
                    percentage = DEFAULTS[env_name][1] if key == "new_checkout" else None
                    enabled = (
                        env_name == "development"
                        or (
                            env_name == "staging"
                            and key in {"new_checkout", "dark_mode", "checkout_configuration"}
                        )
                        or (
                            env_name == "production"
                            and key in {"new_checkout", "free_shipping_banner"}
                        )
                    )
                    if key == "new_checkout":
                        enabled = True
                    value = (
                        {"button_color": "blue", "show_discount": True, "max_items": 10}
                        if key == "checkout_configuration"
                        else True
                    )
                    config = EnvironmentFlagConfig(
                        environment_id=env.id,
                        flag_id=flag.id,
                        enabled=enabled,
                        default_value=value,
                        rollout_percentage=percentage,
                    )
                    db.add(config)
                    if key == "new_checkout":
                        db.flush()
                        db.add(
                            TargetingRule(
                                config_id=config.id,
                                name="Premium customers",
                                priority=0,
                                enabled=True,
                                conditions=[
                                    {"attribute": "plan", "operator": "EQUALS", "value": "premium"}
                                ],
                                rollout_percentage=None,
                                result_value=True,
                            )
                        )
                    db.flush()
                    env.config_version += 1
                    db.flush()
                    db.add(
                        ConfigurationRevision(
                            environment_id=env.id,
                            version=env.config_version,
                            snapshot=_snapshot(db, env.id),
                            actor="seed",
                            description=f"Seeded {key} configuration",
                        )
                    )
                    db.add(
                        AuditEvent(
                            environment_id=env.id,
                            flag_id=flag.id,
                            action="configuration.seeded",
                            actor="seed",
                        )
                    )

        demo_env = environments["development"]
        active = db.scalar(
            select(SDKKey).where(SDKKey.environment_id == demo_env.id, SDKKey.active.is_(True))
        )
        raw_key = None
        if active is None:
            raw_key, digest = _create_key()
            db.add(SDKKey(environment_id=demo_env.id, name="Local demo", key_hash=digest))
        db.commit()
        if raw_key:
            key_path.write_text(raw_key, encoding="utf-8")
            key_path.chmod(0o600)
        elif not key_path.exists():
            raise RuntimeError(
                "Development SDK key already exists but its one-time value is unavailable. "
                "Rotate it via the dashboard/API, then place the returned key in "
                "/run/featureflow/demo-sdk-key."
            )


if __name__ == "__main__":
    seed()
