# ----------------------------------
# file  : csv_util.py
# author: Yuji Demura
#
# csvの読み書きutil
# ----------------------------------

# 外部モジュール
import csv


# ----------------------------------
# csvの安全な読み込み
# CSV/TSV/セミコロン区切りやエンコーディング[UTF8 BOM有無 ShiftJis]を自動判定
def safe_read_csv(path, expected_cols: int):
    read_list = __safe_read_csv(path)
    read_list = __remove_empty_rows(read_list)
    read_list = __normalize_rows(read_list, expected_cols)
    return read_list


# ----------------------------------
# csv読み込み内部処理
def __safe_read_csv(path):
    # --- 1. エンコーディングを順番に試す ---
    encodings_to_try = ["utf-8-sig", "utf-8", "cp932"]
    for enc in encodings_to_try:
        try:  # ここで全体の例外をcatch
            with open(path, "r", encoding=enc, newline="") as f:
                sample = f.read(2048)
                f.seek(0)

                # --- 2. 区切り文字を推測 ---
                sniffer = csv.Sniffer()
                # sample が空だと sniff が失敗する
                if not sample.strip():
                    print(f"[Error] csvファイルが空です: {path}")
                    return []  # 空のリストを返す
                else:
                    try:
                        # sniffで区切り文字を推測
                        dialect = sniffer.sniff(sample)
                        # 誤判定（改行や空文字列を判定してしまった）のケア
                        if not dialect.delimiter or dialect.delimiter in ("\r", "\n"):
                            dialect.delimiter = ","  # 実質使われない区切り文字
                    except csv.Error:
                        print(
                            f"[Error] csvファイルの区切り文字推測に失敗しました: {path}"
                        )
                        return []  # 空のリストを返す

                # --- 3. csvの読み込み ---
                f.seek(0)
                reader = csv.reader(f, dialect)
                return list(reader)  # 成功

        except UnicodeDecodeError:
            continue  # 次の形式を試す
        except csv.Error:
            print(f"[Error] csvファイルが壊れています: {path}")
            return []  # 空のリストを返す
        except (FileNotFoundError, PermissionError, IsADirectoryError):
            print(f"[Error] csvファイルにアクセスできません: {path}")
            return []  # 空のリストを返す
        except Exception as e:
            print(f"[Error] 想定外のエラー「{e}」が発生しました: {path}")
            return []  # 空のリストを返す
    else:
        print(f"[Error] csvファイルのデコードに失敗しました: {path}")
        return []  # 空のリストを返す


# ----------------------------------
# 読み込んだcsvの空行を削除する関数
def __remove_empty_rows(rows: list[list[str]]) -> list[list[str]]:
    cleaned = []
    for row in rows:
        # row が空、または ["", "", ...] のような行を除外
        if not row:
            continue
        if all(cell.strip() == "" for cell in row):
            continue
        cleaned.append(row)
    return cleaned


# ----------------------------------
# 読み込んだcsvの列数を揃える関数
def __normalize_rows(rows: list[list[str]], expected_cols: int) -> list[list[str]]:
    normalized = []
    for row in rows:
        # 多すぎる列は切り捨て
        if len(row) > expected_cols:
            row = row[:expected_cols]  # 指定した列まで取り出す

        # 足りない列は空文字で埋める
        if len(row) < expected_cols:
            row = row + [""] * (expected_cols - len(row))  # 足りない列を追加

        normalized.append(row)
    return normalized
