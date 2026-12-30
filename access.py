"""UI capabilities. HTTP handlers must independently verify session and ownership."""


def capabilities(*, authenticated: bool):
    return {
        "version": 1,
        "localLibrary": True,
        "sync": authenticated is True,
        "shareLists": authenticated is True,
    }
