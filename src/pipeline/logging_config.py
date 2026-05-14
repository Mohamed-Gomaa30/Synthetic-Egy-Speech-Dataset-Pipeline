import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + f"{datetime.now(timezone.utc).microsecond // 1000:03d}Z",
            "stage": getattr(record, "stage", None),
            "event": getattr(record, "event", record.getMessage()),
            "level": record.levelname,
            "message": record.getMessage(),
        }
        details = getattr(record, "details", None)
        if details:
            entry["details"] = details

        return json.dumps(entry, ensure_ascii=False)


def setup_logging(log_dir: str, overwrite: bool = True) -> logging.Logger:
    logger = logging.getLogger("pipeline")
    logger.setLevel(logging.DEBUG)

    logger.handlers.clear()

    formatter = JsonFormatter()

    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    try:
        log_path = Path(log_dir)
        log_path.mkdir(parents=True, exist_ok=True)
        log_file = log_path / "pipeline.log"
        mode = "w" if overwrite else "a"
        file_handler = logging.FileHandler(str(log_file), mode=mode, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError:
        logger.warning(
            "Log directory %s is not writable — falling back to console-only logging",
            log_dir,
            extra={"stage": None, "event": "logging_fallback"},
        )

    return logger
