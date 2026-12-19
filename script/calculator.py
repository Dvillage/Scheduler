# ----------------------------------
# スケジュールの割り当てと完成後の検証
# ----------------------------------

from bisect import bisect_left
from collections import Counter
from dataclasses import dataclass
from datetime import date
from itertools import groupby
import random

import assign_data
import member_data


MAX_ATTEMPTS = 1000
BACKTRACK_DAYS = 7
MAX_BACKTRACKS = 64
MONTHLY_BACKTRACK_DAYS = 31
MAX_MONTHLY_BACKTRACKS = 256


@dataclass(frozen=True)
class Failure:
    day: assign_data.Assign
    slot: str
    reasons: tuple[str, ...]

    def describe(self):
        day = self.day
        return (
            f"{day.get_year()}/{day.get_month()}/{day.get_date()}の{self.slot}\n"
            + "、".join(self.reasons)
        )


@dataclass(frozen=True)
class SearchResult:
    status: str
    attempts: int
    failure: Failure | None = None


def _night_restriction(assign, member):
    if not member.is_allow_night:
        return "当直不可"
    if member.monthly_night_count == 0:
        return "月の当直上限は0回"
    if reason := _holiday_restriction(assign, member):
        return reason
    if (assign.get_weekday() in member.night_excluded_weekdays
            and not (member.allow_night_before_holiday and assign.is_akenashi())):
        return "曜日指定で当直不可"
    if assign.is_firstday() and not member.is_allow_firstday:
        return "2連休初日の当直不可"
    return None


def _holiday_restriction(assign, member):
    if member.min_holiday_streak and assign.is_long_holiday(member.min_holiday_streak):
        return f"{member.min_holiday_streak}連休以上の勤務不可"
    return None


def _day_restriction(assign, member):
    if member.monthly_day_count == 0:
        return "月の日直上限は0回"
    return _holiday_restriction(assign, member)


def _month(assign):
    return assign.get_year(), assign.get_month()


class _MonthlyLimit:
    def __init__(self, count, eligible, interval):
        self.remaining = count
        self.eligible = eligible
        # 最も早い候補日から間隔を空けて取れる回数を、候補日ごとに計算する
        self.capacity = [0] * (len(eligible) + 1)
        for i in range(len(eligible) - 1, -1, -1):
            following = bisect_left(eligible, eligible[i] + interval, lo=i + 1)
            self.capacity[i] = 1 + self.capacity[following]

    def available(self, earliest):
        return min(self.remaining, self.capacity[bisect_left(self.eligible, earliest)])


class _MonthlySlot:
    def __init__(self, dates, members, is_day):
        self.is_day = is_day
        self.name = "日直" if is_day else "当直"
        restriction = _day_restriction if is_day else _night_restriction
        counts = {
            member: member.monthly_day_count if is_day else member.monthly_night_count
            for member in members
        }
        unlimited = [member for member, count in counts.items() if count is None]
        # 上限のある人だけで埋める必要がある枠のために、割り当て可能な回数を数える
        limited_dates = [
            (index, assign) for index, assign in dates
            if not any(not restriction(assign, member) for member in unlimited)
        ] if any(counts.values()) else []
        self.limited_dates = [index for index, _ in limited_dates]
        self.limits = {}
        for member, count in counts.items():
            if count:
                interval = max(member.min_assign, member.min_day_assign) if is_day else member.min_assign
                eligible = [index for index, assign in limited_dates if not restriction(assign, member)]
                self.limits[member] = _MonthlyLimit(count, eligible, interval)

    def check_capacity(self, assign, index):
        needed = len(self.limited_dates) - bisect_left(self.limited_dates, index)
        if not needed:
            return None
        capacity = 0
        for member, limit in self.limits.items():
            if not limit.remaining:
                continue
            earliest = index
            if member.last_assign is not None:
                earliest = max(earliest, member.last_assign + member.min_assign)
            if self.is_day and member.last_day_assign is not None:
                earliest = max(earliest, member.last_day_assign + member.min_day_assign)
            capacity += limit.available(earliest)
            if capacity >= needed:
                return None
        return Failure(assign, self.name, (
            f"上限のある人だけで埋める残り{needed}枠のうち、月の上限と勤務条件で割り当て可能なのは最大{capacity}枠です",
        ))

    def exclusion(self, member):
        limit = self.limits.get(member)
        if limit and limit.remaining == 0:
            return "月の上限に到達"
        return None

    def reserve_for_later(self, member, index):
        limit = self.limits.get(member)
        return bool(limit and limit.available(index + 1))

    def update(self, member, change):
        if limit := self.limits.get(member):
            limit.remaining += change


