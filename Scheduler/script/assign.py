
# ----------------------------------
# file  : assign.py
# author: Yuji Demura
#
# アサインデータを管理するクラスやメソッド
# ※ 命名規則として以下はややこしいので注意
# month  : 月
# date   : 日付
# weekday: 曜日（0-6 が 日-土）
# night  : 当直
# day    : 日直
# ----------------------------------

# 外部モジュール
import calendar
import csv
import os


# ----------------------------------
class DurationArgs:
    """
    計算する期間を表すためのクラスです

    start_year    :開始年
    start_month   :開始月
    dulation_month:期間（何か月か）

    interbal_week :制約条件パラメータ
    interbal_month:
    """

    def __init__(self):
        self.start_year = 0
        self.start_month = 0
        self.dulation_month = 0

        self.interbal_week = 0
        self.interbal_month = 0


# ----------------------------------
class Holiday:
    """
    休日情報を表すためのクラスです

    year    :年
    month   :月
    date    :日
    """

    def __init__(self):
        self.year = 0
        self.month = 0
        self.date = 0


# ----------------------------------
class Info:
    """
    ある一日のアサイン情報を格納するためだけのクラスです
    計算結果（アサインされたか）以外は変更不可能で初期化時に指定する必要があります

    __idx         : ユニークな管理番号
    __year        : 年
    __month       : 月
    __date        : 日
    __weekday     : 曜日
    __is_holiday  : 休(祝)日か
    __assign_night: 当直にアサインされている人物
    __assign_day  : 日直にアサインされている人物
    """

    def __init__(
        self, idx: int, year: int, month: int, date: int, weekday: int, is_holiday: bool
    ):
        self.__idx = idx
        self.__year = year
        self.__month = month
        self.__date = date
        self.__weekday = weekday
        self.__is_holiday = is_holiday
        self.__assign_night = ""
        self.__assign_day = ""

    # setter
    def set_assign_night(self, assign_night):
        self.__assign_night = assign_night

    def set_assign_day(self, assign_day):
        self.__assign_day = assign_day

    # getter
    def get_idx(self):
        return self.__idx

    def get_year(self):
        return self.__year

    def get_month(self):
        return self.__month

    def get_date(self):
        return self.__date

    def get_weekday(self):
        return self.__weekday

    def is_holiday(self):
        return self.__is_holiday

    def get_assign_night(self):
        return self.__assign_night

    def get_assign_day(self):
        return self.__assign_day


# ----------------------------------
def safe_read_csv(path):
    """
    CSV/TSV/セミコロン区切りやエンコーディングを
    自動判定して安全に読み取る関数
    """
    encodings_to_try = ["utf-8-sig", "utf-8", "cp932"]

    # --- 1. エンコーディングを順番に試す ---
    for enc in encodings_to_try:
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                sample = f.read(2048)
                f.seek(0)
            encoding_used = enc
            break
        except UnicodeDecodeError:
            continue
    else:
        raise RuntimeError(f"[fatal] csvファイルを読み取れませんでした: {path}")

    # --- 2. 区切り文字を推測 ---
    with open(path, "r", encoding=encoding_used, newline="") as f:
        sample = f.read(2048)
        f.seek(0)

        sniffer = csv.Sniffer()

        # sample が空だと sniff が失敗する
        if not sample.strip():
            print(
                f"[Warning] csvファイルが空ファイルまたは内容が少なすぎるため区切り文字を推測できません: {path}"
            )
            dialect = csv.get_dialect("excel")
            dialect.delimiter = ","
        else:
            try:
                # sniffで区切り文字を推測
                dialect = sniffer.sniff(sample)

                # 誤判定（改行を判定してしまった）のケア
                if dialect.delimiter in (
                    "\r",
                    "\n",
                ):
                    dialect.delimiter = ","  # 実質使われない区切り文字

            except Exception:
                print(f"[Warning] csvファイルの区切り文字推測に失敗しました: {path}")
                dialect = csv.get_dialect("excel")
                dialect.delimiter = ","

        reader = csv.reader(f, dialect)
        return list(reader)


# ----------------------------------
def remove_empty_rows(rows: list[list[str]]) -> list[list[str]]:
    """
    読み込んだcsvの空行を削除する関数
    """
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
def normalize_rows(rows: list[list[str]], expected_cols: int) -> list[list[str]]:
    """
    読み込んだcsvの列数を揃える関数
    """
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


