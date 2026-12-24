"""Runs pieces of a job. This exact file is executed on every phone.

It is sent to the browser as text and run inside Pyodide, so it can only use
the standard library and must never import the rest of wizlets.
"""

import base64
import json
import traceback


def _pack(value):
    if isinstance(value, (bytes, bytearray)):
        return {"__bytes__": base64.b64encode(bytes(value)).decode()}
    raise TypeError(
        f"wizlets can send JSON values and bytes between phones, not {type(value).__name__}"
    )


def _unpack(value):
    if len(value) == 1 and "__bytes__" in value:
        return base64.b64decode(value["__bytes__"])
    return value


def encode(value):
    return json.dumps(value, default=_pack, separators=(",", ":"))


def decode(text):
    return json.loads(text, object_hook=_unpack)


def load(source, name):
    """Turn the source of a packed function back into something callable."""
    namespace = {"__name__": "wizlets_job"}
    exec(compile(source, "<your function>", "exec"), namespace)
    return namespace[name]


def call(function, item_text):
    """Run one piece. Returns (worked, encoded result or traceback)."""
    try:
        return True, encode(function(decode(item_text)))
    except Exception:
        return False, traceback.format_exc()
