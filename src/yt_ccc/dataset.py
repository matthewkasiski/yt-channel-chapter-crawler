import contextlib
import json
import os
import tempfile


def write_json_atomic(output_file: str, data: object) -> None:
    dataset_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    output_dir = os.path.dirname(os.path.abspath(output_file))
    prefix = f".{os.path.basename(output_file)}."
    fd, temp_file = tempfile.mkstemp(dir=output_dir, prefix=prefix, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as dataset_file:
            dataset_file.write(dataset_json)
        os.replace(temp_file, output_file)
    except BaseException:
        with contextlib.suppress(OSError):
            os.remove(temp_file)
        raise
