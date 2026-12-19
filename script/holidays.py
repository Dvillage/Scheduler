# ----------------------------------
# 祝日CSVの読み込みと収録範囲の確認
# ----------------------------------

from calendar import isleap
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import csv_util


HOLIDAY_FILE_NAME = "syukujitsu.csv"
COVERAGE_FILE_NAME = "holiday_coverage.csv"
WORKPLACE_FILE_NAME = "workplace_holidays.csv"
OFFICIAL_CACHE_NAME = "official_holidays.zip"
DATE_HEADER = "国民の祝日・休日月日"
NAME_HEADER = "国民の祝日・休日名称"


def _read_date(value, path, line, *, allow_recurring=False):
    parts = value.strip().split("/")
    if allow_recurring and len(parts) == 2:
        # 2月29日も毎年の休日として指定できるよう、うるう年で日付を検証する
        parts.insert(0, "2000")
    try:
        year, month, day = map(int, parts)
        return date(year, month, day)
    except ValueError:
        date_format = "年/月/日または月/日" if allow_recurring else "年/月/日"
        raise ValueError(
            f"{path.name}の{line}行目の日付「{value}」が不正です。{date_format}で入力してください"
        ) from None


def _read_workplace_dates(value, path, line, first, last):
    holiday = _read_date(value, path, line, allow_recurring=True)
    if value.count("/") != 1:
        yield holiday
        return
    for year in range(first.year, last.year + 1):
        if (holiday.month, holiday.day) == (2, 29) and not isleap(year):
            continue
        occurrence = holiday.replace(year=year)
        if first <= occurrence <= last:
            yield occurrence


@dataclass(frozen=True)
class HolidayData:
    dates: frozenset[date]
    first_date: date
    last_date: date

    @classmethod
    def load(cls, folder):
        folder = Path(folder)
        holiday_path = folder / HOLIDAY_FILE_NAME
        coverage_path = folder / COVERAGE_FILE_NAME
        cache_path = folder / OFFICIAL_CACHE_NAME
        if cache_path.exists():
            try:
                with ZipFile(cache_path) as cache:
                    holiday_bytes = cache.read(HOLIDAY_FILE_NAME)
                    coverage_bytes = cache.read(COVERAGE_FILE_NAME)
            except (BadZipFile, KeyError) as error:
                raise ValueError(f"{cache_path.name}を読めません。祝日自動取得を実行してください") from error
        else:
            for path in (holiday_path, coverage_path):
                if not path.is_file():
                    raise ValueError(f"祝日データに必要なファイルがありません\n{path}")
            holiday_bytes = holiday_path.read_bytes()
            coverage_bytes = coverage_path.read_bytes()

        coverage = csv_util.parse_csv(coverage_bytes, detect_delimiter=False)
        if len(coverage) != 1 or len(coverage[0]) != 2:
            raise ValueError(f"{coverage_path.name}には開始日と終了日を1行で記入してください")
        first, last = (_read_date(value, coverage_path, 1) for value in coverage[0])
        if last < first:
            raise ValueError(f"{coverage_path.name}の終了日が開始日より前です")

        dates = set()
        rows = csv_util.parse_csv(holiday_bytes, detect_delimiter=False)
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
        workplace_path = folder / WORKPLACE_FILE_NAME
        if workplace_path.exists():
            rows = csv_util.read_csv(workplace_path, detect_delimiter=False)
            for line, row in enumerate(rows, 1):
                if row and any(value.strip() for value in row):
                    dates.update(_read_workplace_dates(row[0], workplace_path, line, first, last))
        return cls(frozenset(dates), first, last)

    def missing_ranges(self, start: date, end: date) -> list[tuple[date, date]]:
        ranges = []
        if start < self.first_date:
            ranges.append((start, min(end, self.first_date - timedelta(days=1))))
        if end > self.last_date:
            ranges.append((max(start, self.last_date + timedelta(days=1)), end))
        return ranges
