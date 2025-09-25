import json
import os
from functools import lru_cache
from typing import Dict, List, Tuple


CONFIG_FILENAME = "metrics_config.json"


@lru_cache(maxsize=1)
def load_metrics_config() -> Dict:
    """Load metrics configuration from metrics_config.json at project root."""
    config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), CONFIG_FILENAME)
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_all_metric_keys() -> List[Tuple[str, str]]:
    """Return list of (metric_type, metric_name) pairs from config."""
    config = load_metrics_config()
    results: List[Tuple[str, str]] = []
    for metric_type, metric_map in config.get("metric_types", {}).items():
        for metric_name in metric_map.keys():
            results.append((metric_type, metric_name))
    return results


def get_metric_display_name(metric_type: str, metric_name: str) -> str:
    config = load_metrics_config()
    return (
        config
        .get("metric_types", {})
        .get(metric_type, {})
        .get(metric_name, {})
        .get("display_name", metric_name)
    )


def get_metric_unit(metric_type: str, metric_name: str) -> str:
    config = load_metrics_config()
    return (
        config
        .get("metric_types", {})
        .get(metric_type, {})
        .get(metric_name, {})
        .get("unit", "")
    )


def get_metric_expected_dtype(metric_type: str, metric_name: str) -> str:
    config = load_metrics_config()
    return (
        config
        .get("metric_types", {})
        .get(metric_type, {})
        .get(metric_name, {})
        .get("expected_dtype", "number")
    )


def get_metric_sheet(metric_type: str, metric_name: str) -> str:
    """Get the expected sheet name for a metric."""
    config = load_metrics_config()
    return (
        config
        .get("metric_types", {})
        .get(metric_type, {})
        .get(metric_name, {})
        .get("sheet", "")
    )


def get_metrics_by_sheet() -> Dict[str, List[Tuple[str, str]]]:
    """Return metrics grouped by sheet name."""
    config = load_metrics_config()
    sheet_metrics = {}
    
    for metric_type, metric_map in config.get("metric_types", {}).items():
        for metric_name, metric_info in metric_map.items():
            sheet = metric_info.get("sheet", "")
            if sheet not in sheet_metrics:
                sheet_metrics[sheet] = []
            sheet_metrics[sheet].append((metric_type, metric_name))
    
    return sheet_metrics


def get_metrics_for_sheet(sheet_name: str) -> List[Tuple[str, str]]:
    """Get all metrics that belong to a specific sheet."""
    sheet_metrics = get_metrics_by_sheet()
    return sheet_metrics.get(sheet_name, [])


