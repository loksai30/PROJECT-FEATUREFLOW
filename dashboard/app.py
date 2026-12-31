import json
from typing import Any

import httpx
import streamlit as st
from httpx import HTTPError

from dashboard.api_client import APIClient

st.set_page_config(page_title="FeatureFlow | Release control", layout="wide")
api = APIClient()


def call(method: str, path: str, **kwargs: Any) -> Any:
    try:
        return api.request(method, path, **kwargs)
    except HTTPError as exc:
        detail = exc.response.text if getattr(exc, "response", None) else str(exc)
        st.error(f"Control plane request failed: {detail}")
        return None


def env_list() -> list[dict[str, Any]]:
    return call("GET", "/api/environments") or []


def flags_list(archived: bool = False) -> list[dict[str, Any]]:
    return call("GET", "/api/flags", params={"include_archived": archived}) or []


st.title("FeatureFlow")
st.caption("Release features progressively. Control every user experience.")
with st.sidebar:
    st.header("Workspace")
    page = st.radio(
        "Navigation",
        [
            "Overview",
            "Feature flags",
            "Environments",
            "Configuration",
            "Simulator",
            "History & audit",
            "SDK settings",
            "Demo & integration",
        ],
        label_visibility="collapsed",
    )
    environments = env_list()
    selected_id = None
    if environments:
        selected_env = st.selectbox(
            "Environment", environments, format_func=lambda item: item["name"].title()
        )
        selected_id = selected_env["id"]
    else:
        selected_env = None
        st.info("No environment yet. Create one to begin.")
    st.caption(f"API: {api.display_url}")


if page == "Overview":
    st.subheader("Workspace overview")
    flags = flags_list(archived=True)
    active = [flag for flag in flags if not flag["archived"]]
    audit = call("GET", "/api/audit", params={"limit": 10}) or []
    env_rows = env_list()
    cards = st.columns(4)
    cards[0].metric("Feature flags", len(flags))
    cards[1].metric("Active flags", len(active))
    cards[2].metric("Archived flags", len(flags) - len(active))
    cards[3].metric("Environments", len(env_rows))
    left, right = st.columns(2)
    with left:
        st.markdown("#### Flags by environment")
        distribution = []
        for env in env_rows:
            configs = call("GET", f"/api/environments/{env['id']}/flags") or []
            distribution.append({"Environment": env["name"], "Configured flags": len(configs)})
        if distribution:
            maximum = max(row["Configured flags"] for row in distribution)
            for row in distribution:
                ratio = row["Configured flags"] / maximum if maximum else 0
                st.progress(
                    ratio,
                    text=f"{row['Environment']}: {row['Configured flags']} configured flags",
                )
        else:
            st.info("No configuration records yet.")
    with right:
        st.markdown("#### Recent control-plane activity")
        st.dataframe(
            [
                {
                    "Action": row["action"],
                    "Environment": row["environment_id"] or "—",
                    "Actor": row["actor"],
                    "When": row["created_at"],
                }
                for row in audit
            ],
            use_container_width=True,
            hide_index=True,
        )
    st.markdown("#### Current environments")
    st.dataframe(
        [
            {
                "Name": row["name"].title(),
                "Active": row["active"],
                "Version": row["config_version"],
                "Updated": row["updated_at"],
            }
            for row in env_rows
        ],
        use_container_width=True,
        hide_index=True,
    )

