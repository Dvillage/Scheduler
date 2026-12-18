# ----------------------------------
# CSVの読み書き
# ----------------------------------

import csv
import io
import os
from pathlib import Path
import tempfile


# Excelとの互換性のため、従来どおりCP932で出力する
def safe_write_csv(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # 書き込みに失敗しても既存のCSVを残す
    fd, tmp_path = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", newline="", encoding="cp932") as file:
            csv.writer(file).writerows(rows)
        os.replace(tmp_path, path)
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def read_csv(path, *, detect_delimiter=True):
    return parse_csv(Path(path).read_bytes(), detect_delimiter=detect_delimiter)


def parse_csv(data, *, detect_delimiter=True):
    try:
        content = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        content = data.decode("cp932")

    delimiter = ","
    if detect_delimiter:
        # 設定CSVの先頭行から従来対応していた区切りを判定する
        first_line = content.partition("\n")[0]
        try:
            delimiter = csv.Sniffer().sniff(first_line, delimiters=",\t;").delimiter
        except csv.Error:
            pass

    return list(csv.reader(io.StringIO(content, newline=""), delimiter=delimiter, strict=True))
