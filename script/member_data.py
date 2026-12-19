# ----------------------------------
# file  : member_data.py
# author: Yuji Demura
#
# メンバー管理
# ----------------------------------


# ----------------------------------
# 計算に使用するメンバー情報
class MemberState:
    """
    label               : 名前
    type_label          : タイプ名
    idx                 : 識別インデックス（ユニークなら連番でなくても動作）
    min_assign          : 最小アサイン間隔
    min_day_assign      : 最小日直アサイン間隔
    is_allow_night      : 当直アサイン可能
    is_allow_firstday   : 2連休初日当直可
    is_prefer_firstday  : 2連休初日当直推奨
    """

    # ----------------------------------
    # 初期化
    def __init__(
        self,
        label: str,
        type_label: str,
        idx: int,
        min_assign: int,
        min_day_assign: int,
        is_allow_night: bool,
        is_allow_firstday: bool,
        is_prefer_firstday: bool,
        *,
        monthly_day_count: int | None = None,
        monthly_night_count: int | None = None,
        night_excluded_weekdays: frozenset[int] = frozenset(),
        min_holiday_streak: int = 0,
        allow_night_before_holiday: bool = False,
    ):
        # メンバー情報
        self.label = label
        self.type_label = type_label
        self.idx = idx
        self.min_assign = min_assign
        self.min_day_assign = min_day_assign
        self.is_allow_night = is_allow_night
        self.is_allow_firstday = is_allow_firstday
        self.is_prefer_firstday = is_prefer_firstday
        self.monthly_day_count = monthly_day_count
        self.monthly_night_count = monthly_night_count
        self.night_excluded_weekdays = night_excluded_weekdays
        self.min_holiday_streak = min_holiday_streak
        self.allow_night_before_holiday = allow_night_before_holiday

        # 計算中の集計と直近の勤務日
        self.assigned_num = [0, 0]  # 当直、日直の順
        self.assigned_weekday_num = [0] * 7
        self.last_assign = None
        self.last_day_assign = None
        self.last_weekday = -1
        self.akenasi_num = 0
        self.is_last_akenasi = False

    def diff_assigned_weekday(self, weekday: int) -> int:
        return self.assigned_weekday_num[weekday] - min(self.assigned_weekday_num)

    def can_work(self, day_number: int) -> bool:
        return self.last_assign is None or day_number - self.last_assign >= self.min_assign

    def can_work_day(self, day_number: int) -> bool:
        return (
            self.last_day_assign is None
            or day_number - self.last_day_assign >= self.min_day_assign
        )

    # 勤務を追加する。探索で取り消せるよう、直近の勤務情報を返す
    def add_assignment(self, day_number: int, weekday: int, is_day: bool, is_akenashi: bool):
        previous = (
            self.last_assign, self.last_day_assign, self.last_weekday, self.is_last_akenasi
        )
        self.last_assign = day_number
        self.last_weekday = weekday
        self.assigned_num[is_day] += 1
        self.assigned_weekday_num[weekday] += 1
        if is_day:
            self.last_day_assign = day_number
        else:
            self.is_last_akenasi = is_akenashi
            self.akenasi_num += int(is_akenashi)
        return previous

    def undo_assignment(self, weekday: int, is_day: bool, is_akenashi: bool, previous):
        self.last_assign, self.last_day_assign, self.last_weekday, self.is_last_akenasi = previous
        self.assigned_num[is_day] -= 1
        self.assigned_weekday_num[weekday] -= 1
        if not is_day:
            self.akenasi_num -= int(is_akenashi)
