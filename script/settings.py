# ----------------------------------
# 基本設定・タイプ設定の検証と保存形式
# ----------------------------------

from dataclasses import dataclass
from datetime import date

import csv_util
import member_data


# 保存済みCSVとの互換性のため、画面表示と独立したキーを使う
BASE_KEYS = ("開始年（~2999）", "開始月（1~12）", "何ヶ月分作るか（1~24）")
LEGACY_TYPE_KEYS = (
    "タイプ名（あれば）",
    "人数",
    "最小アサイン間隔",
    "最小日直アサイン間隔",
    "当直アサイン可",
    "2連休初日当直可",
    "2連休初日当直優先",
)
TYPE_KEYS = LEGACY_TYPE_KEYS + (
    "月の日直回数",
    "月の当直回数",
    "当直除外曜日",
    "連休除外の最小日数",
    "翌日が休日なら曜日除外を解除",
)
WEEKDAY_LABELS = "日月火水木金土"
MAX_MONTHLY_COUNT = 31
MIN_HOLIDAY_STREAK = 3
MAX_HOLIDAY_STREAK = 31
MIN_YEAR = 1900
MAX_YEAR = 2999
MAX_TYPES = 16


def member_label(index: int) -> str:
    # A、B、…、Z、AA、ABの順に付ける
    label = ""
    index += 1
    while index > 0:
        index, offset = divmod(index - 1, 26)
        label = chr(ord("A") + offset) + label
    return label


def _read_int(value, label, minimum, maximum) -> int:
    try:
        number = int(value)
    except (ValueError, TypeError):
        raise ValueError(f"{label}は整数で入力してください") from None
    if not minimum <= number <= maximum:
        raise ValueError(f"{label}は{minimum}～{maximum}で入力してください")
    return number


def _read_monthly_count(value, label) -> int | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    return _read_int(value, label, 0, MAX_MONTHLY_COUNT)


@dataclass(frozen=True)
class TypeSettings:
    label: str = ""
    member_count: int = 10
    min_assign: int = 5
    min_day_assign: int = 15
    is_allow_night: bool = True
    is_allow_firstday: bool = True
    is_prefer_firstday: bool = False
    monthly_day_count: int | None = None
    monthly_night_count: int | None = None
    night_excluded_weekdays: frozenset[int] = frozenset()
    min_holiday_streak: int = 0
    allow_night_before_holiday: bool = False

    @classmethod
    def from_values(cls, values, type_number: int):
        label = f"タイプ{type_number}"
        if len(values) == len(LEGACY_TYPE_KEYS):
            values = (*values, "", "", "", 0, 0)
        elif len(values) == len(TYPE_KEYS) - 1:
            values = (*values, 0)
        if len(values) != len(TYPE_KEYS):
            raise ValueError(f"{label}の設定項目数が合いません")
        try:
            values[0].encode("cp932")
        except UnicodeEncodeError:
            raise ValueError(f"{label}の名前にCSVに保存できない文字があります") from None

        allow_night = bool(_read_int(values[4], f"{label}の当直アサイン可", 0, 1))
        monthly_day = _read_monthly_count(values[7], f"{label}の月の日直上限")
        monthly_night = _read_monthly_count(values[8], f"{label}の月の当直上限")

        weekdays = values[9].strip()
        if any(day not in WEEKDAY_LABELS for day in weekdays) or len(set(weekdays)) != len(weekdays):
            raise ValueError(f"{label}の当直除外曜日が不正です")
        min_streak = _read_int(values[10], f"{label}の連休除外の最小日数", 0, MAX_HOLIDAY_STREAK)
        if 0 < min_streak < MIN_HOLIDAY_STREAK:
            raise ValueError(
                f"{label}の連休除外の最小日数は0または"
                f"{MIN_HOLIDAY_STREAK}～{MAX_HOLIDAY_STREAK}で入力してください"
            )

        return cls(
            values[0],
            _read_int(values[1], f"{label}の人数", 1, 99),
            _read_int(values[2], f"{label}の最小アサイン間隔", 1, 30),
            _read_int(values[3], f"{label}の最小日直アサイン間隔", 1, 30),
            allow_night,
            bool(_read_int(values[5], f"{label}の2連休初日当直可", 0, 1)),
            bool(_read_int(values[6], f"{label}の2連休初日当直優先", 0, 1)),
            monthly_day,
            monthly_night,
            frozenset(WEEKDAY_LABELS.index(day) for day in weekdays),
            min_streak,
            bool(_read_int(values[11], f"{label}の翌日が休日なら曜日除外を解除", 0, 1)),
        )

    def values(self):
        return (
            self.label, self.member_count, self.min_assign, self.min_day_assign,
            int(self.is_allow_night), int(self.is_allow_firstday),
            int(self.is_prefer_firstday),
            self.monthly_day_count if self.monthly_day_count is not None else "",
            self.monthly_night_count if self.monthly_night_count is not None else "",
            "".join(WEEKDAY_LABELS[day] for day in sorted(self.night_excluded_weekdays)),
            self.min_holiday_streak,
            int(self.allow_night_before_holiday),
        )


