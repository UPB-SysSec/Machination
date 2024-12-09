from __future__ import annotations

from typing import Iterable, Sequence, TypeVar

T = TypeVar("T")
U = TypeVar("U")


def zip_right(a: Sequence[T], b: Sequence[U]) -> Iterable[tuple[T | None, U]]:
    """Zip the given sequences, where the second sequence may be longer than the first."""
    if len(a) > len(b):
        raise ValueError

    a_iter = iter(a)
    for b_item in b:
        yield next(a_iter, None), b_item
