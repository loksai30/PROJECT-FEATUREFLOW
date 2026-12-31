def test_admin_auth_and_environment_flag_config(api_client, admin_headers):
    assert api_client.get("/api/environments").status_code == 401
    env = api_client.post(
        "/api/environments", headers=admin_headers, json={"name": "test", "description": "test env"}
    )
    assert env.status_code == 201
    flag = api_client.post(
        "/api/flags",
        headers=admin_headers,
        json={"key": "checkout", "name": "Checkout", "type": "BOOLEAN"},
    )
    assert flag.status_code == 201
    env_id, flag_id = env.json()["id"], flag.json()["id"]
    version = api_client.get(f"/api/environments/{env_id}", headers=admin_headers).json()[
        "config_version"
    ]
    config = api_client.put(
        f"/api/environments/{env_id}/flags/{flag_id}",
        headers=admin_headers,
        json={
            "enabled": True,
            "default_value": True,
            "rollout_percentage": 25,
            "stickiness_attribute": "user_id",
            "expected_version": version,
            "rules": [],
        },
    )
    assert config.status_code == 200
    assert config.json()["version"] == version + 1
    conflict = api_client.put(
        f"/api/environments/{env_id}/flags/{flag_id}",
        headers=admin_headers,
        json={"enabled": False, "default_value": False, "expected_version": version, "rules": []},
    )
    assert conflict.status_code == 409


def test_sdk_key_environment_scope_etag_and_revoke(api_client, admin_headers):
    env = api_client.post(
        "/api/environments", headers=admin_headers, json={"name": "sdk-test"}
    ).json()
    created = api_client.post(f"/api/environments/{env['id']}/sdk-keys", headers=admin_headers)
    assert created.status_code == 201
    key = created.json()["sdk_key"]
    first = api_client.get("/sdk/v1/config", headers={"Authorization": f"Bearer {key}"})
    assert first.status_code == 200
    assert first.json()["environment"] == "sdk-test"
    assert "admin" not in first.text.lower()
    second = api_client.get(
        "/sdk/v1/config",
        headers={"Authorization": f"Bearer {key}", "If-None-Match": first.headers["etag"]},
    )
    assert second.status_code == 304
    assert (
        api_client.get("/sdk/v1/config", headers={"Authorization": "Bearer wrong"}).status_code
        == 401
    )
    key_id = created.json()["id"]
    assert (
        api_client.post(f"/api/sdk-keys/{key_id}/revoke", headers=admin_headers).status_code == 200
    )
    assert (
        api_client.get("/sdk/v1/config", headers={"Authorization": f"Bearer {key}"}).status_code
        == 401
    )


def test_key_rotation_returns_new_key_and_revokes_old_key(api_client, admin_headers):
    env = api_client.post(
        "/api/environments", headers=admin_headers, json={"name": "rotation"}
    ).json()
    created = api_client.post(
        f"/api/environments/{env['id']}/sdk-keys", headers=admin_headers
    ).json()
    rotated = api_client.post(f"/api/sdk-keys/{created['id']}/rotate", headers=admin_headers)
    assert rotated.status_code == 200
    assert rotated.json()["sdk_key"] != created["sdk_key"]
    assert (
        api_client.get(
            "/sdk/v1/config", headers={"Authorization": f"Bearer {created['sdk_key']}"}
        ).status_code
        == 401
    )
    assert (
        api_client.get(
            "/sdk/v1/config", headers={"Authorization": f"Bearer {rotated.json()['sdk_key']}"}
        ).status_code
        == 200
    )


def test_environment_clone_is_independent(api_client, admin_headers):
    source = api_client.post(
        "/api/environments", headers=admin_headers, json={"name": "clone-source"}
    ).json()
    flag = api_client.post(
        "/api/flags", headers=admin_headers, json={"key": "clone_flag", "name": "Clone flag"}
    ).json()
    source_now = api_client.get(f"/api/environments/{source['id']}", headers=admin_headers).json()
    configured = api_client.put(
        f"/api/environments/{source['id']}/flags/{flag['id']}",
        headers=admin_headers,
        json={
            "enabled": True,
            "default_value": True,
            "expected_version": source_now["config_version"],
            "rules": [],
        },
    )
    assert configured.status_code == 200
    clone = api_client.post(
        f"/api/environments/{source['id']}/clone",
        headers=admin_headers,
        json={"name": "clone-target", "description": "isolated copy"},
    ).json()
    copied = api_client.get(
        f"/api/environments/{clone['id']}/flags/{flag['id']}", headers=admin_headers
    ).json()
    assert copied["enabled"] is True
    assert clone["rollout_salt"] != source["rollout_salt"]
    changed = api_client.put(
        f"/api/environments/{clone['id']}/flags/{flag['id']}",
        headers=admin_headers,
        json={"enabled": False, "default_value": False, "expected_version": 1, "rules": []},
    )
    assert changed.status_code == 200
    original = api_client.get(
        f"/api/environments/{source['id']}/flags/{flag['id']}", headers=admin_headers
    ).json()
    assert original["enabled"] is True


