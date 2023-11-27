
# ----------------------------------
# file  : calculator.py
# author: Yuji Demura
#
# アサインデータを計算するメソッド
# ※ 命名規則として以下はややこしいので注意
# month  : 月
# date   : 日付
# weekday: 曜日（0-6 が 日-土）
# night  : 当直
# day    : 日直
# ----------------------------------

# 外部モジュール
import random
import pulp

# 内部モジュール
import assign

# ----------------------------------
def calc_with_sequential_filling( infos: list[ assign.Info ], members,\
    interbal_week_set: int, interbal_month_set: int ) -> bool:
    """
    条件を満たすように逐次的にスケジュールを埋めていく方法です
    条件を満たせなくなった場合はそこで計算を諦めます
    [絶対条件]
    ・すべての日に当直が1人必要
    ・すべての休日に日直が1人必要（平日は必要なし）
    ・x日以内の日直シフトは1回まで
    ・シフトはx日以上空けて設定する
    [できれば条件]
    ・全員のアサイン数の差は1以内にする
    ・入っている曜日の最大値と最小値の差は1以内にする（日直は例外）
    """

    class MemberState:
        """
        各メンバーが持っている情報をまとめたクラス

        idx                 : インデックス
        assigned_num        : アサイン数[ 当直, 日直 ]
        assigned_weekday_num: 平日の曜日ごとの合計アサイン数[ 日, 月, 火, 水, 木, 金, 土 ]（当直のみ）
        interbal_week       : 1週間いないのアサイン数制限（当直と日直両方）
        interbal_month      : 1月以内のアサイン数制限（日直のみ）
        is_last_akenasi     : 前回明けなし当直だったか
        akenasi_num         : 明けなし当直数
        is_last_shumatu     : 前回週末（金土日）担当だったか
        month_assigned      : その月のアサイン数
        """
        def __init__( self, idx: int, interbal_week_set: int, interbal_month_set: int ):
            self.idx                  = idx
            self.assigned_num         = [ 0, 0 ]
            self.assigned_weekday_num = [ 0, 0, 0, 0, 0, 0, 0 ]
            self.interbal_week        = -999
            self.interbal_month       = -999
            self.is_last_akenasi      = False
            self.akenasi_num          = 0
            self.is_last_shumatu      = False
            self.month_assigned       = 0

        # 入力された曜日と現在最小アサインの曜日の差を計算
        def diff_assigned_weekday( self, weekday: int ) -> int:
            min_assigned_weekday = 999
            for assigned in self.assigned_weekday_num:
                if ( assigned < min_assigned_weekday ):
                    min_assigned_weekday = assigned
            return self.assigned_weekday_num[ weekday ] - min_assigned_weekday

        # 当直にアサインされた
        def add_assign_night( self, weekday: int, is_akenasi: bool ):
            self.interbal_week  = interbal_week_set
            self.assigned_num[ 0 ] += 1
            self.assigned_weekday_num[ weekday ] += 1
            self.month_assigned += 1
            # 明けなしかどうかで処理分岐
            if ( is_akenasi ):
                self.is_last_akenasi = True
                self.akenasi_num += 1
            else:
                self.is_last_akenasi = False
            # 週末かどうかで処理分岐
            if ( weekday == 0 or weekday == 5 or weekday == 6 ):
                self.is_last_shumatu = True
            else:
                self.is_last_shumatu = False

        # 日直にアサインされた
        def add_assign_day( self, weekday: int ):
            self.interbal_week  = interbal_week_set
            self.interbal_month = interbal_month_set
            self.assigned_num[ 1 ] += 1
            self.assigned_weekday_num[ weekday ] += 1
            self.month_assigned += 1

        # インターバルの更新
        def update_interbal( self ):
            self.interbal_week  -= 1
            self.interbal_month -= 1

        # 月のアサイン数をリセット
        def reset_month_assigned( self ):
            self.month_assigned = 0


    # ------------------初期設定など
    result = True

    # メンバーの数だけ管理用インスタンスを用意
    member_states = []
    member_idx = 0
    for member in members:
        state = MemberState( member_idx, interbal_week_set, interbal_month_set )
        member_states.append( state )
        member_idx += 1

    # ------------------メインループ（日付 i で回す）
    temp_month = -1
    for i, info in enumerate( infos ):

        # 月が変わった場合
        if ( temp_month != info.get_month() ):
            # メンバーでループ
            for state in member_states:
                state.reset_month_assigned()
            # 更新
            temp_month = info.get_month()

        # この日が明けなし当直に該当するか
        is_akenasi_night = False
        if ( i + 1 < len( infos ) ):
            # 翌日が休日の場合は明けなし当直
            if ( infos[ i + 1 ].is_holiday() ):
                is_akenasi_night = True
            else:
                is_akenasi_night = False

        # この日が週末に該当するか
        is_shumatu = False
        if ( info.get_weekday() == 0 or info.get_weekday() == 5 or info.get_weekday() == 6 ):
            is_shumatu = True
        else:
            is_shumatu = False


        # ------------------この日の当直を決める
        # ランダム性を持たせるため並べ替え（リスト順で損する人が出ないように）
        random.shuffle( member_states )

        # 比較用変数初期化
        min_assigned              = 999
        min_assigned_sum          = 999
        min_diff_assigned_weekday = 999
        predicted_assign_idx      = -1

        # メンバーでループ
        for state in member_states:
            # インターバルチェック
            test = ( interbal_week_set - state.interbal_week ) - 7
            if ( state.interbal_week > 0 or test == 0 ):
                continue

            # 月に4回以上入らないように
            if ( state.month_assigned >= 3 ):
                continue

            # 週末チェック
            if ( is_shumatu and state.is_last_shumatu ):
                continue

            # 明けなし当直チェック
            akenasi_weight = 0
            if ( is_akenasi_night ):
                # 明けなし当直は2回続けてはならない
                if ( state.is_last_akenasi ):
                    continue
                else:
                    # 明けなしウエイトの設定
                    akenasi_weight = state.akenasi_num

            # 当直と日直のアサイン合計値が少ない人をぶちこむ
            if ( state.assigned_num[ 0 ] + akenasi_weight + state.assigned_num[ 1 ] < min_assigned_sum ):
                min_assigned = state.assigned_num[ 0 ] + akenasi_weight
                min_assigned_sum = state.assigned_num[ 0 ] + akenasi_weight + state.assigned_num[ 1 ]
                min_diff_assigned_weekday = state.diff_assigned_weekday( info.get_weekday() )
                predicted_assign_idx = state.idx
            # 同じ条件の人がいた場合は曜日の均等性で勝負
            elif ( state.assigned_num[ 0 ] + akenasi_weight + state.assigned_num[ 1 ] == min_assigned_sum ):
                if ( state.diff_assigned_weekday( info.get_weekday() ) < min_diff_assigned_weekday ):
                    min_assigned = state.assigned_num[ 0 ] + akenasi_weight
                    min_assigned_sum = state.assigned_num[ 0 ] + akenasi_weight + state.assigned_num[ 1 ]
                    min_diff_assigned_weekday = state.diff_assigned_weekday( info.get_weekday() )
                    predicted_assign_idx = state.idx
                # さらに同じ条件の人がいた場合は最も当直のアサイン数が少ない人をぶちこむ
                elif ( state.diff_assigned_weekday( info.get_weekday() ) == min_diff_assigned_weekday ):
                    if ( state.assigned_num[ 0 ] + akenasi_weight < min_assigned ):
                        min_assigned = state.assigned_num[ 0 ] + akenasi_weight
                        min_assigned_sum = state.assigned_num[ 0 ] + akenasi_weight + state.assigned_num[ 1 ]
                        min_diff_assigned_weekday = state.diff_assigned_weekday( info.get_weekday() )
                        predicted_assign_idx = state.idx

        # アサインできる人がいなかったら強制終了
        if ( predicted_assign_idx < 0 ):
            print( "[warning] 条件を満たす人を当直にアサインできませんでした（",\
                str( info.get_year() ), "/", str( info.get_month() ), "/", str( info.get_date() ) + " ）")
            result = False
            break

        # アサインが決定したので各種値更新
        for state in member_states:
            if ( state.idx == predicted_assign_idx ):
                state.add_assign_night( info.get_weekday(), is_akenasi_night )
                break
        info.set_assign_night( members[ predicted_assign_idx ] )


        # ------------------もし休日ならこの日の日直を決める
        if ( info.is_holiday() ):
            # ランダム性を持たせるため並べ替え（リスト順で損する人が出ないように）
            random.shuffle( member_states )

            # 比較用変数初期化
            min_assigned              = 999
            min_assigned_sum          = 999
            min_diff_assigned_weekday = 999
            predicted_assign_idx      = -1

            # メンバーでループ
            for state in member_states:
                # インターバルチェック
                test = ( interbal_week_set - state.interbal_week ) - 7
                if ( state.interbal_week > 0 or state.interbal_month > 0 or test == 0 ):
                    continue

                # 月に4回以上入らないように
                if ( state.month_assigned >= 3 ):
                    continue

                # 最も日直のアサイン数の少ない人をぶちこむ
                if ( state.assigned_num[ 1 ] < min_assigned ):
                    min_assigned = state.assigned_num[ 1 ]
                    min_assigned_sum = state.assigned_num[ 0 ] + state.assigned_num[ 1 ]
                    min_diff_assigned_weekday = state.diff_assigned_weekday( info.get_weekday() )
                    predicted_assign_idx = state.idx
                # 同じ条件の人がいた場合は曜日の均等性で勝負
                elif ( state.assigned_num[ 1 ] == min_assigned ):
                    if ( state.diff_assigned_weekday( info.get_weekday() ) < min_diff_assigned_weekday ):
                        min_assigned = state.assigned_num[ 1 ]
                        min_assigned_sum = state.assigned_num[ 0 ] + state.assigned_num[ 1 ]
                        min_diff_assigned_weekday = state.diff_assigned_weekday( info.get_weekday() )
                        predicted_assign_idx = state.idx
                    # さらに同じ条件の人がいた場合は当直と日直のアサイン合計値が少ない人をぶちこむ
                    elif ( state.diff_assigned_weekday( info.get_weekday() ) == min_diff_assigned_weekday ):
                        if ( state.assigned_num[ 0 ] + state.assigned_num[ 1 ] < min_assigned_sum ):
                            min_assigned = state.assigned_num[ 1 ]
                            min_assigned_sum = state.assigned_num[ 0 ] + state.assigned_num[ 1 ]
                            min_diff_assigned_weekday = state.diff_assigned_weekday( info.get_weekday() )
                            predicted_assign_idx = state.idx

            # アサインできる人がいなかったら強制終了
            if ( predicted_assign_idx < 0 ):
                print( "[warning] 条件を満たす人を日直にアサインできませんでした（",\
                   str( info.get_year() ), "/", str( info.get_month() ), "/", str( info.get_date() ) + " ）")
                result = False
                break

            # アサインが決定したので各種値更新
            for state in member_states:
                if ( state.idx == predicted_assign_idx ):
                    state.add_assign_day( info.get_weekday() )
                    break
            info.set_assign_day( members[ predicted_assign_idx ] )


        # ------------------インターバル情報更新
        for state in member_states:
            state.update_interbal()


    if ( result ):
        print( "[info] 計算が正しく終了しました" )
    return result


