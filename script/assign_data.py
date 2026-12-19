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
from datetime import date, timedelta
from itertools import groupby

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
        self, year: int, month: int, date: int, weekday: int, is_holiday: bool,
        *, holiday_streak: int = 0,
    ):
        self.__year = year
        self.__month = month
        self.__date = date
        self.__weekday = weekday
        self.__is_holiday = is_holiday
        self.__holiday_streak = holiday_streak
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

    def is_long_holiday(self, minimum: int) -> bool:
        return 0 < minimum <= self.__holiday_streak

    def is_akenashi(self) -> bool:
        return self.__is_akenashi

    def is_firstday(self) -> bool:
        return self.__is_firstday

    def get_assign_night(self) -> str:
        return self.__assign_night

    def get_assign_day(self) -> str:
        return self.__assign_day


# ----------------------------------
# カレンダーの対象期間と、連休判定に必要な祝日の範囲
def calendar_period(start_year: int, start_month: int, duration_month: int):
    start = date(start_year, start_month, 1)
    year, month = divmod(start_month + duration_month - 2, 12)
    end_year = start_year + year
    end_month = month + 1
    end = date(end_year, end_month, calendar.monthrange(end_year, end_month)[1])
    return start, end


def holiday_period(start: date, end: date, min_holiday_streak: int = 0):
    surrounding_days = min_holiday_streak - 1
    return (
        start - timedelta(days=max(1, surrounding_days)),
        end + timedelta(days=max(2, surrounding_days)),
    )


# ----------------------------------
# カレンダー（アサイン情報のリスト）を作成
def create_calendar(
    start: date, end: date, holidays: frozenset[date], min_holiday_streak: int = 0
) -> list[Assign]:
    def is_holiday(day):
        return day.weekday() >= 5 or day in holidays

    holiday_streaks = {}
    if min_holiday_streak:
        # 対象期間外に続く休日も含め、設定された最大日数まで連休を数える
        first, last = holiday_period(start, end, min_holiday_streak)
        dates = (first + timedelta(days=offset) for offset in range((last - first).days + 1))
        for is_holiday_group, group in groupby(dates, key=is_holiday):
            if is_holiday_group:
                run = list(group)
                count = min(len(run), min_holiday_streak)
                holiday_streaks.update((day, count) for day in run)

    assign_list = []
    day = start
    while day <= end:
        today_holiday = is_holiday(day)
        tomorrow_holiday = is_holiday(day + timedelta(days=1))
        assign = Assign(
            day.year, day.month, day.day, (day.weekday() + 1) % 7, today_holiday,
            holiday_streak=holiday_streaks.get(day, 0),
        )
        assign.set_is_akenashi(tomorrow_holiday)
        # 前後が平日で、ちょうど2日間続く休日の初日
        assign.set_is_firstday(
            today_holiday
            and tomorrow_holiday
            and not is_holiday(day - timedelta(days=1))
            and not is_holiday(day + timedelta(days=2))
        )
        assign_list.append(assign)
        day += timedelta(days=1)
    return assign_list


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
        # 土曜日まで来たら出力して次の週の情報を空白でリセット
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
            "日直+当直",
            "明けなし当直数",
            "2連休初日の明けなし当直数",
        ]
    )

    # メンバーごとにまとめを作る
    for member in member_list:
        assign_night_num = 0
        assign_day_num = 0
        assign_weekday_num = [0, 0, 0, 0, 0, 0, 0]
        last_assigned_weekday = -1
        is_last_akenasi = False
        akenasi_num = 0
        firstday_num = 0

        # 全日付でループ
        for assign in assign_list:
            # 当直が入っていた ----------------
            if assign.get_assign_night() == member.label:
                # 明けなし当直チェック
                if assign.is_akenashi():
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
                    if assign.is_firstday():
                        firstday_num += 1
                else:
                    is_last_akenasi = False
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

            # 日直が入っていた ----------------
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
                str(assign_day_num + assign_night_num),
                str(akenasi_num),
                str(firstday_num),
            ]
        )

    # 出力
    return rows
