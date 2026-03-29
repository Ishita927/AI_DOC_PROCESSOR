from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError


def normalize_value(v: Any) -> Any:
    if isinstance(v, str):
        return v.strip()
    if isinstance(v, dict):
        return {k: normalize_value(x) for k, x in v.items()}
    if isinstance(v, list):
        return [normalize_value(x) for x in v]
    return v


class ValidationService:
    def validate_and_normalize(
        self, data: dict[str, Any], json_schema: dict[str, Any]
    ) -> tuple[dict[str, Any], list[str]]:
        errors: list[str] = []
        try:
            Draft202012Validator(json_schema).validate(data)
        except ValidationError as e:  # pragma: no cover
            errors.append(str(e.message))

        normalized = normalize_value(data)
        if isinstance(normalized, dict) and errors:
            # still return normalized payload plus validation notes
            pass
        return normalized if isinstance(normalized, dict) else data, errors