# ----------------------------------
def input_setting_csv(
    members: list[str], duration_args: DurationArgs, holidays: list[Holiday]
):
    """
    csvの指定ファイル名をパラメータに読み込みます
    ファイル名はハードコーディングです
    """
    # --- setting からの情報 ---
    rows = safe_read_csv("setting/setting.csv")
    rows = remove_empty_rows(rows)
    rows = normalize_rows(rows, expected_cols=2)

    # 必須5行を読み取る
    try:
        duration_args.start_year = int(rows[0][1])
        duration_args.start_month = int(rows[1][1])
        duration_args.dulation_month = int(rows[2][1])
        duration_args.interbal_week = int(rows[3][1])
        duration_args.interbal_month = int(rows[4][1])
    except ValueError:
        raise RuntimeError(f"[fatal] setting.csv の値が整数ではありません")

    # --- member_list からの情報 ---
    rows = safe_read_csv("setting/member_list.csv")
    rows = remove_empty_rows(rows)
    rows = normalize_rows(rows, expected_cols=1)

    # メンバー追加
    for row in rows:
        members.append(row[0])

    # --- setting からの情報 ---
    rows = safe_read_csv("setting/holiday_list.csv")
    rows = remove_empty_rows(rows)
    rows = normalize_rows(rows, expected_cols=3)

    # 休日追加
    for row in rows:
        try:
            holiday = Holiday()
            holiday.year = int(row[0])
            holiday.month = int(row[1])
            holiday.date = int(row[2])
        except ValueError:
            raise RuntimeError(
                f"[fatal] holiday_list.csv の値が整数ではありません: {row}"
            )


# ----------------------------------
def create_assign_info_list(
    duration_args: DurationArgs, holidays: list[Holiday]
) -> list[Info]:
    """
    入力した範囲のアサインリスト（infoの配列）を作成して返します
    """
    # エラーチェック
    if duration_args.start_year < 1 or duration_args.start_year > 9999:
        raise RuntimeError(f"[fatal] 開始年が不正です: {duration_args.start_year}")
    if duration_args.start_month < 1 or duration_args.start_month > 12:
        raise RuntimeError(f"[fatal] 開始月が不正です: {duration_args.start_month}")
    if duration_args.dulation_month < 1 or duration_args.dulation_month > 999:
        raise RuntimeError(f"[fatal] 期間が不正です: {duration_args.dulation_month}")
    if duration_args.interbal_week < 0 or duration_args.interbal_week > 999:
        raise RuntimeError(
            f"[fatal] 最小アサイン間隔が不正です: {duration_args.interbal_week}"
        )
    if duration_args.interbal_month < 1 or duration_args.interbal_month > 999:
        raise RuntimeError(
            f"[fatal] 最小日直アサイン間隔が不正です: {duration_args.interbal_month}"
        )

    # カレンダー作成
    cl = calendar.Calendar()

    infos = []
    month = duration_args.start_month
    year = duration_args.start_year
    idx_dates = 0
    for i in range(duration_args.dulation_month):

        # 月のカレンダーの取得 list[ list[ tuple[ int, int ] ] ]
        # https://docs.python.org/ja/3/library/calendar.html より
        # year 年 month 月の週のリストを返します。週は7つの日付の数字と曜日を表す数字のタプルからなるリストです。
        month_info = cl.monthdays2calendar(year, month)
        for week_info in month_info:
            for date_info in week_info:
                # 有効な日であれば追加
                if date_info[0] != 0:
                    # 月曜スタートを日曜スタートに変換
                    weekday_idx_start_from_sunday = (date_info[1] + 1) % 7

                    # 土日なら休日フラグをオンに
                    is_holiday = False
                    if (
                        weekday_idx_start_from_sunday == 0
                        or weekday_idx_start_from_sunday == 6
                    ):
                        is_holiday = True

                    # 追加休日なら休日フラグをオンに
                    for holiday in holidays:
                        if (
                            year == holiday.year
                            and month == holiday.month
                            and date_info[0] == holiday.date
                        ):
                            is_holiday = True
                            break

                    # リストに追加
                    info = Info(
                        idx_dates,
                        year,
                        month,
                        date_info[0],
                        weekday_idx_start_from_sunday,
                        is_holiday,
                    )
                    infos.append(info)
                    idx_dates += 1

        # 月のインクリメント
        month += 1
        if month > 12:
            year += 1
            month = 1

    return infos


