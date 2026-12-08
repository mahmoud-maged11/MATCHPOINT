"""Explicit collection limits without artificial numeric ceilings."""

from itertools import count, islice


def validate_limit(value, name):
    if value is not None and (type(value) is not int or value <= 0):
        raise ValueError(f"{name} must be a positive integer or None")
    return value


def limit_reached(consumed, limit):
    return limit is not None and consumed >= limit


def below_limit(consumed, limit):
    return not limit_reached(consumed, limit)


def remaining_limit(limit, consumed):
    return None if limit is None else max(0, limit - consumed)


def limited_page_size(page_size, remaining):
    return page_size if remaining is None else min(page_size, remaining)


def page_numbers(limit, *, start=1):
    pages = count(start)
    return pages if limit is None else islice(pages, limit)
