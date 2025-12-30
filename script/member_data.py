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
    idx                 : インデックス
    assigned_num        : アサイン数[ 当直, 日直 ]
    assigned_weekday_num: 平日の曜日ごとの合計アサイン数[ 日, 月, 火, 水, 木, 金, 土 ]（当直のみ）
    interbal_week       : 1週間いないのアサイン数制限（当直と日直両方）
    interbal_month      : 1月以内のアサイン数制限（日直のみ）
    is_last_akenasi     : 前回明けなし当直だったか
    akenasi_num         : 明けなし当直数
    is_last_shumatu     : 前回週末（金土日）担当だったか
    """

    # ----------------------------------
    # 初期化
    def __init__(
        self,
        label: str,
        idx: int,
        type_idx: int,
        min_assign: int,
        min_day_assign: int,
        is_allow_night: bool,
        is_allow_firstday: bool,
        is_prefer_firstday: bool,
    ):
        # メンバー情報
        self.label = label
        self.idx = idx
        self.type_idx = type_idx
        self.__min_assign = min_assign
        self.__min_day_assign = min_day_assign
        self.is_allow_night = is_allow_night
        self.is_allow_firstday = is_allow_firstday
        self.is_prefer_firstday = is_prefer_firstday

        # 計算に使用するデータ
        self.assigned_num = [0, 0]
        self.assigned_weekday_num = [0, 0, 0, 0, 0, 0, 0]
        self.interbal_assign = -999
        self.interbal_day_assign = -999
        self.is_last_akenasi = False
        self.akenasi_num = 0
        self.is_last_shumatu = False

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
    def add_assign_night(self, weekday: int, is_akenasi: bool):
        self.interbal_assign = self.__min_assign
        self.assigned_num[0] += 1
        self.assigned_weekday_num[weekday] += 1
        # 明けなしかどうかで処理分岐
        if is_akenasi:
            self.is_last_akenasi = True
            self.akenasi_num += 1
        else:
            self.is_last_akenasi = False
        # 週末かどうかで処理分岐
        if weekday == 0 or weekday == 5 or weekday == 6:
            self.is_last_shumatu = True
        else:
            self.is_last_shumatu = False

    # ----------------------------------
    # 日直にアサインされた
    def add_assign_day(self, weekday: int):
        self.interbal_assign = self.__min_assign
        self.interbal_day_assign = self.__min_day_assign
        self.assigned_num[1] += 1
        self.assigned_weekday_num[weekday] += 1

    # ----------------------------------
    # インターバルの更新
    def update_interbal(self):
        self.interbal_assign -= 1
        self.interbal_day_assign -= 1
