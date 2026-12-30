import contextlib
import json
import os
import tempfile
from pathlib import Path


def serialize_json(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def write_json_atomic(output_file: str, data: object) -> None:
    dataset_json = serialize_json(data)
    output_path = Path(output_file)
    output_dir = output_path.resolve().parent
    prefix = f".{output_path.name}."
    fd, temp_file = tempfile.mkstemp(dir=output_dir, prefix=prefix, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as dataset_file:
            dataset_file.write(dataset_json)
            dataset_file.flush()
            os.fsync(dataset_file.fileno())
        Path(temp_file).replace(output_path)
    except BaseException:
        with contextlib.suppress(OSError):
            Path(temp_file).unlink()
        raise