# ----------------------------------
def output_assign_csv(infos: list[Info], members: list[str], filename: str):
    """
    計算結果をcsvとして出力します
    同時に問題がありそうなシフトにはワーニングを出します
    """
    # ディレクトリがなければ作成
    dirpath = os.path.dirname(filename)
    if dirpath and not os.path.exists(dirpath):
        os.makedirs(dirpath, exist_ok=True)

    # utf-8でcsv出力
    with open(filename, "w", encoding="utf_8_sig") as output_file:
        # csv.writerを生成
        writer = csv.writer(output_file, lineterminator="\n")

        # 変数の初期化
        is_dirty = False
        cur_month = 0
        output_row_date = ["", "", "", "", "", "", "", ""]
        output_row_night = ["当直", "", "", "", "", "", "", ""]
        output_row_day = ["日直", "", "", "", "", "", "", ""]

        # 日ごとにループ
        for info in infos:
            # 新しい月だった場合は新しいカレンダーを作ってバッファ初期化
            if info.get_month() != cur_month:
                # 記入中の配列に変更があった場合は残りを出力
                if is_dirty:
                    writer.writerow(output_row_date)
                    writer.writerow(output_row_day)
                    writer.writerow(output_row_night)
                    is_dirty = False
                # 月情報の更新
                writer.writerow([])
                writer.writerow(
                    [
                        str(info.get_year())
                        + "年 "
                        + str(info.get_month())
                        + "月のカレンダー"
                    ]
                )
                writer.writerow(["", "日", "月", "火", "水", "木", "金", "土"])
                cur_month = info.get_month()
                # 最初の一週間の情報を空白でリセット
                for i in range(7):
                    output_row_date[i + 1] = ""
                    output_row_night[i + 1] = ""
                    output_row_day[i + 1] = ""

            # シフトの値を記入
            output_row_date[info.get_weekday() + 1] = str(info.get_date())
            output_row_night[info.get_weekday() + 1] = info.get_assign_night()
            output_row_day[info.get_weekday() + 1] = info.get_assign_day()
            is_dirty = True
            # 日曜日まで来たら出力して次の週の情報を空白でリセット
            if info.get_weekday() == 6:
                writer.writerow(output_row_date)
                writer.writerow(output_row_day)
                writer.writerow(output_row_night)
                is_dirty = False
                for i in range(7):
                    output_row_date[i + 1] = ""
                    output_row_night[i + 1] = ""
                    output_row_day[i + 1] = ""

        # ループを抜けた後に記入中の配列に変更があった場合は残りを出力
        if is_dirty:
            writer.writerow(output_row_date)
            writer.writerow(output_row_day)
            writer.writerow(output_row_night)
            is_dirty = False

        # 作ったデータが適切か確認してみる + チェック結果出力
        writer.writerow([])
        writer.writerow(["まとめリスト"])
        writer.writerow(
            [
                "",
                "日",
                "月",
                "火",
                "水",
                "木",
                "金",
                "土",
                "日直数",
                "当直数",
                "明けなし当直数",
                "日直+当直+明けなし当直",
            ]
        )

        # メンバーごとにまとめを作る
        for member in members:
            assign_night_num = 0
            assign_day_num = 0
            assign_weekday_num = [0, 0, 0, 0, 0, 0, 0]
            interbal_week = 0
            interbal_month = 0
            is_last_akenasi = False
            akenasi_num = 0
            is_last_shumatu = False
            month_assigned = 0
            last_assigned_weekday = -1

            # 全日付でループ
            temp_month = -1
            for i, info in enumerate(infos):

                # 月が変わった場合
                if temp_month != info.get_month():
                    if temp_month > 0 and month_assigned < 2:
                        print(
                            "[Warning]",
                            member,
                            "さんの",
                            str(temp_month),
                            "月の勤務数が2回未満です",
                        )
                    # 更新
                    month_assigned = 0
                    temp_month = info.get_month()

                # 当直が入っていた
                if info.get_assign_night() == member:
                    # インターバルチェック
                    if interbal_week > 0:
                        print(
                            "[Warning]",
                            member,
                            "さんが",
                            str(info.get_year()),
                            "/",
                            str(info.get_month()),
                            "/",
                            str(info.get_date()),
                            "で6日以内に2回勤務が入っています",
                        )
                    # 明けなし当直チェック
                    is_akenasi_night = True
                    if i + 1 < len(infos):
                        if infos[i + 1].is_holiday():
                            is_akenasi_night = True
                        else:
                            is_akenasi_night = False
                    if is_akenasi_night:
                        if is_last_akenasi:
                            print(
                                "[Warning]",
                                member,
                                "さんが",
                                str(info.get_year()),
                                "/",
                                str(info.get_month()),
                                "/",
                                str(info.get_date()),
                                "に明けなし当直が連続で入っている可能性があります",
                            )
                        is_last_akenasi = True
                        akenasi_num += 1
                    else:
                        is_last_akenasi = False
                    # 週末チェック
                    if (
                        info.get_weekday() == 0
                        or info.get_weekday() == 5
                        or info.get_weekday() == 6
                    ):
                        if is_last_shumatu:
                            print(
                                "[Warning]",
                                member,
                                "さんが",
                                str(info.get_year()),
                                "/",
                                str(info.get_month()),
                                "/",
                                str(info.get_date()),
                                "に週末勤務が連続で入っています",
                            )
                        is_last_shumatu = True
                    else:
                        is_last_shumatu = False
                    # 月間チェック
                    if month_assigned >= 3:
                        print(
                            "[Warning]",
                            member,
                            "さんが",
                            str(info.get_year()),
                            "/",
                            str(info.get_month()),
                            "/",
                            str(info.get_date()),
                            "で月4回目の勤務が入っています",
                        )
                    # 連続曜日チェック
                    if last_assigned_weekday == info.get_weekday():
                        print(
                            "[Warning]",
                            member,
                            "さんが",
                            str(info.get_year()),
                            "/",
                            str(info.get_month()),
                            "/",
                            str(info.get_date()),
                            "で同じ曜日に2回連続で入っています",
                        )
                    last_assigned_weekday = info.get_weekday()
                    # ステ更新
                    assign_night_num += 1
                    assign_weekday_num[info.get_weekday()] += 1
                    interbal_week = 6
                    month_assigned += 1

                # 日直が入っていた
                if info.get_assign_day() == member:
                    # インターバルチェック
                    if interbal_week > 0:
                        print(
                            "[Warning]",
                            member,
                            "さんが",
                            str(info.get_year()),
                            "/",
                            str(info.get_month()),
                            "/",
                            str(info.get_date()),
                            "で6日以内に2回勤務が入っています",
                        )
                    if interbal_month > 0:
                        print(
                            "[Warning]",
                            member,
                            "さんが",
                            str(info.get_year()),
                            "/",
                            str(info.get_month()),
                            "/",
                            str(info.get_date()),
                            "で25日以内に日直が2回入っています",
                        )
                    # 月間チェック
                    if month_assigned >= 3:
                        print(
                            "[Warning]",
                            member,
                            "さんが",
                            str(info.get_year()),
                            "/",
                            str(info.get_month()),
                            "/",
                            str(info.get_date()),
                            "で月4回目の勤務が入っています",
                        )
                    # 連続曜日チェック
                    if last_assigned_weekday == info.get_weekday():
                        print(
                            "[Warning]",
                            member,
                            "さんが",
                            str(info.get_year()),
                            "/",
                            str(info.get_month()),
                            "/",
                            str(info.get_date()),
                            "で同じ曜日に2回連続で入っています",
                        )
                    last_assigned_weekday = info.get_weekday()
                    # ステ更新
                    assign_day_num += 1
                    assign_weekday_num[info.get_weekday()] += 1
                    interbal_week = 6
                    interbal_month = 25
                    month_assigned += 1

                # インターバル更新
                interbal_week -= 1
                interbal_month -= 1

            # チェック結果出力
            writer.writerow(
                [
                    member,
                    str(assign_weekday_num[0]),
                    str(assign_weekday_num[1]),
                    str(assign_weekday_num[2]),
                    str(assign_weekday_num[3]),
                    str(assign_weekday_num[4]),
                    str(assign_weekday_num[5]),
                    str(assign_weekday_num[6]),
                    str(assign_day_num),
                    str(assign_night_num),
                    str(akenasi_num),
                    str(assign_day_num + assign_night_num + akenasi_num),
                ]
            )

    print("[info] 計算結果を " + filename + " に出力しました")
    return