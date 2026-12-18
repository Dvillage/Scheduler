# ----------------------------------
# スケジュールの割り当てと完成後の検証
# ----------------------------------

from collections import Counter
from dataclasses import dataclass
from datetime import date
import random

import assign_data
import member_data


MAX_ATTEMPTS = 1000
BACKTRACK_DAYS = 7
MAX_BACKTRACKS = 64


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
    if assign.is_firstday() and not member.is_allow_firstday:
        return "2連休初日の当直不可"
    return None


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


def _precheck(assign_list, members):
    # 勤務間隔を考慮する前から候補が足りない枠は、試行しても埋まらない
    night_members = sum(member.is_allow_night for member in members)
    firstday_members = sum(
        member.is_allow_night and member.is_allow_firstday for member in members
    )
    for assign in assign_list:
        eligible = firstday_members if assign.is_firstday() else night_members
        if not eligible:
            exclusions = Counter(_night_restriction(assign, member) for member in members)
            return _failure(assign, "当直", exclusions)
        if assign.is_holiday() and len(members) < 2:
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


def _choices(assign, members, day_number, rng):
    nights, days = [], []
    excluded_nights, excluded_days = Counter(), Counter()
    is_holiday = assign.is_holiday()
    for member in members:
        night_reason = _night_restriction(assign, member)
        can_work = member.can_work(day_number)
        if not can_work:
            night_reason = night_reason or "勤務間隔不足"
        if is_holiday:
            if not can_work:
                excluded_days["勤務間隔不足"] += 1
            elif member.can_work_day(day_number):
                days.append(member)
            else:
                excluded_days["日直の勤務間隔不足"] += 1
        if night_reason:
            excluded_nights[night_reason] += 1
        else:
            nights.append(member)

    if not nights:
        return iter(()), _failure(assign, "当直", excluded_nights)
    rng.shuffle(nights)
    nights.sort(key=lambda member: _night_score(assign, member))
    if not is_holiday:
        return ((night, None) for night in nights), None
    if not days:
        return iter(()), _failure(assign, "日直", excluded_days)
    if len(nights) == len(days) == 1 and nights[0] is days[0]:
        return iter(()), Failure(assign, "日直・当直", ("両方の候補が同じ1人です",))

    rng.shuffle(days)
    days.sort(key=lambda member: _day_score(assign, member))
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


def _try_schedule(assign_list, members, rng, cancelled):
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
            options, blocked = _choices(assign, members, index, rng)
            choices.append(options)
            furthest = max(furthest, index)
            if blocked and index >= failure_index:
                failure, failure_index = blocked, index

        pair = next(choices[-1], None)
        if pair is not None:
            placements.append((pair, _add_pair(assign, index, pair)))
            continue

        # 行き詰まったら前の枠の別候補を試す。探索範囲を超えたら最初から試す
        if not placements or backtracks >= MAX_BACKTRACKS or furthest - index >= BACKTRACK_DAYS:
            break
        choices.pop()
        _undo_pair(assign_list[index - 1], placements.pop())
        backtracks += 1

    # 計算をやり直す前に全員の割り当て履歴を戻す
    while placements:
        _undo_pair(assign_list[len(placements) - 1], placements.pop())
    return False, failure


def calc_core(
    assign_list: list[assign_data.Assign], member_list: list[member_data.MemberState]
) -> bool:
    success, _ = _try_schedule(assign_list, member_list, random.Random(), lambda: False)
    return success


def solve_schedule(assign_list, members, *, progress, cancelled, max_attempts=MAX_ATTEMPTS):
    if cancelled():
        return SearchResult("cancelled", 0)
    failure = _precheck(assign_list, members)
    if failure:
        return SearchResult("impossible", 0, failure)

    rng = random.Random()
    last_failure = None
    for attempt in range(1, max_attempts + 1):
        if cancelled():
            return SearchResult("cancelled", attempt - 1)
        progress(attempt, max_attempts)
        success, failure = _try_schedule(assign_list, members, rng, cancelled)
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
