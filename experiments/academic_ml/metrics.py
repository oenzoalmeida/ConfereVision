"""Independent detection-count metrics; no production dependencies."""

def scores(tp: int, fp: int, fn: int) -> dict:
    if any(type(n) is not int or n < 0 for n in (tp, fp, fn)):
        raise ValueError('Counts must be non-negative integers')
    return {'precision': tp / (tp + fp) if tp + fp else None,
            'recall': tp / (tp + fn) if tp + fn else None,
            'f1': 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None}
