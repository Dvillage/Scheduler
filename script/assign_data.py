# ----------------------------------
# file  : assign_data.py
# author: Yuji Demura
#
# アサインリスト（カレンダー）管理
# month  : 月
# date   : 日付
# weekday: 曜日（0-6 が 日-土）
# night  : 当直
# day    : 日直
# ----------------------------------

# 外部モジュール
import calendar

# 内部モジュール
import member_data


# ----------------------------------
# ある一日のアサイン情報
class Assign:
    """
    __year        : 年
    __month       : 月
    __date        : 日
    __weekday     : 曜日
    __is_holiday  : 休(祝)日か
    __is_akenashi : 明けなし当直か（次の日が休日）
    __is_firstday : 2連休初日か（より凶悪な明けなし当直）
    __assign_night: 当直にアサインされている人物
    __assign_day  : 日直にアサインされている人物
    """

    # ----------------------------------
    # 初期化
    def __init__(
        self, year: int, month: int, date: int, weekday: int, is_holiday: bool
    ):
        self.__year = year
        self.__month = month
        self.__date = date
        self.__weekday = weekday
        self.__is_holiday = is_holiday
        self.__is_akenashi = False
        self.__is_firstday = False
        self.__assign_night = "-"
        self.__assign_day = "-"

    # ----------------------------------
    # setter
    def set_assign_night(self, assign_night: str):
        self.__assign_night = assign_night

    def set_assign_day(self, assign_day: str):
        self.__assign_day = assign_day

    def set_is_akenashi(self, is_akenashi: bool):
        self.__is_akenashi = is_akenashi

    def set_is_firstday(self, is_firstday: bool):
        self.__is_firstday = is_firstday

    # ----------------------------------
    # getter
    def get_year(self) -> int:
        return self.__year

    def get_month(self) -> int:
        return self.__month

    def get_date(self) -> int:
        return self.__date

    def get_weekday(self) -> int:
        return self.__weekday

    def is_holiday(self) -> bool:
        return self.__is_holiday

    def is_akenashi(self) -> bool:
        return self.__is_akenashi

    def is_firstday(self) -> bool:
        return self.__is_firstday

    def get_assign_night(self) -> str:
        return self.__assign_night

    def get_assign_day(self) -> str:
        return self.__assign_day


# ----------------------------------
# カレンダー（アサイン情報のリスト）を作成
def create_calendar(
    start_year: int, start_month: int, duration_month: int
) -> list[Assign]:
    # カレンダー作成
    assign_list: list[Assign] = []
    cl = calendar.Calendar()

    # 明けなし当直を正しく判定するために、範囲外の前後の月も読み込む
    scan_duration = duration_month + 2
    scan_month = start_month - 1
    scan_year = start_year
    if scan_month < 1:
        scan_year -= 1
        scan_month += 12

    # step1: まずは全区間のカレンダーを読み込んでたたき台をつくる ----------------
    for _ in range(scan_duration):
        # 月のカレンダーの取得 list[ list[ tuple[ int, int ] ] ]
        # https://docs.python.org/ja/3/library/calendar.html より
        # year 年 month 月の週のリストを返します。週は7つの日付の数字と曜日を表す数字のタプルからなるリストです。
        month_info = cl.monthdays2calendar(scan_year, scan_month)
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

                    # 追加休日なら休日フラグをオンに（まだ未実装なので指摘しないで）
                    # for holiday in holidays:
                    #    if (
                    #        year == holiday.year
                    #        and month == holiday.month
                    #        and date_info[0] == holiday.date
                    #    ):
                    #        is_holiday = True
                    #        break

                    # リストに追加
                    assign = Assign(
                        scan_year,
                        scan_month,
                        date_info[0],
                        weekday_idx_start_from_sunday,
                        is_holiday,
                    )
                    assign_list.append(assign)

        # 月のインクリメント
        scan_month += 1
        if scan_month > 12:
            scan_year += 1
            scan_month = 1

    # step2: 前後の日を使用して判定を行い、本来の範囲外の要素を除外したリストを返す ----------------
    n = len(assign_list)
    # 明けなしと2連休初日判定
    for i, assign in enumerate(assign_list):
        kyou_is_yasumi = assign.is_holiday()
        next_is_yasumi = i + 1 < n and assign_list[i + 1].is_holiday()
        prev_is_heijitsu = i > 0 and not assign_list[i - 1].is_holiday()
        next2_is_heijitsu = i + 2 < n and not assign_list[i + 2].is_holiday()
        assign.set_is_akenashi(
            # 明日が休みであれば明けなしである
            next_is_yasumi
        )
        assign.set_is_firstday(
            # 昨日平日、今日休み、明日休み、明後日平日、が2連休初日の条件
            prev_is_heijitsu
            and kyou_is_yasumi
            and next_is_yasumi
            and next2_is_heijitsu
        )

    # 本来の期間だけに絞り込む
    filtered: list[Assign] = []
    cur_year = start_year
    cur_month = start_month
    valid_months = []
    for _ in range(duration_month):
        valid_months.append((cur_year, cur_month))
        cur_month += 1
        if cur_month > 12:
            cur_month = 1
            cur_year += 1
    for assign in assign_list:
        if (assign.get_year(), assign.get_month()) in valid_months:
            filtered.append(assign)

    return filtered


