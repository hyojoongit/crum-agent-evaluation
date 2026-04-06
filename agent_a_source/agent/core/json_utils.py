"""JSON serialization utilities with numpy array handling"""

import json
import numpy as np
from pathlib import Path


def convert_to_serializable(obj):
    """
    Convert numpy arrays and other non-serializable types to JSON-compatible formats.

    Handles:
    - numpy.ndarray → list
    - numpy numeric types (int64, float64, etc.) → Python primitives
    - Nested dicts and lists recursively
    - Path objects → str

    Args:
        obj: Object to convert

    Returns:
        JSON-serializable object
    """
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, (np.int64, np.int32, np.int16, np.int8)):
        return int(obj)
    elif isinstance(obj, (np.float64, np.float32, np.float16)):
        return float(obj)
    elif isinstance(obj, np.bool_):
        return bool(obj)
    elif isinstance(obj, dict):
        return {k: convert_to_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [convert_to_serializable(item) for item in obj]
    elif isinstance(obj, Path):
        return str(obj)
    return obj


def save_json(data, file_path, **kwargs):
    """
    Save data to JSON file with automatic numpy conversion.

    Args:
        data: Data to save
        file_path: Path to JSON file
        **kwargs: Additional arguments for json.dump (indent, ensure_ascii, etc.)
    """
    # Convert numpy arrays
    serializable_data = convert_to_serializable(data)

    # Default kwargs
    if 'indent' not in kwargs:
        kwargs['indent'] = 2
    if 'ensure_ascii' not in kwargs:
        kwargs['ensure_ascii'] = False

    # Save to file
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(serializable_data, f, **kwargs)


def load_json(file_path):
    """
    Load data from JSON file.

    Args:
        file_path: Path to JSON file

    Returns:
        Loaded data
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)