@dataclass(frozen=True)
class Settings:
    start_year: int
    start_month: int
    duration_month: int
    types: tuple[TypeSettings, ...]

    @classmethod
    def defaults(cls):
        today = date.today()
        return cls(today.year, today.month, 6, (TypeSettings(),))

    @classmethod
    def from_values(cls, base_values, type_values):
        if not 1 <= len(type_values) <= MAX_TYPES:
            raise ValueError(f"タイプ数は1～{MAX_TYPES}にしてください")
        return cls(
            _read_int(base_values[0], "開始年", MIN_YEAR, MAX_YEAR),
            _read_int(base_values[1], "開始月", 1, 12),
            _read_int(base_values[2], "作成月数", 1, 24),
            tuple(
                TypeSettings.from_values(values, i)
                for i, values in enumerate(type_values, 1)
            ),
        )

    @classmethod
    def load(cls, path):
        rows = csv_util.read_csv(path)
        base_count = len(BASE_KEYS)
        remaining = len(rows) - base_count
        base_values = _read_values(rows[:base_count], BASE_KEYS, 1)
        # 合計行数が重なる形式は、タイプごとの項目名で見分ける
        format_error = None
        for keys in (TYPE_KEYS, TYPE_KEYS[:-1], LEGACY_TYPE_KEYS):
            block_size = len(keys)
            if remaining <= 0 or remaining % block_size:
                continue
            try:
                type_values = [
                    _read_values(rows[i:i + block_size], keys, i + 1)
                    for i in range(base_count, len(rows), block_size)
                ]
            except ValueError as error:
                if format_error is None:
                    format_error = error
                continue
            return cls.from_values(base_values, type_values)
        if format_error is not None:
            raise format_error
        raise ValueError("設定CSVの行数が合いません")

    def save(self, path):
        base_values = (self.start_year, self.start_month, self.duration_month)
        rows = list(zip(BASE_KEYS, base_values))
        for type_settings in self.types:
            rows.extend(zip(TYPE_KEYS, type_settings.values()))
        csv_util.safe_write_csv(path, rows)

    def create_members(self) -> list[member_data.MemberState]:
        members = []
        for type_settings in self.types:
            for _ in range(type_settings.member_count):
                index = len(members)
                members.append(member_data.MemberState(
                    member_label(index), type_settings.label, index,
                    type_settings.min_assign, type_settings.min_day_assign,
                    type_settings.is_allow_night, type_settings.is_allow_firstday,
                    type_settings.is_prefer_firstday,
                    monthly_day_count=type_settings.monthly_day_count,
                    monthly_night_count=type_settings.monthly_night_count,
                    night_excluded_weekdays=type_settings.night_excluded_weekdays,
                    min_holiday_streak=type_settings.min_holiday_streak,
                    allow_night_before_holiday=type_settings.allow_night_before_holiday,
                ))
        return members


def _read_values(rows, keys, first_line):
    values = []
    for line, (row, key) in enumerate(zip(rows, keys), first_line):
        if len(row) != 2 or row[0] != key:
            raise ValueError(f"設定CSVの{line}行目に「{key}」が必要です")
        values.append(row[1])
    return values
