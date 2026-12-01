import re
import unicodedata

MAX_LEN = 20  # AD sAMAccountName limit


def slugify(value: str) -> str:
    """'José Müller-Smith' -> 'josemullersmith' (ASCII letters only; may be empty)."""
    folded = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", folded.lower())


def base_username(first_name: str, last_name: str) -> str:
    """first.last, truncated to the AD limit. Raises ValueError if no ASCII letters remain."""
    first, last = slugify(first_name), slugify(last_name)
    if not first or not last:
        raise ValueError("name must contain letters that can be used in an account name")
    return f"{first}.{last}"[:MAX_LEN].rstrip(".")


def with_suffix(base: str, n: int) -> str:
    """n=1 -> base, n=2 -> base2, n=3 -> base3 ... always within the length limit."""
    if n <= 1:
        return base
    suffix = str(n)
    return base[: MAX_LEN - len(suffix)].rstrip(".") + suffix