elif page == "Feature flags":
    st.subheader("Feature flags")
    with st.expander("Create a flag"):
        with st.form("create_flag"):
            key = st.text_input("Key", placeholder="new_checkout")
            name = st.text_input("Display name")
            description = st.text_area("Description")
            kind = st.selectbox("Type", ["BOOLEAN", "JSON"])
            owner = st.text_input("Owner / team")
            tags = st.text_input("Tags (comma-separated)")
            submitted = st.form_submit_button("Create flag")
            if submitted:
                body = {
                    "key": key,
                    "name": name,
                    "description": description,
                    "type": kind,
                    "owner": owner,
                    "tags": [tag.strip() for tag in tags.split(",") if tag.strip()],
                }
                if call("POST", "/api/flags", json=body):
                    st.success(
                        "Feature flag created with disabled configurations in each environment."
                    )
                    st.rerun()
    include_archived = st.checkbox("Include archived")
    flags = flags_list(include_archived)
    st.dataframe(
        [
            {
                "Key": item["key"],
                "Name": item["name"],
                "Type": item["type"],
                "Owner": item["owner"],
                "Tags": ", ".join(item["tags"]),
                "Archived": item["archived"],
            }
            for item in flags
        ],
        use_container_width=True,
        hide_index=True,
    )
    if flags:
        chosen = st.selectbox("Inspect flag", flags, format_func=lambda item: item["key"])
        with st.form("edit_flag"):
            edit_name = st.text_input("Name", value=chosen["name"])
            edit_description = st.text_area("Description", value=chosen["description"])
            edit_owner = st.text_input("Owner", value=chosen["owner"])
            edit_tags = st.text_input("Tags", value=", ".join(chosen["tags"]))
            save = st.form_submit_button("Save metadata")
            if save:
                result = call(
                    "PATCH",
                    f"/api/flags/{chosen['id']}",
                    json={
                        "name": edit_name,
                        "description": edit_description,
                        "owner": edit_owner,
                        "tags": [tag.strip() for tag in edit_tags.split(",") if tag.strip()],
                    },
                )
                if result:
                    st.success("Flag metadata saved.")
                    st.rerun()
        if not chosen["archived"]:
            archive_confirmed = st.checkbox(f"Confirm archiving {chosen['key']}.")
            if st.button(
                "Archive selected flag",
                type="secondary",
                disabled=not archive_confirmed,
            ):
                result = call("POST", f"/api/flags/{chosen['id']}/archive")
                if result:
                    st.success("Flag archived and disabled in every environment.")
                    st.rerun()
        else:
            confirmed = st.checkbox(
                f"Permanently delete archived flag {chosen['key']} and its history."
            )
            if st.button("Delete archived flag", disabled=not confirmed):
                deleted = call("DELETE", f"/api/flags/{chosen['id']}")
                if deleted is not None:
                    st.success("Flag deleted and environment revisions updated.")
                    st.rerun()

elif page == "Environments":
    st.subheader("Environments")
    with st.expander("Create environment"):
        with st.form("create_env"):
            env_name = st.text_input("Name", placeholder="qa")
            env_description = st.text_input("Description")
            if st.form_submit_button("Create"):
                if call(
                    "POST",
                    "/api/environments",
                    json={"name": env_name, "description": env_description},
                ):
                    st.success("Environment created.")
                    st.rerun()
    st.dataframe(
        [
            {
                "Name": item["name"].title(),
                "Description": item["description"],
                "Status": "Active" if item["active"] else "Inactive",
                "Config version": item["config_version"],
                "Updated": item["updated_at"],
            }
            for item in environments
        ],
        use_container_width=True,
        hide_index=True,
    )
    if selected_env:
        with st.expander(f"Clone {selected_env['name']} configuration"):
            clone_name = st.text_input("New environment name", key="clone_name")
            clone_description = st.text_input("Description", key="clone_desc")
            if st.button("Clone as independent configuration"):
                if call(
                    "POST",
                    f"/api/environments/{selected_id}/clone",
                    json={"name": clone_name, "description": clone_description},
                ):
                    st.success("Independent environment snapshot created.")
                    st.rerun()
        with st.expander(f"Edit {selected_env['name']}"):
            with st.form("edit_environment"):
                new_name = st.text_input("Environment name", value=selected_env["name"])
                new_description = st.text_area("Description", value=selected_env["description"])
                active = st.checkbox("Environment active", value=selected_env["active"])
                if st.form_submit_button("Save environment"):
                    updated = call(
                        "PATCH",
                        f"/api/environments/{selected_id}",
                        json={
                            "name": new_name,
                            "description": new_description,
                            "active": active,
                        },
                    )
                    if updated:
                        st.success("Environment metadata saved.")
                        st.rerun()
        if selected_env["name"] not in {"development", "staging", "production"}:
            confirm_environment_delete = st.checkbox(
                f"I understand deleting {selected_env['name']} removes its configuration history."
            )
            if st.button(
                "Delete selected environment",
                disabled=not confirm_environment_delete,
            ):
                deleted = call("DELETE", f"/api/environments/{selected_id}")
                if deleted is not None:
                    st.success("Environment deleted.")
                    st.rerun()
        st.caption(
            "Default development, staging, and production environments are protected from deletion."
        )