def test_targeting_rule_crud_reorder_versions_and_audit(api_client, admin_headers):
    env = api_client.post(
        "/api/environments", headers=admin_headers, json={"name": "rules-env"}
    ).json()
    flag = api_client.post(
        "/api/flags", headers=admin_headers, json={"key": "rules_flag", "name": "Rules"}
    ).json()
    first = api_client.post(
        f"/api/flags/{flag['id']}/rules",
        headers=admin_headers,
        params={"environment_id": env["id"]},
        json={
            "name": "first",
            "priority": 0,
            "conditions": [{"attribute": "plan", "operator": "EQUALS", "value": "premium"}],
            "result_value": True,
        },
    )
    second = api_client.post(
        f"/api/flags/{flag['id']}/rules",
        headers=admin_headers,
        params={"environment_id": env["id"]},
        json={"name": "second", "priority": 1, "conditions": [], "result_value": False},
    )
    assert first.status_code == second.status_code == 201
    version = api_client.get(f"/api/environments/{env['id']}", headers=admin_headers).json()[
        "config_version"
    ]
    reordered = api_client.post(
        "/api/rules/reorder",
        headers=admin_headers,
        json={
            "environment_id": env["id"],
            "rule_ids": [second.json()["id"], first.json()["id"]],
            "expected_version": version,
        },
    )
    assert reordered.status_code == 200
    assert [rule["id"] for rule in reordered.json()["rules"]] == [
        second.json()["id"],
        first.json()["id"],
    ]
    latest = api_client.get(
        f"/api/environments/{env['id']}/revisions", headers=admin_headers
    ).json()[0]
    snapshot = api_client.get(f"/api/revisions/{latest['id']}", headers=admin_headers).json()[
        "snapshot"
    ]
    assert len(snapshot["rules_flag"]["rules"]) == 2
    patched = api_client.patch(
        f"/api/rules/{first.json()['id']}",
        headers=admin_headers,
        json={"name": "renamed"},
    )
    assert patched.status_code == 200
    assert patched.json()["name"] == "renamed"


def test_bulk_simulator_expands_stable_cohort(api_client, admin_headers):
    env = api_client.post(
        "/api/environments", headers=admin_headers, json={"name": "simulator"}
    ).json()
    flag = api_client.post(
        "/api/flags", headers=admin_headers, json={"key": "rollout", "name": "Rollout"}
    ).json()
    current = api_client.get(f"/api/environments/{env['id']}", headers=admin_headers).json()
    configured = api_client.put(
        f"/api/environments/{env['id']}/flags/{flag['id']}",
        headers=admin_headers,
        json={
            "enabled": True,
            "default_value": True,
            "expected_version": current["config_version"],
            "rules": [],
        },
    )
    assert configured.status_code == 200
    payload = {
        "environment_id": env["id"],
        "flag_key": flag["key"],
        "context": {},
        "user_count": 1_000,
    }
    at_10 = api_client.post(
        "/api/simulator/bulk-evaluate",
        headers=admin_headers,
        json={**payload, "rollout_percentage": 10},
    )
    at_25 = api_client.post(
        "/api/simulator/bulk-evaluate",
        headers=admin_headers,
        json={**payload, "rollout_percentage": 25},
    )
    assert at_10.status_code == at_25.status_code == 200
    users_10 = {row["user_id"] for row in at_10.json()["evaluations"] if row["value"]}
    users_25 = {row["user_id"] for row in at_25.json()["evaluations"] if row["value"]}
    assert users_10 <= users_25
    assert at_25.json()["difference_percentage"] is not None


