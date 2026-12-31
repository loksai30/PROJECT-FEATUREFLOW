from featureflow_sdk.evaluator import condition_matches, evaluate_flag
from featureflow_sdk.hashing import calculate_bucket


def test_hashing_is_stable_and_rollout_cohorts_are_nested():
    bucket = calculate_bucket("salt", "checkout", "customer-7")
    assert bucket == calculate_bucket("salt", "checkout", "customer-7")
    assert bucket is not None
    assert (bucket < 1000) <= (bucket < 2500) <= (bucket < 5000)
    assert calculate_bucket("salt", "search", "customer-7") != bucket
    assert calculate_bucket("other-env", "checkout", "customer-7") != bucket


def test_full_cohort_membership_is_nested_for_fixed_salt():
    identities = [f"customer-{index}" for index in range(2_000)]
    cohorts = {
        percentage: {
            identity
            for identity in identities
            if calculate_bucket("production-salt", "checkout", identity) < percentage * 100
        }
        for percentage in (10, 25, 50)
    }
    assert cohorts[10] <= cohorts[25] <= cohorts[50]


def test_hash_requires_stable_identity():
    assert calculate_bucket("salt", "flag", None) is None
    assert calculate_bucket("salt", "flag", "") is None
    assert calculate_bucket("salt", "flag", {"id": 1}) is None


def test_conditions_cover_operators_and_missing_context():
    context = {"plan": "premium", "age": 20, "country": "IN", "labels": ["beta", "staff"]}
    cases = [
        ({"attribute": "plan", "operator": "EQUALS", "value": "premium"}, True),
        ({"attribute": "plan", "operator": "NOT_EQUALS", "value": "free"}, True),
        ({"attribute": "plan", "operator": "NOT_EQUALS", "value": 7}, False),
        ({"attribute": "country", "operator": "IN", "value": ["IN", "US"]}, True),
        ({"attribute": "country", "operator": "NOT_IN", "value": ["CA"]}, True),
        ({"attribute": "country", "operator": "NOT_IN", "value": [7]}, False),
        ({"attribute": "labels", "operator": "CONTAINS", "value": "staff"}, True),
        ({"attribute": "age", "operator": "GREATER_THAN", "value": 19}, True),
        ({"attribute": "age", "operator": "GREATER_THAN_OR_EQUAL", "value": 20}, True),
        ({"attribute": "age", "operator": "LESS_THAN", "value": 21}, True),
        ({"attribute": "age", "operator": "LESS_THAN_OR_EQUAL", "value": 20}, True),
        ({"attribute": "age", "operator": "EXISTS"}, True),
        ({"attribute": "missing", "operator": "NOT_EXISTS"}, True),
        ({"attribute": "missing", "operator": "EQUALS", "value": None}, False),
        ({"attribute": "age", "operator": "EQUALS", "value": True}, False),
    ]
    assert [condition_matches(condition, context) for condition, _ in cases] == [
        expected for _, expected in cases
    ]


def test_rule_priority_and_and_semantics():
    flag = {
        "type": "BOOLEAN",
        "enabled": True,
        "default_value": False,
        "rules": [
            {
                "name": "lower",
                "priority": 2,
                "enabled": True,
                "conditions": [],
                "result_value": False,
            },
            {
                "name": "premium-India",
                "priority": 1,
                "enabled": True,
                "conditions": [
                    {"attribute": "plan", "operator": "EQUALS", "value": "premium"},
                    {"attribute": "country", "operator": "EQUALS", "value": "IN"},
                ],
                "result_value": True,
            },
        ],
    }
    hit = evaluate_flag(
        flag_key="flag",
        flag=flag,
        context={"plan": "premium", "country": "IN"},
        default=False,
        salt="stable",
    )
    miss = evaluate_flag(
        flag_key="flag", flag=flag, context={"plan": "premium"}, default=False, salt="stable"
    )
    assert hit["value"] is True and hit["rule"]["name"] == "premium-India"
    assert miss["value"] is False and miss["rule"]["name"] == "lower"


def test_rollout_boundaries_kill_switch_and_missing_user():
    flag = {"type": "BOOLEAN", "enabled": True, "default_value": True, "rollout_percentage": 100}
    assert (
        evaluate_flag(flag_key="x", flag=flag, context={"user_id": "u"}, default=False, salt="s")[
            "value"
        ]
        is True
    )
    flag["rollout_percentage"] = 0
    assert (
        evaluate_flag(flag_key="x", flag=flag, context={"user_id": "u"}, default=False, salt="s")[
            "value"
        ]
        is False
    )
    flag["rollout_percentage"] = 100
    assert (
        evaluate_flag(flag_key="x", flag=flag, context={}, default=False, salt="s")["reason"]
        == "missing_stickiness"
    )
    flag["enabled"] = False
    assert (
        evaluate_flag(flag_key="x", flag=flag, context={"user_id": "u"}, default=True, salt="s")[
            "value"
        ]
        is False
    )


def test_invalid_rollout_configuration_fails_safely():
    flag = {
        "type": "BOOLEAN",
        "enabled": True,
        "default_value": True,
        "rollout_percentage": float("nan"),
    }
    result = evaluate_flag(
        flag_key="x", flag=flag, context={"user_id": "u"}, default=False, salt="salt"
    )
    assert result["reason"] == "invalid_configuration"
    assert result["value"] is False


def test_json_flag_uses_configured_result():
    flag = {
        "type": "JSON",
        "enabled": True,
        "default_value": {"color": "blue"},
        "rules": [
            {
                "name": "premium",
                "priority": 0,
                "enabled": True,
                "conditions": [{"attribute": "plan", "operator": "EQUALS", "value": "premium"}],
                "result_value": {"color": "gold"},
            }
        ],
    }
    result = evaluate_flag(
        flag_key="checkout", flag=flag, context={"plan": "premium"}, default={}, salt="salt"
    )
    assert result["value"] == {"color": "gold"}
