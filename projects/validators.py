
from django.core.exceptions import ValidationError
from datetime import date



REQUIRED_LABEL_KEYS = {
    "project",
    "objective",
    "risk",
    "control",
    "control_test",
    "issue",
    "action",
}


def validate_labels(labels):
    """
    Validate custom terminology labels for a ProjectType.
    """

    if not isinstance(labels, dict):
        raise ValidationError(
            {"labels": "Labels must be a JSON object."}
        )

    missing_keys = REQUIRED_LABEL_KEYS - set(labels.keys())

    if missing_keys:
        raise ValidationError(
            {
                "labels": (
                    "Missing required label keys: "
                    + ", ".join(sorted(missing_keys))
                )
            }
        )

    for key, value in labels.items():
        if not isinstance(value, str) or not value.strip():
            raise ValidationError(
                {
                    "labels": (
                        f"Label '{key}' must have a non-empty string value."
                    )
                }
            )


DEFAULT_RATING_SCALE = [
    {
        "key": "low",
        "label": "Low",
        "color_class": "success",
        "min_score": 1,
        "max_score": 4,
    },
    {
        "key": "medium",
        "label": "Medium",
        "color_class": "info",
        "min_score": 5,
        "max_score": 9,
    },
    {
        "key": "high",
        "label": "High",
        "color_class": "warning",
        "min_score": 10,
        "max_score": 14,
    },
    {
        "key": "critical",
        "label": "Critical",
        "color_class": "danger",
        "min_score": 15,
        "max_score": 25,
    },
]

DEFAULT_LABELS = {
    "project": "Project",
    "objective": "Objective",
    "risk": "Risk",
    "control": "Control",
    "control_test": "Control Test",
    "issue": "Issue",
    "action": "Action",
}

DEFAULT_ROUNDS = [
    {
        "key": "round_1",
        "name": "Initial Testing",
    },
]


def get_default_labels():
    return DEFAULT_LABELS.copy()


def get_default_rating_scale():
    from copy import deepcopy
    return deepcopy(DEFAULT_RATING_SCALE)


def get_default_rounds():
    from copy import deepcopy
    return deepcopy(DEFAULT_ROUNDS)


def validate_rating_scale(rating_scale):
    """
    Validate the configurable rating scale.

    Rating keys and score ranges are fixed.
    Display labels and color classes are configurable.
    """

    if not isinstance(rating_scale, list):
        raise ValidationError(
            {"rating_scale": "Rating scale must be a list."}
        )

    if len(rating_scale) != 4:
        raise ValidationError(
            {"rating_scale": "Exactly four rating levels are required."}
        )

    for expected, actual in zip(DEFAULT_RATING_SCALE, rating_scale):

        if not isinstance(actual, dict):
            raise ValidationError(
                {"rating_scale": "Each rating level must be an object."}
            )

        for score_field in ("min_score", "max_score"):
            score = actual.get(score_field)

            if isinstance(score, bool) or not isinstance(score, int):
                raise ValidationError(
                    {
                        "rating_scale": (
                            f"'{score_field}' must be an integer "
                            f"for '{expected['key']}'."
                        )
                    }
                )

        if actual.get("key") != expected["key"]:
            raise ValidationError(
                {
                    "rating_scale": (
                        f"Expected rating key '{expected['key']}'."
                    )
                }
            )

        if actual.get("min_score") != expected["min_score"]:
            raise ValidationError(
                {
                    "rating_scale": (
                        f"Invalid minimum score for '{expected['key']}'."
                    )
                }
            )

        if actual.get("max_score") != expected["max_score"]:
            raise ValidationError(
                {
                    "rating_scale": (
                        f"Invalid maximum score for '{expected['key']}'."
                    )
                }
            )

        for field in ("label", "color_class"):
            value = actual.get(field)

            if not isinstance(value, str) or not value.strip():
                raise ValidationError(
                    {
                        "rating_scale": (
                            f"'{field}' must be a non-empty string "
                            f"for '{expected['key']}'."
                        )
                    }
                )


