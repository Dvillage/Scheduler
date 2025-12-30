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

        # 計算に使用するデータ
        self.assigned_num = [0, 0]
        self.assigned_weekday_num = [0, 0, 0, 0, 0, 0, 0]
        self.interbal_assign = -999
        self.interbal_day_assign = -999
        self.last_weekday = -1
        self.akenasi_num = 0
        self.is_last_akenasi = False

    # ----------------------------------
    # 入力された曜日と現在最小アサインの曜日の差を計算
    def diff_assigned_weekday(self, weekday: int) -> int:
        min_assigned_weekday = 999
        for assigned in self.assigned_weekday_num:
            if assigned < min_assigned_weekday:
                min_assigned_weekday = assigned
        return self.assigned_weekday_num[weekday] - min_assigned_weekday

    # ----------------------------------
    # 当直にアサインされた
    def add_assign_night(self, weekday: int, is_akenashi: bool):
        self.interbal_assign = self.min_assign
        self.assigned_num[0] += 1
        self.assigned_weekday_num[weekday] += 1
        self.last_weekday = weekday
        if is_akenashi:
            self.akenasi_num += 1
            self.is_last_akenasi = True
        else:
            self.is_last_akenasi = False

    # ----------------------------------
    # 日直にアサインされた
    def add_assign_day(self, weekday: int):
        self.interbal_assign = self.min_assign
        self.interbal_day_assign = self.min_day_assign
        self.assigned_num[1] += 1
        self.assigned_weekday_num[weekday] += 1
        self.last_weekday = weekday

    # ----------------------------------
    # インターバルの更新
    def update_interbal(self):
        self.interbal_assign -= 1
        self.interbal_day_assign -= 1