def test_bulk_simulator_counts_served_json_values_not_truthiness(api_client, admin_headers):
    env = api_client.post(
        "/api/environments", headers=admin_headers, json={"name": "json-simulator"}
    ).json()
    flag = api_client.post(
        "/api/flags",
        headers=admin_headers,
        json={"key": "json_rollout", "name": "JSON rollout", "type": "JSON"},
    ).json()
    version = api_client.get(f"/api/environments/{env['id']}", headers=admin_headers).json()[
        "config_version"
    ]
    configured = api_client.put(
        f"/api/environments/{env['id']}/flags/{flag['id']}",
        headers=admin_headers,
        json={
            "enabled": True,
            "default_value": {},
            "rollout_percentage": 100,
            "expected_version": version,
            "rules": [],
        },
    )
    assert configured.status_code == 200
    payload = {
        "environment_id": env["id"],
        "flag_key": flag["key"],
        "context": {},
        "user_count": 100,
    }

    at_100 = api_client.post("/api/simulator/bulk-evaluate", headers=admin_headers, json=payload)
    assert at_100.status_code == 200
    assert at_100.json()["enabled"] == 100
    assert at_100.json()["actual_percentage"] == 100

    at_0 = api_client.post(
        "/api/simulator/bulk-evaluate",
        headers=admin_headers,
        json={**payload, "rollout_percentage": 0},
    )
    assert at_0.status_code == 200
    assert at_0.json()["enabled"] == 0
    assert at_0.json()["actual_percentage"] == 0

    disabled = api_client.put(
        f"/api/environments/{env['id']}/flags/{flag['id']}",
        headers=admin_headers,
        json={
            "enabled": False,
            "default_value": {},
            "expected_version": configured.json()["version"],
            "rules": [],
        },
    )
    assert disabled.status_code == 200
    killed = api_client.post(
        "/api/simulator/bulk-evaluate",
        headers=admin_headers,
        json={**payload, "rollout_percentage": 100},
    )
    assert killed.status_code == 200
    assert killed.json()["enabled"] == 0


def test_archived_flag_delete_is_revisioned(api_client, admin_headers):
    env = api_client.post(
        "/api/environments", headers=admin_headers, json={"name": "delete-env"}
    ).json()
    flag = api_client.post(
        "/api/flags", headers=admin_headers, json={"key": "retired", "name": "Retired"}
    ).json()
    archived = api_client.post(f"/api/flags/{flag['id']}/archive", headers=admin_headers)
    assert archived.status_code == 200
    before_delete = api_client.get(f"/api/environments/{env['id']}", headers=admin_headers).json()[
        "config_version"
    ]
    deleted = api_client.delete(f"/api/flags/{flag['id']}", headers=admin_headers)
    assert deleted.status_code == 204
    latest = api_client.get(
        f"/api/environments/{env['id']}/revisions", headers=admin_headers
    ).json()[0]
    assert latest["version"] == before_delete + 1
    snapshot = api_client.get(f"/api/revisions/{latest['id']}", headers=admin_headers).json()[
        "snapshot"
    ]
    assert "retired" not in snapshot


def test_revision_rollback_adds_monotonic_version_and_audit(api_client, admin_headers):
    env = api_client.post(
        "/api/environments", headers=admin_headers, json={"name": "history"}
    ).json()
    flag = api_client.post(
        "/api/flags", headers=admin_headers, json={"key": "banner", "name": "Banner"}
    ).json()
    env_id, flag_id = env["id"], flag["id"]
    version = api_client.get(f"/api/environments/{env_id}", headers=admin_headers).json()[
        "config_version"
    ]
    update = api_client.put(
        f"/api/environments/{env_id}/flags/{flag_id}",
        headers=admin_headers,
        json={"enabled": True, "default_value": True, "expected_version": version, "rules": []},
    )
    assert update.status_code == 200
    assert update.json()["version"] == version + 1
    revision = api_client.get(
        f"/api/environments/{env_id}/revisions", headers=admin_headers
    ).json()[0]
    update2 = api_client.put(
        f"/api/environments/{env_id}/flags/{flag_id}",
        headers=admin_headers,
        json={
            "enabled": False,
            "default_value": False,
            "expected_version": version + 1,
            "rules": [],
        },
    )
    assert update2.json()["version"] == version + 2
    rolled = api_client.post(
        f"/api/revisions/{revision['id']}/rollback",
        headers=admin_headers,
        json={"expected_version": version + 2},
    )
    assert rolled.status_code == 200
    assert rolled.json()["version"] == version + 3
    audit = api_client.get(
        "/api/audit", headers=admin_headers, params={"environment_id": env_id}
    ).json()
    assert any(item["action"] == "configuration.rollback" for item in audit)