elif page == "Configuration":
    st.subheader("Environment configuration")
    if not selected_env:
        st.info("Create an environment first.")
    else:
        st.caption(
            f"{selected_env['name'].title()} · configuration version "
            f"{selected_env['config_version']}"
        )
        options = flags_list()
        if not options:
            st.info("Create a feature flag first.")
        else:
            chosen = st.selectbox(
                "Flag", options, format_func=lambda item: f"{item['key']} · {item['type']}"
            )
            config = call("GET", f"/api/environments/{selected_id}/flags/{chosen['id']}") or {}
            with st.form("edit_config"):
                enabled = st.toggle(
                    "Environment kill switch enabled", value=config.get("enabled", False)
                )
                use_rollout = st.checkbox(
                    "Limit enabled users by percentage",
                    value=config.get("rollout_percentage") is not None,
                )
                rollout = st.number_input(
                    "Base rollout percentage",
                    min_value=0.0,
                    max_value=100.0,
                    value=float(config.get("rollout_percentage") or 0.0),
                    step=1.0,
                )
                stickiness = st.text_input(
                    "Stickiness attribute", value=config.get("stickiness_attribute", "user_id")
                )
                default_text = st.text_area(
                    "Enabled/default JSON value",
                    value=json.dumps(config.get("default_value", False), indent=2),
                )
                rules_text = st.text_area(
                    "Ordered targeting rules (JSON array)",
                    value=json.dumps(config.get("rules", []), indent=2),
                    help=(
                        "Each rule has name, priority, enabled, conditions, optional "
                        "rollout_percentage and result_value."
                    ),
                )
                expected_version = int(selected_env["config_version"])
                save_config = st.form_submit_button("Save configuration")
                if save_config:
                    try:
                        default_value = json.loads(default_text)
                        rules = json.loads(rules_text)
                        if not isinstance(rules, list):
                            raise ValueError("Rules must be a JSON array.")
                    except (json.JSONDecodeError, ValueError) as exc:
                        st.error(str(exc))
                    else:
                        result = call(
                            "PUT",
                            f"/api/environments/{selected_id}/flags/{chosen['id']}",
                            json={
                                "enabled": enabled,
                                "default_value": default_value,
                                "rollout_percentage": rollout if use_rollout else None,
                                "stickiness_attribute": stickiness,
                                "expected_version": expected_version,
                                "rules": rules,
                            },
                        )
                        if result:
                            st.success(
                                f"Saved as configuration version {result['version']}. "
                                "SDK propagation follows polling."
                            )
                            st.rerun()
            st.warning(
                "The environment kill switch disables the feature regardless of rules. "
                "SDK changes propagate on its next successful poll."
            )

