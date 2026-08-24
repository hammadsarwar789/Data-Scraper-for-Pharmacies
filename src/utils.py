import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict
from src.config import LOG_FILE

# Set up logger
logger = logging.getLogger("pharmacy_enrichment")
logger.setLevel(logging.INFO)

formatter = logging.Formatter(
    "[%(asctime)s] [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
file_handler.setFormatter(formatter)
file_handler.setLevel(logging.INFO)

console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)
console_handler.setLevel(logging.INFO)

if not logger.handlers:
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)


def normalize_postcode(postcode: Any) -> str:
    """Normalizes UK postcode (e.g. 'SW1A 1AA' -> 'SW1A1AA')."""
    if not postcode or str(postcode).lower() == "nan":
        return ""
    val = str(postcode).upper().strip()
    return "".join(val.split())


def clean_text(val: Any) -> str:
    """Cleans general text strings."""
    if not val or str(val).lower() == "nan":
        return ""
    return str(val).strip()


def sanitize_pharmacy_name(name: str) -> str:
    """Removes common corporate suffixes for matching purposes."""
    cleaned = re.sub(r"\b(ltd|limited|plc|llp|inc|co|gphc)\b", "", name, flags=re.IGNORECASE)
    cleaned = re.sub(r"[^\w\s]", " ", cleaned)
    return " ".join(cleaned.split()).strip()


def load_json_file(file_path: Path) -> Dict[str, Any]:
    """Safely loads a JSON cache or state file."""
    if not file_path.exists():
        return {}
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.warning(f"Failed to read JSON file {file_path}: {e}")
        return {}


def save_json_file(file_path: Path, data: Dict[str, Any]) -> None:
    """Safely and atomically writes a JSON file with temp write, flush, and atomic replace."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    temp_file = file_path.with_name(f"{file_path.name}.{os.getpid()}.tmp")
    try:
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)
            f.flush()
            os.fsync(f.fileno())
        temp_file.replace(file_path)
    except Exception as e:
        logger.error(f"Failed to write JSON file {file_path}: {e}")
        if temp_file.exists():
            try:
                temp_file.unlink()
            except Exception:
                pass
