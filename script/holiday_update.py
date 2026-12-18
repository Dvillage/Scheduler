"""Download and install the Cabinet Office holiday data."""

import csv
from datetime import date
from http.client import HTTPException, HTTPSConnection
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZipFile

import csv_util
from holidays import (
    COVERAGE_FILE_NAME, DATE_HEADER, HOLIDAY_FILE_NAME, NAME_HEADER,
    OFFICIAL_CACHE_NAME, _read_date,
)


HOST = "www8.cao.go.jp"
CSV_PATH = "/chosei/shukujitsu/syukujitsu.csv"
URL = f"https://{HOST}{CSV_PATH}"
MAX_BYTES = 256 * 1024
FIRST_YEAR = 1955


def download():
    # HTTPSConnection uses certificate verification and never follows redirects.
    connection = HTTPSConnection(HOST, timeout=10)
    try:
        connection.request("GET", CSV_PATH)
        with connection.getresponse() as response:
            if response.status != 200:
                raise OSError(f"内閣府のサーバーから HTTP {response.status} が返されました")
            content = response.read(MAX_BYTES + 1)
            if response.length:
                raise OSError("CSVの受信が途中で終了しました")
    except (OSError, HTTPException) as error:
        raise ValueError(
            f"内閣府に接続できないか、CSVの取得に失敗しました。\n"
            f"ネットワーク接続を確認してください。\n{error}"
        ) from error
    finally:
        connection.close()
    return content


def _coverage(content):
    if not content or len(content) > MAX_BYTES:
        raise ValueError("取得したCSVのサイズが不正です")
    rows = [row for row in csv_util.parse_csv(content, detect_delimiter=False) if row]
    if not rows or rows[0] != [DATE_HEADER, NAME_HEADER]:
        raise ValueError("取得したファイルは内閣府の祝日CSV形式ではありません")
    dates = set()
    for line, row in enumerate(rows[1:], 2):
        if len(row) != 2 or not row[1].strip():
            raise ValueError(f"取得した祝日CSVの{line}行目が不正です")
        day = _read_date(row[0], Path(HOLIDAY_FILE_NAME), line)
        if day in dates:
            raise ValueError(f"取得した祝日CSVに重複した日付があります（{day}）")
        dates.add(day)
    if not dates or min(dates) != date(FIRST_YEAR, 1, 1):
        raise ValueError("取得した祝日CSVに収録開始年のデータがありません")
    last_year = max(dates).year
    # The official CSV publishes whole years. Check the first and last fixed
    # holidays of each year before treating the intervening dates as covered.
    for year in range(FIRST_YEAR, last_year + 1):
        if not {date(year, 1, 1), date(year, 11, 23)} <= dates:
            raise ValueError(f"取得した祝日CSVの{year}年のデータが不足しています")
    return f"{FIRST_YEAR}/1/1,{last_year}/12/31\n".encode("ascii")


def install(folder, content):
    coverage = _coverage(content)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / OFFICIAL_CACHE_NAME
    if target.exists():
        try:
            with ZipFile(target) as existing:
                previous = existing.read(COVERAGE_FILE_NAME)
        except (BadZipFile, KeyError):
            previous = None  # Allow a new download to repair a damaged cache.
        if previous and coverage.split(b",")[1] < previous.split(b",")[-1]:
            raise ValueError("取得した祝日CSVの収録範囲が保存済みのデータより短くなっています")

    # The CSV and its coverage become visible together in one atomic replace.
    with NamedTemporaryFile(dir=folder, suffix=".tmp", delete=False) as temporary:
        staged = Path(temporary.name)
    try:
        with ZipFile(staged, "w") as cache:
            cache.writestr(HOLIDAY_FILE_NAME, content)
            cache.writestr(COVERAGE_FILE_NAME, coverage)
        os.replace(staged, target)
    finally:
        staged.unlink(missing_ok=True)