elif page == "Simulator":
    st.subheader("Rollout simulator")
    if not selected_env:
        st.info("Create an environment first.")
    else:
        options = flags_list()
        if options:
            chosen = st.selectbox("Flag to simulate", options, format_func=lambda item: item["key"])
            percentage = st.number_input(
                "Preview rollout percentage (optional)",
                min_value=0.0,
                max_value=100.0,
                value=10.0,
                step=1.0,
            )
            user_id = st.text_input("User ID", "user-123")
            attributes = st.text_area("Attributes JSON", value='{"plan":"premium","country":"IN"}')
            try:
                context = json.loads(attributes)
                if not isinstance(context, dict):
                    raise ValueError("Attributes must be a JSON object.")
            except (json.JSONDecodeError, ValueError) as exc:
                st.error(str(exc))
                context = None
            left, right = st.columns(2)
            if context is not None and left.button("Evaluate user"):
                details = call(
                    "POST",
                    "/api/simulator/evaluate",
                    json={
                        "environment_id": selected_id,
                        "flag_key": chosen["key"],
                        "context": {**context, "user_id": user_id},
                        "rollout_percentage": percentage,
                    },
                )
                if details:
                    st.metric("Evaluation", str(details["value"]))
                    st.json(details)
            count = right.number_input(
                "Bulk sample size", min_value=1, max_value=10_000, value=1000, step=100
            )
            if right.button("Simulate deterministic cohort") and context is not None:
                result = call(
                    "POST",
                    "/api/simulator/bulk-evaluate",
                    json={
                        "environment_id": selected_id,
                        "flag_key": chosen["key"],
                        "context": context,
                        "rollout_percentage": percentage,
                        "user_count": int(count),
                    },
                )
                if result:
                    cols = st.columns(5)
                    cols[0].metric("Users", result["total"])
                    enabled_label = "Enabled" if chosen["type"] == "BOOLEAN" else "Served values"
                    cols[1].metric(enabled_label, result["enabled"])
                    cols[2].metric("Actual", f"{result['actual_percentage']:.2f}%")
                    cols[3].metric("Expected", f"{result['expected_percentage'] or 0:.2f}%")
                    difference = result["difference_percentage"]
                    cols[4].metric(
                        "Difference",
                        f"{difference:+.2f}%" if difference is not None else "n/a",
                    )
                    st.dataframe(
                        result["evaluations"][:100], use_container_width=True, hide_index=True
                    )
                    st.caption("Simulation is a preview and does not change live configuration.")

elif page == "History & audit":
    st.subheader("Configuration history & audit")
    if selected_env:
        revisions = call("GET", f"/api/environments/{selected_id}/revisions") or []
        st.markdown("#### Revisions")
        st.dataframe(
            [
                {
                    "Version": item["version"],
                    "Description": item["description"],
                    "Actor": item["actor"],
                    "Created": item["created_at"],
                    "Revision": item["id"],
                }
                for item in revisions
            ],
            use_container_width=True,
            hide_index=True,
        )
        if revisions:
            revision = st.selectbox(
                "Revision to inspect or restore",
                revisions,
                format_func=lambda item: f"v{item['version']} · {item['description']}",
            )
            detail = call("GET", f"/api/revisions/{revision['id']}")
            if detail:
                st.json(detail["snapshot"])
            if st.button("Roll back to selected snapshot"):
                rolled = call(
                    "POST",
                    f"/api/revisions/{revision['id']}/rollback",
                    json={"expected_version": selected_env["config_version"]},
                )
                if rolled:
                    st.success(f"Rollback recorded as new version {rolled['version']}.")
                    st.rerun()
    events = (
        call("GET", "/api/audit", params={"environment_id": selected_id} if selected_id else {})
        or []
    )
    st.markdown("#### Audit events")
    st.dataframe(
        [
            {
                "Action": item["action"],
                "Flag": item["flag_id"] or "—",
                "Actor": item["actor"],
                "Timestamp": item["created_at"],
                "Version state": json.dumps(item["new_state"], default=str)[:200],
            }
            for item in events
        ],
        use_container_width=True,
        hide_index=True,
    )