# ----------------------------------
# 計算結果を集計して出力用データに変換
def create_output_data(
    assign_list: list[Assign], member_list: list[member_data.MemberState]
) -> list[list[str]]:
    # 変数の初期化
    rows: list[list[str]] = []
    is_dirty = False
    cur_month = 0
    row_date = ["", "", "", "", "", "", "", ""]
    row_night = ["当直", "", "", "", "", "", "", ""]
    row_day = ["日直", "", "", "", "", "", "", ""]

    # 日ごとにループ
    for assign in assign_list:
        # 新しい月だった場合は新しいカレンダーを作ってバッファ初期化
        if assign.get_month() != cur_month:
            # 記入中の配列に変更があった場合は残りを出力
            if is_dirty:
                rows.append(row_date.copy())
                rows.append(row_day.copy())
                rows.append(row_night.copy())
                is_dirty = False
            # 月情報の更新
            rows.append([])
            rows.append(
                [
                    str(assign.get_year())
                    + "年 "
                    + str(assign.get_month())
                    + "月のカレンダー"
                ]
            )
            rows.append(["", "日", "月", "火", "水", "木", "金", "土"])
            cur_month = assign.get_month()
            # 最初の一週間の情報を空白でリセット
            for i in range(7):
                row_date[i + 1] = ""
                row_night[i + 1] = ""
                row_day[i + 1] = ""

        # シフトの値を記入
        row_date[assign.get_weekday() + 1] = str(assign.get_date())
        row_night[assign.get_weekday() + 1] = assign.get_assign_night()
        row_day[assign.get_weekday() + 1] = assign.get_assign_day()
        is_dirty = True
        # 日曜日まで来たら出力して次の週の情報を空白でリセット
        if assign.get_weekday() == 6:
            rows.append(row_date.copy())
            rows.append(row_day.copy())
            rows.append(row_night.copy())
            is_dirty = False
            for i in range(7):
                row_date[i + 1] = ""
                row_night[i + 1] = ""
                row_day[i + 1] = ""

    # ループを抜けた後に記入中の配列に変更があった場合は残りを出力
    if is_dirty:
        rows.append(row_date.copy())
        rows.append(row_day.copy())
        rows.append(row_night.copy())
        is_dirty = False

    # 作ったデータが適切か確認してみる + チェック結果出力
    rows.append([])
    rows.append(["まとめリスト"])
    rows.append(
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
    for member in member_list:
        assign_night_num = 0
        assign_day_num = 0
        assign_weekday_num = [0, 0, 0, 0, 0, 0, 0]
        is_last_akenasi = False
        akenasi_num = 0
        is_last_shumatu = False
        last_assigned_weekday = -1

        # 全日付でループ
        for i, assign in enumerate(assign_list):
            # 当直が入っていた
            if assign.get_assign_night() == member.label:
                # 明けなし当直チェック
                is_akenasi_night = True
                if i + 1 < len(assign_list):
                    if assign_list[i + 1].is_holiday():
                        is_akenasi_night = True
                    else:
                        is_akenasi_night = False
                if is_akenasi_night:
                    if is_last_akenasi:
                        print(
                            "[Warning]",
                            member.label,
                            "さんが",
                            str(assign.get_year()),
                            "/",
                            str(assign.get_month()),
                            "/",
                            str(assign.get_date()),
                            "に明けなし当直が連続で入っている可能性があります",
                        )
                    is_last_akenasi = True
                    akenasi_num += 1
                else:
                    is_last_akenasi = False
                # 週末チェック
                if (
                    assign.get_weekday() == 0
                    or assign.get_weekday() == 5
                    or assign.get_weekday() == 6
                ):
                    if is_last_shumatu:
                        print(
                            "[Warning]",
                            member.label,
                            "さんが",
                            str(assign.get_year()),
                            "/",
                            str(assign.get_month()),
                            "/",
                            str(assign.get_date()),
                            "に週末勤務が連続で入っています",
                        )
                    is_last_shumatu = True
                else:
                    is_last_shumatu = False
                # 連続曜日チェック
                if last_assigned_weekday == assign.get_weekday():
                    print(
                        "[Warning]",
                        member.label,
                        "さんが",
                        str(assign.get_year()),
                        "/",
                        str(assign.get_month()),
                        "/",
                        str(assign.get_date()),
                        "で同じ曜日に2回連続で入っています",
                    )
                last_assigned_weekday = assign.get_weekday()
                # ステ更新
                assign_night_num += 1
                assign_weekday_num[assign.get_weekday()] += 1

            # 日直が入っていた
            if assign.get_assign_day() == member.label:
                # 連続曜日チェック
                if last_assigned_weekday == assign.get_weekday():
                    print(
                        "[Warning]",
                        member.label,
                        "さんが",
                        str(assign.get_year()),
                        "/",
                        str(assign.get_month()),
                        "/",
                        str(assign.get_date()),
                        "で同じ曜日に2回連続で入っています",
                    )
                last_assigned_weekday = assign.get_weekday()
                # ステ更新
                assign_day_num += 1
                assign_weekday_num[assign.get_weekday()] += 1

        # チェック結果出力
        rows.append(
            [
                member.label + (f" [{member.type_label}]" if member.type_label else ""),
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

    # 出力
    return rows