def _monthly_slots(assign_list, members):
    if not any(member.monthly_night_count or member.monthly_day_count for member in members):
        return {}
    slots = {}
    for month, entries in groupby(enumerate(assign_list), key=lambda entry: _month(entry[1])):
        dates = list(entries)
        days = [entry for entry in dates if entry[1].is_holiday()]
        slots[month] = (_MonthlySlot(dates, members, False), _MonthlySlot(days, members, True))
    return slots


def _night_score(assign, member):
    weekday = assign.get_weekday()
    total = sum(member.assigned_num) + int(member.last_weekday == weekday)
    weekday_score = member.diff_assigned_weekday(weekday)
    if assign.is_akenashi():
        total += int(member.is_last_akenasi)
        weekday_score += member.akenasi_num
    if assign.is_firstday() and member.is_prefer_firstday:
        weekday_score -= 5
    return total, weekday_score, member.assigned_num[0]


def _day_score(assign, member):
    weekday = assign.get_weekday()
    total = sum(member.assigned_num) + int(member.last_weekday == weekday)
    return total, member.assigned_num[1], member.diff_assigned_weekday(weekday)


def _failure(assign, slot, exclusions):
    reasons = tuple(f"{reason} {count}人" for reason, count in exclusions.most_common())
    return Failure(assign, slot, reasons or ("候補者がいません",))


def _precheck(assign_list, members, monthly_slots):
    previous_month = None
    for index, assign in enumerate(assign_list):
        month = _month(assign)
        if month != previous_month:
            previous_month = month
            for slot in monthly_slots.get(month, ()):
                if failure := slot.check_capacity(assign, index):
                    return failure
        if failure := _precheck_date(assign, members):
            return failure
    return None


def _precheck_date(assign, members):
    night = next((member for member in members if not _night_restriction(assign, member)), None)
    if night is None:
        exclusions = Counter(_night_restriction(assign, member) for member in members)
        return _failure(assign, "当直", exclusions)
    if assign.is_holiday():
        day = next((member for member in members if member is not night
                    and not _day_restriction(assign, member)), None)
        if day is None:
            if _day_restriction(assign, night):
                exclusions = Counter(_day_restriction(assign, member) for member in members)
                return _failure(assign, "日直", exclusions)
            if not any(member is not night and not _night_restriction(assign, member)
                       for member in members):
                return Failure(assign, "日直・当直", ("同日に勤務できる別々の2人が必要です",))
    return None


def _pairs(nights, days):
    # 候補が少ない枠を先に比較し、同一人物の組み合わせを除外する
    if len(days) <= len(nights):
        for day in days:
            for night in nights:
                if night is not day:
                    yield night, day
    else:
        for night in nights:
            for day in days:
                if night is not day:
                    yield night, day


