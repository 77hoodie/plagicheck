"""Algoritmo puro: normalização, trigramas e Jaccard."""
import re
import unicodedata
from itertools import combinations


def shingles(text, n=3):
    words = re.findall(r'[^\W_]+', unicodedata.normalize('NFKC', text).casefold())
    if not words:
        return set()
    if len(words) < n:
        return {tuple(words)}
    return {tuple(words[i:i+n]) for i in range(len(words)-n+1)}


def jaccard(a, b):
    common = len(a & b)
    total = len(a) + len(b) - common
    return round(100 * common / total, 4) if total else 0.0


def blocks(count, size=59):
    pairs = list(combinations(range(count), 2))
    return [pairs[i:i+size] for i in range(0, len(pairs), size)]


def calculate(documents, pairs, factor=1):
    """Um processo calcula um lote. Factor >1 é exclusivamente teste de carga."""
    sets = {i: shingles(documents[i]['text']) for i in {p for pair in pairs for p in pair}}
    result = []
    for a, b in pairs:
        for _ in range(factor):
            score = jaccard(sets[a], sets[b])
        result.append({'a': documents[a]['name'], 'b': documents[b]['name'], 'similarity': score})
    return result
