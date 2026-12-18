# ----------------------------------
# 基本設定・タイプ設定の検証と保存形式
# ----------------------------------

from dataclasses import dataclass
from datetime import date

import csv_util
import member_data


# 保存済みCSVとの互換性のため、画面表示と独立したキーを使う
BASE_KEYS = ("開始年（~2999）", "開始月（1~12）", "何ヶ月分作るか（1~24）")
TYPE_KEYS = (
    "タイプ名（あれば）",
    "人数",
    "最小アサイン間隔",
    "最小日直アサイン間隔",
    "当直アサイン可",
    "2連休初日当直可",
    "2連休初日当直優先",
)
MIN_YEAR = 1900
MAX_YEAR = 2999
MAX_TYPES = 8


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


@dataclass(frozen=True)
class TypeSettings:
    label: str = ""
    member_count: int = 10
    min_assign: int = 5
    min_day_assign: int = 15
    is_allow_night: bool = True
    is_allow_firstday: bool = True
    is_prefer_firstday: bool = False

    @classmethod
    def from_values(cls, values, type_number: int):
        label = f"タイプ{type_number}"
        try:
            values[0].encode("cp932")
        except UnicodeEncodeError:
            raise ValueError(f"{label}の名前にCSVに保存できない文字があります") from None
        return cls(
            values[0],
            _read_int(values[1], f"{label}の人数", 1, 99),
            _read_int(values[2], f"{label}の最小アサイン間隔", 1, 30),
            _read_int(values[3], f"{label}の最小日直アサイン間隔", 1, 30),
            bool(_read_int(values[4], f"{label}の当直アサイン可", 0, 1)),
            bool(_read_int(values[5], f"{label}の2連休初日当直可", 0, 1)),
            bool(_read_int(values[6], f"{label}の2連休初日当直優先", 0, 1)),
        )

    def values(self):
        return (
            self.label, self.member_count, self.min_assign, self.min_day_assign,
            int(self.is_allow_night), int(self.is_allow_firstday),
            int(self.is_prefer_firstday),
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
        block_size = len(TYPE_KEYS)
        remaining = len(rows) - base_count
        if remaining <= 0 or remaining % block_size:
            raise ValueError("設定CSVの行数が合いません")

        # 画面を更新する前に列、項目名、値をまとめて確認する
        base_values = _read_values(rows[:base_count], BASE_KEYS, 1)
        type_values = [
            _read_values(rows[i:i + block_size], TYPE_KEYS, i + 1)
            for i in range(base_count, len(rows), block_size)
        ]
        return cls.from_values(base_values, type_values)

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
                ))
        return members


def _read_values(rows, keys, first_line):
    values = []
    for line, (row, key) in enumerate(zip(rows, keys), first_line):
        if len(row) != 2 or row[0] != key:
            raise ValueError(f"設定CSVの{line}行目に「{key}」が必要です")
        values.append(row[1])
    return values
