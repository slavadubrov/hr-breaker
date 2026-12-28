"""Keep traceback locations while omitting provider payloads and credentials."""


class InputError(ValueError):
    """Validation failure whose message contains no submitted values."""


def redacted_exception(error: Exception) -> RuntimeError:
    return RuntimeError(type(error).__name__).with_traceback(error.__traceback__)
