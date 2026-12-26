"""One-day meeting planner. Internal times are integer minutes."""
from collections import defaultdict
from dataclasses import dataclass
import re


def minute(value):
    value = value.strip().replace("：", ":")
    if not re.fullmatch(r"(?:[01]?\d|2[0-3]):[0-5]\d|24:00", value):
        raise ValueError(f"时间 {value!r} 无效，请使用 HH:MM。")
    hour, minutes = map(int, value.split(":"))
    return hour * 60 + minutes


def clock(value):
    return f"{value // 60:02d}:{value % 60:02d}"


def parse_people(raw):
    people = {}
    for number, line in enumerate(raw.removeprefix("\ufeff").splitlines(), 1):
        if not line.strip():
            continue
        name, sep, times = line.replace("｜", "|").partition("|")
        name = name.strip()
        if not name or not sep or name in people:
            raise ValueError(f"第 {number} 行需要唯一姓名和分隔符 |。")
        busy = []
        times = re.sub(r"\s*[-－–—−~～〜至到]\s*", "-", times.replace("：", ":"))
        for token in re.split(r"[,，、;；\s]+", times.strip()):
            if not token:
                continue
            start, dash, end = token.partition("-")
            if not dash:
                raise ValueError(f"第 {number} 行的忙碌时段缺少连字符 -。")
            try:
                a, b = minute(start), minute(end)
            except ValueError as exc:
                raise ValueError(f"第 {number} 行：{exc}") from exc
            if a >= b:
                raise ValueError(f"第 {number} 行的结束时间应晚于开始时间。")
            busy.append((a, b))
        if times.strip() and not busy:
            raise ValueError(f"第 {number} 行缺少有效时段。")
        people[name] = busy
    if not people:
        raise ValueError("请至少填写一位参与者。")
    return people


def free_gaps(busy, start, end):
    # The cursor is the furthest covered endpoint seen so far.
    cursor = start
    for a, b in sorted(busy):
        if b <= cursor:
            continue
        if a >= end:
            break
        if cursor < a:
            yield cursor, a
        cursor = max(cursor, b)
    if cursor < end:
        yield cursor, end


def longest_common_gap(people, start, end):
    """The complement of everyone's combined busy time, earliest on ties."""
    intervals = (pair for busy in people.values() for pair in busy)
    return max(free_gaps(intervals, start, end),
               key=lambda pair: pair[1] - pair[0], default=None)


@dataclass(frozen=True)
class Option:
    first: int
    last: int
    names: tuple


def best_starts(people, start, end, duration):
    """Return optimal inclusive start ranges with a constant attendee set."""
    if not people or not 0 <= start < end <= 1440:
        raise ValueError("请填写参与者，并选择同一天内有效的时间范围。")
    if not 1 <= duration <= end - start:
        raise ValueError("活动时长应为正整数，且不能超过查询范围。")
    additions, removals = defaultdict(list), defaultdict(list)
    for name, busy in people.items():
        for a, b in free_gaps(busy, start, end):
            if b - a >= duration:
                additions[a].append(name)
                removals[b - duration + 1].append(name)

    points = sorted(additions.keys() | removals.keys())
    # Count first so we only copy and sort rosters for actual winners.
    best = count = 0
    for t in points:
        count += len(additions.get(t, ())) - len(removals.get(t, ()))
        best = max(best, count)

    active = set()
    result = []
    for t, following in zip(points, points[1:]):
        active.difference_update(removals.get(t, ()))
        active.update(additions.get(t, ()))
        if best and len(active) == best:
            result.append(Option(t, following - 1, tuple(sorted(active))))
    return result

