"""Safe, deterministic local feature evaluation used by server and SDK."""

import math
from collections.abc import Mapping
from typing import Any

from featureflow_sdk.hashing import calculate_bucket

MAX_RULES = 100
MAX_CONDITIONS = 20
OPERATORS = {
    "EQUALS",
    "NOT_EQUALS",
    "IN",
    "NOT_IN",
    "CONTAINS",
    "GREATER_THAN",
    "GREATER_THAN_OR_EQUAL",
    "LESS_THAN",
    "LESS_THAN_OR_EQUAL",
    "EXISTS",
    "NOT_EXISTS",
}


def condition_matches(condition: Mapping[str, Any], context: Mapping[str, Any]) -> bool:
    attribute = condition.get("attribute")
    operator = condition.get("operator")
    if not isinstance(attribute, str) or operator not in OPERATORS:
        return False
    present = attribute in context and context[attribute] is not None
    if operator == "EXISTS":
        return present
    if operator == "NOT_EXISTS":
        return not present
    if not present:
        return False
    actual = context[attribute]
    expected = condition.get("value")
    if operator == "EQUALS":
        return type(actual) is type(expected) and actual == expected
    if operator == "NOT_EQUALS":
        return type(actual) is type(expected) and actual != expected
    if operator in {"IN", "NOT_IN"}:
        if not isinstance(expected, list):
            return False
        if not any(type(actual) is type(item) for item in expected):
            return False
        contained = any(type(actual) is type(item) and actual == item for item in expected)
        return contained if operator == "IN" else not contained
    if operator == "CONTAINS":
        if isinstance(actual, str) and isinstance(expected, str):
            return expected in actual
        if isinstance(actual, list | tuple | set):
            return any(type(expected) is type(item) and expected == item for item in actual)
        return False
    if isinstance(actual, bool) or isinstance(expected, bool):
        return False
    numeric = isinstance(actual, int | float) and not isinstance(actual, bool)
    expected_numeric = isinstance(expected, int | float) and not isinstance(expected, bool)
    same_type = isinstance(actual, str) and isinstance(expected, str)
    if not (numeric and expected_numeric) and not same_type:
        return False
    try:
        return {
            "GREATER_THAN": actual > expected,
            "GREATER_THAN_OR_EQUAL": actual >= expected,
            "LESS_THAN": actual < expected,
            "LESS_THAN_OR_EQUAL": actual <= expected,
        }[operator]
    except (TypeError, KeyError):
        return False


def evaluate_flag(
    *,
    flag_key: str,
    flag: Mapping[str, Any] | None,
    context: Mapping[str, Any] | None,
    default: Any,
    salt: str,
) -> dict[str, Any]:
    """Evaluate one wire-format flag and return value plus a human-readable trace."""
    safe_context: Mapping[str, Any] = context if isinstance(context, Mapping) else {}
    if flag is None:
        return _result(default, "default", "Flag is absent from the local configuration.")
    if not isinstance(flag.get("enabled"), bool):
        return _result(default, "invalid_configuration", "Flag enabled state is malformed.")
    if not flag.get("enabled", False):
        return _result(_off_value(flag, default), "disabled", "The environment kill switch is off.")
    rules = flag.get("rules", [])
    if not isinstance(rules, list) or len(rules) > MAX_RULES:
        return _result(
            default, "invalid_configuration", "Rule list is malformed or exceeds its limit."
        )
    base_percentage = flag.get("rollout_percentage")
    if not _valid_percentage(base_percentage):
        return _result(default, "invalid_configuration", "Base rollout percentage is malformed.")
    valid_rules = (rule for rule in rules if isinstance(rule, Mapping))
    ordered_rules = sorted(
        valid_rules,
        key=lambda item: (
            item.get("priority") if isinstance(item.get("priority"), int) else 0,
            str(item.get("id", "")),
        ),
    )
    for index, rule in enumerate(ordered_rules):
        rule_priority = rule.get("priority", index)
        if not isinstance(rule_priority, int) or isinstance(rule_priority, bool):
            rule_priority = index
        if not rule.get("enabled", True):
            continue
        conditions = rule.get("conditions", [])
        if not isinstance(conditions, list) or len(conditions) > MAX_CONDITIONS:
            continue
        if not all(
            isinstance(item, Mapping) and condition_matches(item, safe_context)
            for item in conditions
        ):
            continue
        percentage = rule.get("rollout_percentage")
        if not _valid_percentage(percentage):
            return _result(
                _off_value(flag, default),
                "invalid_configuration",
                "Matching rule rollout percentage is malformed.",
            )
        bucket = None
        if percentage is not None:
            bucket = calculate_bucket(
                salt,
                flag_key,
                safe_context.get(
                    rule.get("stickiness_attribute") or flag.get("stickiness_attribute", "user_id")
                ),
            )
            if bucket is None:
                return _result(
                    _off_value(flag, default),
                    "missing_stickiness",
                    "Matching rule requires a stable identity; safe off value returned.",
                    rule=rule,
                    priority=rule_priority,
                    threshold=float(percentage) * 100,
                )
            if bucket >= float(percentage) * 100:
                return _result(
                    _off_value(flag, default),
                    "rollout_miss",
                    f"Bucket {bucket} is outside the {percentage}% rollout.",
                    rule=rule,
                    priority=rule_priority,
                    bucket=bucket,
                    threshold=float(percentage) * 100,
                )
        return _result(
            rule.get("result_value", flag.get("default_value", default)),
            "rule_match",
            f"Matched rule '{rule.get('name', 'unnamed')}'.",
            rule=rule,
            priority=rule_priority,
            bucket=bucket,
            threshold=float(percentage) * 100 if percentage is not None else None,
        )
    percentage = base_percentage
    if percentage is not None:
        bucket = calculate_bucket(
            salt,
            flag_key,
            safe_context.get(flag.get("stickiness_attribute", "user_id")),
        )
        if bucket is None:
            return _result(
                _off_value(flag, default), "missing_stickiness", "Stable identity is missing."
            )
        if bucket >= float(percentage) * 100:
            return _result(
                _off_value(flag, default),
                "rollout_miss",
                f"Bucket {bucket} is outside the {percentage}% rollout.",
                bucket=bucket,
                threshold=float(percentage) * 100,
            )
        return _result(
            flag.get("default_value", default),
            "rollout_match",
            "Included by percentage rollout.",
            bucket=bucket,
            threshold=float(percentage) * 100,
        )
    return _result(
        flag.get("default_value", default), "default_value", "No targeting rule matched."
    )


def _off_value(flag: Mapping[str, Any], fallback: Any) -> Any:
    return False if flag.get("type", "BOOLEAN") == "BOOLEAN" else fallback


def _valid_percentage(value: Any) -> bool:
    return value is None or (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and math.isfinite(value)
        and 0 <= value <= 100
    )


def _result(value: Any, reason: str, explanation: str, **details: Any) -> dict[str, Any]:
    return {"value": value, "reason": reason, "explanation": explanation, **details}
