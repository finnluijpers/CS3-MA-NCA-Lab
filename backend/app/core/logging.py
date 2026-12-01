import logging
import re

_SENSITIVE = re.compile(
    r"""(?ix)
    (password|passwd|pwd|secret|token|authorization|api[_-]?key)   # key name
    (["'\s:=]+)                                                    # separator
    (bearer\s+)?([^\s,"'}\]]+)                                     # value
    """
)


def redact(text: str) -> str:
    return _SENSITIVE.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED]", text)


class RedactingFilter(logging.Filter):
    """Last line of defence: scrub secrets that slip into log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = ()
        return True


def configure_logging() -> None:
    root = logging.getLogger()
    if not root.handlers:
        logging.basicConfig(
            level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
        )
    for handler in root.handlers:
        if not any(isinstance(f, RedactingFilter) for f in handler.filters):
            handler.addFilter(RedactingFilter())
