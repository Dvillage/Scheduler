# ----------------------------------
# 祝日CSVの読み込みと収録範囲の確認
# ----------------------------------

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import csv_util


HOLIDAY_FILE_NAME = "syukujitsu.csv"
COVERAGE_FILE_NAME = "holiday_coverage.csv"
DATE_HEADER = "国民の祝日・休日月日"


def _read_date(value, path, line):
    try:
        year, month, day = map(int, value.strip().split("/"))
        return date(year, month, day)
    except ValueError:
        raise ValueError(
            f"{path.name}の{line}行目の日付「{value}」が不正です。年/月/日で入力してください"
        ) from None


@dataclass(frozen=True)
class HolidayData:
    dates: frozenset[date]
    first_date: date
    last_date: date

    @classmethod
    def load(cls, folder):
        holiday_path = Path(folder) / HOLIDAY_FILE_NAME
        coverage_path = Path(folder) / COVERAGE_FILE_NAME
        for path in (holiday_path, coverage_path):
            if not path.is_file():
                raise ValueError(f"祝日データに必要なファイルがありません\n{path}")

        coverage = csv_util.read_csv(coverage_path, detect_delimiter=False)
        if len(coverage) != 1 or len(coverage[0]) != 2:
            raise ValueError(f"{coverage_path.name}には開始日と終了日を1行で記入してください")
        first, last = (_read_date(value, coverage_path, 1) for value in coverage[0])
        if last < first:
            raise ValueError(f"{coverage_path.name}の終了日が開始日より前です")

        dates = set()
        rows = csv_util.read_csv(holiday_path, detect_delimiter=False)
        has_data = False
        for line, row in enumerate(rows, 1):
            if not row or all(not value.strip() for value in row):
                continue
            if not has_data and row[0].strip() == DATE_HEADER:
                has_data = True
                continue
            has_data = True
            holiday = _read_date(row[0], holiday_path, line)
            if not first <= holiday <= last:
                raise ValueError(
                    f"{holiday_path.name}の{line}行目が祝日データの収録範囲外です。"
                    f"{coverage_path.name}を確認してください"
                )
            dates.add(holiday)
        if not has_data:
            raise ValueError(f"{holiday_path.name}が空です。祝日がない場合も見出し行を入れてください")
        return cls(frozenset(dates), first, last)

    def missing_ranges(self, start: date, end: date) -> list[tuple[date, date]]:
        ranges = []
        if start < self.first_date:
            ranges.append((start, min(end, self.first_date - timedelta(days=1))))
        if end > self.last_date:
            ranges.append((max(start, self.last_date + timedelta(days=1)), end))
        return ranges