def _choices(assign, members, day_number, rng, monthly_slots, reserve_limits):
    nights, days = [], []
    excluded_nights, excluded_days = Counter(), Counter()
    is_holiday = assign.is_holiday()
    night_slot, day_slot = monthly_slots or (None, None)
    for slot in monthly_slots or ():
        if failure := slot.check_capacity(assign, day_number):
            return iter(()), failure
    for member in members:
        night_reason = _night_restriction(assign, member)
        can_work = member.can_work(day_number)
        if night_slot and night_reason is None:
            night_reason = night_slot.exclusion(member)
        if not can_work:
            night_reason = night_reason or "勤務間隔不足"
        if is_holiday:
            day_reason = _day_restriction(assign, member)
            if day_slot and day_reason is None:
                day_reason = day_slot.exclusion(member)
            if not can_work:
                day_reason = day_reason or "勤務間隔不足"
            elif not member.can_work_day(day_number):
                day_reason = day_reason or "日直の勤務間隔不足"
            if day_reason:
                excluded_days[day_reason] += 1
            else:
                days.append(member)
        if night_reason:
            excluded_nights[night_reason] += 1
        else:
            nights.append(member)

    if not nights:
        return iter(()), _failure(assign, "当直", excluded_nights)
    rng.shuffle(nights)
    nights.sort(key=lambda member: _night_score(assign, member))
    if reserve_limits and night_slot and night_slot.limited_dates:
        nights.sort(key=lambda member: night_slot.reserve_for_later(member, day_number))
    if not is_holiday:
        return ((night, None) for night in nights), None
    if not days:
        return iter(()), _failure(assign, "日直", excluded_days)
    if len(nights) == len(days) == 1 and nights[0] is days[0]:
        return iter(()), Failure(assign, "日直・当直", ("両方の候補が同じ1人です",))

    rng.shuffle(days)
    days.sort(key=lambda member: _day_score(assign, member))
    if reserve_limits and day_slot and day_slot.limited_dates:
        days.sort(key=lambda member: day_slot.reserve_for_later(member, day_number))
    return _pairs(nights, days), None


def _add_pair(assign, day_number, pair):
    night, day = pair
    weekday = assign.get_weekday()
    previous_night = night.add_assignment(day_number, weekday, False, assign.is_akenashi())
    previous_day = day.add_assignment(day_number, weekday, True, False) if day else None
    return previous_night, previous_day


def _undo_pair(assign, placement):
    (night, day), (previous_night, previous_day) = placement
    weekday = assign.get_weekday()
    if day:
        day.undo_assignment(weekday, True, False, previous_day)
    night.undo_assignment(weekday, False, assign.is_akenashi(), previous_night)


def _try_schedule(assign_list, members, rng, cancelled, monthly_slots=None, *, retry=False):
    if monthly_slots is None:
        monthly_slots = _monthly_slots(assign_list, members)
    backtrack_days = MONTHLY_BACKTRACK_DAYS if monthly_slots else BACKTRACK_DAYS
    max_backtracks = MAX_MONTHLY_BACKTRACKS if monthly_slots else MAX_BACKTRACKS
    choices = []
    placements = []
    furthest = 0
    backtracks = 0
    failure = None
    failure_index = -1
    while not cancelled():
        index = len(placements)
        if index == len(assign_list):
            for assign, ((night, day), _) in zip(assign_list, placements):
                assign.set_assign_night(night.label)
                assign.set_assign_day(day.label if day else "-")
            return True, None

        assign = assign_list[index]
        if len(choices) == index:
            slots = monthly_slots.get(_month(assign))
            # 再試行では上限のある人を後に回す順序と、勤務を均等にする順序の両方を試す
            reserve_limits = not retry or (slots is not None and rng.random() < 0.5)
            options, blocked = _choices(assign, members, index, rng, slots, reserve_limits)
            choices.append(options)
            furthest = max(furthest, index)
            if blocked and index >= failure_index:
                failure, failure_index = blocked, index

        pair = next(choices[-1], None)
        if pair is not None:
            placements.append((pair, _add_pair(assign, index, pair)))
            _update_limits(assign, pair, monthly_slots, -1)
            continue

        # 行き詰まったら前の枠の別候補を試す。探索範囲を超えたら最初から試す
        if not placements or backtracks >= max_backtracks or furthest - index >= backtrack_days:
            break
        choices.pop()
        _undo_placement(assign_list[index - 1], placements.pop(), monthly_slots)
        backtracks += 1

    # 計算をやり直す前に全員の割り当て履歴を戻す
    while placements:
        _undo_placement(assign_list[len(placements) - 1], placements.pop(), monthly_slots)
    return False, failure


