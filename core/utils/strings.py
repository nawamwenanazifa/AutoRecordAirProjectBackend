"""core/utils/strings.py — small string helpers reused across serializers."""


def slugify_code(value: str) -> str:
    return "".join(ch for ch in value.upper() if ch.isalnum())[:10]