elif page == "SDK settings":
    st.subheader("SDK keys and setup")
    st.code(
        "from featureflow_sdk import FeatureFlowClient\n\n"
        "with FeatureFlowClient(sdk_key='ENVIRONMENT_SDK_KEY', "
        "base_url='http://localhost:8000') as client:\n"
        "    enabled = client.is_enabled('new_checkout', {'user_id': 'user-123'})",
        language="python",
    )
    if selected_env:
        st.caption(
            f"Environment: {selected_env['name']} · config v{selected_env['config_version']}"
        )
        keys = call("GET", f"/api/environments/{selected_id}/sdk-keys") or []
        st.dataframe(
            [
                {"Name": item["name"], "Active": item["active"], "Created": item["created_at"]}
                for item in keys
            ],
            use_container_width=True,
            hide_index=True,
        )
        key_name = st.text_input("New key label", value="Server SDK")
        if st.button("Create and display SDK key", type="primary"):
            created = call(
                "POST", f"/api/environments/{selected_id}/sdk-keys", params={"name": key_name}
            )
            if created:
                st.success("Copy this key now; the raw value is not stored or shown again.")
                st.code(created["sdk_key"])
        for item in keys:
            if item["active"]:
                with st.expander(f"Manage {item['name']} · {item['id'][:8]}"):
                    rotate_confirmed = st.checkbox(
                        "I understand rotation revokes the existing SDK key.",
                        key=f"rotate-confirm-{item['id']}",
                    )
                    if st.button(
                        "Rotate key (old key revoked)",
                        key=f"rotate-{item['id']}",
                        disabled=not rotate_confirmed,
                    ):
                        replacement = call("POST", f"/api/sdk-keys/{item['id']}/rotate")
                        if replacement:
                            st.success("The previous key is revoked. Copy this key now.")
                            st.code(replacement["sdk_key"])
                    revoke_confirmed = st.checkbox(
                        "Confirm revocation (SDK clients will fall back after errors).",
                        key=f"revoke-confirm-{item['id']}",
                    )
                    if st.button(
                        "Revoke key",
                        key=f"revoke-{item['id']}",
                        disabled=not revoke_confirmed,
                    ):
                        if call("POST", f"/api/sdk-keys/{item['id']}/revoke"):
                            st.success("Key revoked.")
                            st.rerun()
        st.info(
            "SDK keys are server-side credentials. Polling is not push: connected clients "
            "update on their next successful refresh; offline clients use cached values only "
            "configured stale limit."
        )

elif page == "Demo & integration":
    st.subheader("Demo application")
    st.caption("The checkout service evaluates flags through the real local FeatureFlow SDK.")
    try:
        response = httpx.get(f"{api.demo_url}/demo/health", timeout=3)
        response.raise_for_status()
        health = response.json()
        version = health.get("sdk", {}).get("configuration_version", "unknown")
        if health.get("status") == "ok":
            st.success(f"Demo and SDK healthy · configuration v{version}")
        else:
            st.warning(f"Demo HTTP service reachable; SDK is degraded · configuration v{version}")
        st.json(health)
    except HTTPError as exc:
        st.warning(f"Demo is not reachable at {api.demo_url}: {exc}")
    st.markdown(f"[Open the demo application]({api.demo_url}/demo/checkout)")
    demo_user = st.text_input("Test user ID", "user-100")
    demo_plan = st.selectbox("Test plan", ["standard", "premium"])
    demo_country = st.selectbox("Test country", ["US", "IN", "GB"])
    try:
        params = {"user_id": demo_user, "plan": demo_plan, "country": demo_country}
        checkout_response = httpx.get(f"{api.demo_url}/demo/checkout", params=params, timeout=3)
        checkout_response.raise_for_status()
        features_response = httpx.get(f"{api.demo_url}/demo/features", params=params, timeout=3)
        features_response.raise_for_status()
        st.markdown("#### Live checkout response")
        st.json(checkout_response.json())
        st.markdown("#### Evaluations from local SDK")
        st.json(features_response.json())
    except HTTPError as exc:
        st.info(f"Start the demo service to try a live evaluation: {exc}")
