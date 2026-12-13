"""Fonctions de rang reprises du script historique build_cdp_upstream_2023_r2.py."""
import itertools
import math
from collections import Counter


SCORES = {grade: i for i, grade in enumerate(("D-", "D", "C-", "C", "B-", "B", "A-", "A"), 1)}


def ranks(values):
    out = [0.0] * len(values)
    sorted_indexes = sorted(range(len(values)), key=values.__getitem__)
    start = 0
    for _, group in itertools.groupby(sorted_indexes, values.__getitem__):
        tied = list(group)
        rank = start + (len(tied) + 1) / 2
        for index in tied:
            out[index] = rank
        start += len(tied)
    return out


def centered_doubled_ranks(values):
    return [int(2 * rank - len(values) - 1) for rank in ranks(values)]


def spearman(x, y):
    x, y = centered_doubled_ranks(x), centered_doubled_ranks(y)
    denominator = math.sqrt(sum(v * v for v in x) * sum(v * v for v in y))
    return sum(a * b for a, b in zip(x, y)) / denominator if denominator else None


def exact_p(x, y):
    x, y = centered_doubled_ranks(x), centered_doubled_ranks(y)
    observed = sum(a * b for a, b in zip(x, y))
    groups = sorted(Counter(x).items(), key=lambda item: item[1])
    baseline = groups[-1][0]

    def assign(left, assignments):
        if not assignments:
            yield 0
            return
        (rank, count), *tail = assignments
        for selection in itertools.combinations(left, count):
            contribution = (rank - baseline) * sum(y[i] for i in selection)
            rest = tuple(i for i in left if i not in selection)
            for value in assign(rest, tail):
                yield contribution + value

    negative, two_sided, n = 0, 0, 0
    for permuted in assign(tuple(range(len(x))), groups[:-1]):
        negative += permuted <= observed
        two_sided += abs(permuted) >= abs(observed)
        n += 1
    assert n == math.factorial(len(x)) // math.prod(math.factorial(k) for _, k in groups)
    return {"one_sided_p_negative": negative / n, "two_sided_p": two_sided / n,
            "unique_permutations": n}