# ----------------------------------
def calc_with_combinatorial_optimization( infos: list[ assign.Info ], members, time_limit ) -> bool:
    """
    最適化問題を解くことでスケジュールを計算します（PuLPライブラリを使用）
    [目的関数]
    ・全員のアサイン数をなるべく同じにする
    [制約条件]
    ・すべての日に当直が1人必要
    ・すべての休日に日直が1人必要（平日は必要なし）
    ・7週間以内に同じ曜日にシフトが入らない
    ・30日以内のシフトは3回まで（日直は1回まで）
    ・シフトは6日以上空けて設定する
    """
    # ------------------初期設定など
    num_infos = len( infos )


    # ------------------最適化問題の生成
    lp_scheduling = pulp.LpProblem( "Scheduling", pulp.LpMinimize )


    # ------------------変数の設定
    print( "[info] 変数を設定しています" )
    # 当直の最大値/最大値/アサイン表
    max_assign_night = pulp.LpVariable( "Variable_max_assign_night", 0, num_infos, cat = pulp.LpInteger )
    min_assign_night = pulp.LpVariable( "Variable_min_assign_night", 0, num_infos, cat = pulp.LpInteger )
    assign_night = {}
    for member in members:
        for info in infos:
            idx = info.get_idx()
            assign_night[ member, idx ] =\
                pulp.LpVariable( "Variable_assign_night_{:}_{:})".format( member, idx ), cat = pulp.LpBinary )

    # 日直の最大値/最大値/アサイン表
    max_assign_day = pulp.LpVariable( "Variable_max_assign_day", 0, num_infos, cat = pulp.LpInteger )
    min_assign_day = pulp.LpVariable( "Variable_min_assign_day", 0, num_infos, cat = pulp.LpInteger )
    assign_day = {}
    for member in members:
        for info in infos:
            idx = info.get_idx()
            assign_day[ member, idx ] =\
                pulp.LpVariable( "Variable_assign_day_{:}_{:})".format( member, idx ), cat = pulp.LpBinary )

    # 各曜日の最大値/最小値
    max_assign_weekday = pulp.LpVariable( "Variable_max_assign_weekday", 0, num_infos, cat = pulp.LpInteger )
    min_assign_weekday = pulp.LpVariable( "Variable_min_assign_weekday", 0, num_infos, cat = pulp.LpInteger )


    # ------------------目標関数の設定
    print("[info] 目標関数を設定しています")
    lp_scheduling += ( max_assign_night + max_assign_day ) - ( min_assign_night + min_assign_day ), "Objective"


    # ------------------制約条件の設定
    print("[info] 制約条件を設定しています")
    # 日付に対する制約条件
    for info in infos:
        idx = info.get_idx()
        # 当直は毎日1人必要
        lp_scheduling += pulp.lpSum\
            ( assign_night[ member, idx ] for member in members ) == 1,\
            "Constraint_night_one_{:}".format( idx )
        # 日直は休日に1人/平日は必要なし
        if ( info.is_holiday() ):
            lp_scheduling += pulp.lpSum\
                ( assign_day[ member, idx ] for member in members ) == 1,\
                "Constraint_day_one_{:}".format( idx )
        else:
            lp_scheduling += pulp.lpSum\
                ( assign_day[ member, idx ] for member in members ) == 0,\
                "Constraint_day_zero_{:}".format( idx )

    # メンバーに対する制約条件
    for member in members:
        # 当直の数は最大値と最小値の間に
        lp_scheduling += pulp.lpSum\
            ( assign_night[ member, idx ] for idx in range( num_infos ) ) <= max_assign_night,\
            "Constraint_max_night_{:}".format( member )
        lp_scheduling += pulp.lpSum\
            ( assign_night[ member, idx ] for idx in range( num_infos ) ) >= min_assign_night,\
            "Constraint_min_night_{:}".format( member )
        # 日直の数は最大値と最小値の間に
        lp_scheduling += pulp.lpSum\
            ( assign_day[ member, idx ] for idx in range( num_infos ) ) <= max_assign_day,\
            "Constraint_max_day_{:}".format( member )
        lp_scheduling += pulp.lpSum\
            ( assign_day[ member, idx ] for idx in range( num_infos ) ) >= min_assign_day,\
            "Constraint_min_day_{:}".format( member )

        for info in infos:
            idx = info.get_idx()
            # 7週間以内に同じ曜日にシフトが入らないように
            if ( idx < num_infos - 49 ):
                lp_scheduling += pulp.lpSum\
                    ( assign_night[ member, idx + (i * 7) ] + assign_day[ member, idx + (i * 7) ] for i in range( 8 ) ) <= 1,\
                    "Constraint_con_weekday_{:}_{:}".format( member, idx )
            # 30日以内のシフトは3回以内に（日直は1回以内）
            if ( idx < num_infos - 30 ):
                lp_scheduling += pulp.lpSum\
                    ( assign_night[ member, idx + i ] + assign_day[ member, idx + i ] for i in range( 31 ) ) <= 3,\
                    "Constraint_con_month_{:}_{:}".format( member, idx )
                lp_scheduling += pulp.lpSum\
                    ( assign_day[ member, idx + i ] for i in range( 31 ) ) <= 1,\
                    "Constraint_con_day_month_{:}_{:}".format( member, idx )
            # シフトは最低6日空けるように
            if ( idx < num_infos - 6 ):
                lp_scheduling += pulp.lpSum\
                    (assign_night[ member, idx + i ] + assign_day[ member, idx + i ] for i in range( 7 )) <= 1,\
                    "Constraint_con_{:}_{:}".format( member, idx )


    # ------------------問題を解く
    print( "[info] 計算を開始します（" + str( time_limit ) + "秒でタイムアウト）")
    solver = pulp.PULP_CBC_CMD( timeLimit = time_limit )
    status = lp_scheduling.solve( solver )

    print( "[info] 最終ステータス: ", pulp.LpStatus[ status ] )
    if ( status != 1 ):
        print( "[Error] 計算に失敗しました" )
        return False

    # 結果をまとめてreturn
    print( "[info] 計算が正しく終了しました" )
    for info in infos:
        idx = info.get_idx()
        for member in members:
            if ( pulp.value( assign_night[ member, idx ] ) == True ):
                info.set_assign_night( member )
            if ( pulp.value( assign_day[ member, idx ] ) == True ):
                info.set_assign_day( member )
    return True