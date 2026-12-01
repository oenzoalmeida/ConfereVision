"""Deterministic group-aware split of a JSON image manifest."""
import argparse
import json
import random
from pathlib import Path


def split(entries, seed=42):
    groups = {}
    seen = set()
    for entry in entries:
        image, group = entry['file'], entry['group']
        if not isinstance(image, str) or not image or not isinstance(group, str) or not group or image in seen:
            raise ValueError('Invalid or duplicate image/group')
        seen.add(image)
        groups.setdefault(group, []).append(entry)
    if len(groups) < 3:
        raise ValueError('At least three independent groups required')
    keys = sorted(groups)
    random.Random(seed).shuffle(keys)
    n = len(keys)
    val = test = max(1, round(n * .15))
    partitions = {'train': keys[:n-val-test], 'validation': keys[n-val-test:n-test], 'test': keys[n-test:]}
    return {name: [e for k in ks for e in sorted(groups[k], key=lambda x: x['file'])] for name, ks in partitions.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    result = split(json.loads(args.manifest.read_text(encoding='utf-8')), args.seed)
    args.output.write_text(json.dumps({'seed': args.seed, 'partitions': result}, indent=2), encoding='utf-8')