def validate_rounds(rounds):
    """
    Validate ProjectType testing rounds.

    Between one and four rounds are allowed.
    Round keys are fixed and names are configurable.
    """

    if not isinstance(rounds, list):
        raise ValidationError(
            {"rounds": "Testing rounds must be a list."}
        )

    if not 1 <= len(rounds) <= 4:
        raise ValidationError(
            {"rounds": "Between one and four testing rounds are required."}
        )

    seen_names = set()

    for index, actual in enumerate(rounds, start=1):

        if not isinstance(actual, dict):
            raise ValidationError(
                {"rounds": "Each testing round must be an object."}
            )

        expected_key = f"round_{index}"

        if actual.get("key") != expected_key:
            raise ValidationError(
                {
                    "rounds": (
                        f"Expected round key '{expected_key}'."
                    )
                }
            )

        name = actual.get("name")

        if not isinstance(name, str) or not name.strip():
            raise ValidationError(
                {
                    "rounds": (
                        f"Round '{expected_key}' must have a non-empty name."
                    )
                }
            )

        normalized_name = name.strip().casefold()

        if normalized_name in seen_names:
            raise ValidationError(
                {"rounds": "Testing round names must be unique."}
            )

        seen_names.add(normalized_name)

CUSTOM_FIELD_TYPES = {"text", "number", "date", "choice"}


def validate_custom_fields(custom_fields):
    """
    Validate ProjectType custom field definitions.

    A ProjectType can have zero to five custom fields.
    """

    if not isinstance(custom_fields, list):
        raise ValidationError(
            {"custom_fields": "Custom fields must be a list."}
        )

    if len(custom_fields) > 5:
        raise ValidationError(
            {"custom_fields": "A maximum of five custom fields is allowed."}
        )

    seen_names = set()

    for field in custom_fields:

        if not isinstance(field, dict):
            raise ValidationError(
                {"custom_fields": "Each custom field must be an object."}
            )

        name = field.get("name")

        if not isinstance(name, str) or not name.strip():
            raise ValidationError(
                {"custom_fields": "Each field must have a non-empty name."}
            )

        normalized_name = name.strip().casefold()

        if normalized_name in seen_names:
            raise ValidationError(
                {"custom_fields": "Custom field names must be unique."}
            )

        seen_names.add(normalized_name)

        label = field.get("label")

        if not isinstance(label, str) or not label.strip():
            raise ValidationError(
                {"custom_fields": f"Field '{name}' must have a non-empty label."}
            )

        field_type = field.get("type")

        if not isinstance(field_type, str) or field_type not in CUSTOM_FIELD_TYPES:
            raise ValidationError(
                {"custom_fields": f"Unsupported field type for '{name}'."}
            )

        required = field.get("required")

        if not isinstance(required, bool):
            raise ValidationError(
                {"custom_fields": f"'required' must be a Boolean for '{name}'."}
            )

        display_order = field.get("display_order")

        if (
            isinstance(display_order, bool)
            or not isinstance(display_order, int)
            or display_order < 1
        ):
            raise ValidationError(
                {"custom_fields": f"'display_order' must be a positive integer for '{name}'."}
            )

        validation_rules = field.get("validation_rules")

        if not isinstance(validation_rules, dict):
            raise ValidationError(
                {"custom_fields": f"'validation_rules' must be an object for '{name}'."}
            )

        default = field.get("default")

        if default is not None:

            if field_type == "text" and not isinstance(default, str):
                raise ValidationError(
                    {"custom_fields": f"Default for '{name}' must be text."}
                )

            if field_type == "number":
                if isinstance(default, bool) or not isinstance(default, (int, float)):
                    raise ValidationError(
                        {"custom_fields": f"Default for '{name}' must be a number."}
                    )

            if field_type == "date":
                if not isinstance(default, str):
                    raise ValidationError(
                        {"custom_fields": f"Default for '{name}' must be an ISO date string."}
                    )

                try:
                    date.fromisoformat(default)
                except ValueError:
                    raise ValidationError(
                        {"custom_fields": f"Default for '{name}' must be a valid ISO date."}
                    )

        if field_type == "choice":

            options = validation_rules.get("options")

            if not isinstance(options, list) or not options:
                raise ValidationError(
                    {"custom_fields": f"Choice field '{name}' requires at least one option."}
                )

            seen_options = set()

            for option in options:

                if not isinstance(option, str) or not option.strip():
                    raise ValidationError(
                        {"custom_fields": f"Options for '{name}' must be non-empty strings."}
                    )

                normalized_option = option.strip().casefold()

                if normalized_option in seen_options:
                    raise ValidationError(
                        {"custom_fields": f"Options for '{name}' must be unique."}
                    )

                seen_options.add(normalized_option)

            if default is not None and default not in options:
                raise ValidationError(
                    {"custom_fields": f"Default for '{name}' must be one of its options."}
                )

        elif "options" in validation_rules:
            raise ValidationError(
                {"custom_fields": f"Only choice fields can define options ('{name}')."}
            )