def _update_limits(assign, pair, monthly_slots, change):
    if slots := monthly_slots.get(_month(assign)):
        for slot, member in zip(slots, pair):
            slot.update(member, change)


def _undo_placement(assign, placement, monthly_slots):
    _undo_pair(assign, placement)
    _update_limits(assign, placement[0], monthly_slots, 1)


def calc_core(
    assign_list: list[assign_data.Assign], member_list: list[member_data.MemberState]
) -> bool:
    success, _ = _try_schedule(assign_list, member_list, random.Random(), lambda: False)
    return success


def solve_schedule(assign_list, members, *, progress, cancelled, max_attempts=MAX_ATTEMPTS):
    if cancelled():
        return SearchResult("cancelled", 0)
    monthly_slots = _monthly_slots(assign_list, members)
    failure = _precheck(assign_list, members, monthly_slots)
    if failure:
        return SearchResult("impossible", 0, failure)

    rng = random.Random()
    last_failure = None
    for attempt in range(1, max_attempts + 1):
        if cancelled():
            return SearchResult("cancelled", attempt - 1)
        progress(attempt, max_attempts)
        success, failure = _try_schedule(
            assign_list, members, rng, cancelled, monthly_slots, retry=attempt > 1,
        )
        if cancelled():
            return SearchResult("cancelled", attempt)
        if success:
            validate_schedule(assign_list, members)
            return SearchResult("success", attempt)
        if failure:
            last_failure = failure
    return SearchResult("exhausted", max_attempts, last_failure)


def validate_schedule(assign_list, members):
    # 探索用の履歴に依存せず、出力する担当者から必須条件を検証する
    roster = {member.label: member for member in members}
    last_assign, last_day_assign = {}, {}
    monthly_counts = {}
    for assign in assign_list:
        work_date = date(assign.get_year(), assign.get_month(), assign.get_date())
        night, day = assign.get_assign_night(), assign.get_assign_day()
        if night not in roster or (assign.is_holiday() and day not in roster):
            raise ValueError(f"{work_date}に未割り当ての勤務があります")
        if not assign.is_holiday() and day != "-":
            raise ValueError(f"{work_date}の平日に日直が入っています")
        if day == night:
            raise ValueError(f"{work_date}に{night}の日直と当直が重複しています")
        if reason := _night_restriction(assign, roster[night]):
            raise ValueError(f"{work_date}の当直に{night}を割り当てられません（{reason}）")
        if assign.is_holiday() and (reason := _day_restriction(assign, roster[day])):
            raise ValueError(f"{work_date}の日直に{day}を割り当てられません（{reason}）")

        nights, days = monthly_counts.setdefault(_month(assign), ({}, {}))
        nights[night] = nights.get(night, 0) + 1
        if assign.is_holiday():
            days[day] = days.get(day, 0) + 1

        assigned_labels = (night, day) if assign.is_holiday() else (night,)
        for label in assigned_labels:
            previous = last_assign.get(label)
            if previous and (work_date - previous).days < roster[label].min_assign:
                raise ValueError(f"{work_date}の{label}の勤務間隔が不足しています")
            last_assign[label] = work_date
        if assign.is_holiday():
            previous = last_day_assign.get(day)
            if previous and (work_date - previous).days < roster[day].min_day_assign:
                raise ValueError(f"{work_date}の{day}の日直間隔が不足しています")
            last_day_assign[day] = work_date

    for (year, month), (nights, days) in monthly_counts.items():
        for member in members:
            for name, limit, counts in (
                ("当直", member.monthly_night_count, nights),
                ("日直", member.monthly_day_count, days),
            ):
                actual = counts.get(member.label, 0)
                if limit is not None and actual > limit:
                    raise ValueError(
                        f"{year}/{month}の{member.label}の{name}が上限の{limit}回を超えています（{actual}回）"
                    )
