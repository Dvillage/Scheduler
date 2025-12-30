# ----------------------------------
# file  : calculator.py
# author: Yuji Demura
#
# スケジュールを計算
# MemberStateのリストからassign.Assignのリストを埋める
# ----------------------------------

# 外部モジュール
import random

# 内部モジュール
import assign_data
import member_data


# ----------------------------------
# 計算処理
def calc_core(
    assign_list: list[assign_data.Assign], member_list: list[member_data.MemberState]
) -> bool:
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
    result = True

    # ------------------メインループ（日付 i で回す）
    for i, assign in enumerate(assign_list):

        # この日が明けなし当直に該当するか
        is_akenasi_night = False
        if i + 1 < len(assign_list):
            # 翌日が休日の場合は明けなし当直
            if assign_list[i + 1].is_holiday():
                is_akenasi_night = True
            else:
                is_akenasi_night = False

        # ------------------もし休日ならこの日の日直を決める
        if assign.is_holiday():
            # ランダム性を持たせるため並べ替え（リスト順で損する人が出ないように）
            random.shuffle(member_states)

            # 比較用変数初期化
            min_assigned = 999
            min_assigned_sum = 999
            min_diff_assigned_weekday = 999
            predicted_assign_idx = -1

            # メンバーでループ
            for state in member_states:
                # インターバルチェック
                test = (interbal_week_set - state.interbal_week) - 7
                if state.interbal_week > 0 or state.interbal_month > 0 or test == 0:
                    continue

                # 最も日直のアサイン数の少ない人をぶちこむ
                if state.assigned_num[1] < min_assigned:
                    min_assigned = state.assigned_num[1]
                    min_assigned_sum = state.assigned_num[0] + state.assigned_num[1]
                    min_diff_assigned_weekday = state.diff_assigned_weekday(
                        assign.get_weekday()
                    )
                    predicted_assign_idx = state.idx
                # 同じ条件の人がいた場合は曜日の均等性で勝負
                elif state.assigned_num[1] == min_assigned:
                    if (
                        state.diff_assigned_weekday(assign.get_weekday())
                        < min_diff_assigned_weekday
                    ):
                        min_assigned = state.assigned_num[1]
                        min_assigned_sum = state.assigned_num[0] + state.assigned_num[1]
                        min_diff_assigned_weekday = state.diff_assigned_weekday(
                            assign.get_weekday()
                        )
                        predicted_assign_idx = state.idx
                    # さらに同じ条件の人がいた場合は当直と日直のアサイン合計値が少ない人をぶちこむ
                    elif (
                        state.diff_assigned_weekday(assign.get_weekday())
                        == min_diff_assigned_weekday
                    ):
                        if (
                            state.assigned_num[0] + state.assigned_num[1]
                            < min_assigned_sum
                        ):
                            min_assigned = state.assigned_num[1]
                            min_assigned_sum = (
                                state.assigned_num[0] + state.assigned_num[1]
                            )
                            min_diff_assigned_weekday = state.diff_assigned_weekday(
                                assign.get_weekday()
                            )
                            predicted_assign_idx = state.idx

            # アサインできる人がいなかったら強制終了
            if predicted_assign_idx < 0:
                print(
                    "[warning] 条件を満たす人を日直にアサインできませんでした（",
                    str(assign.get_year()),
                    "/",
                    str(assign.get_month()),
                    "/",
                    str(assign.get_date()) + " ）",
                )
                result = False
                break

            # アサインが決定したので各種値更新
            for state in member_states:
                if state.idx == predicted_assign_idx:
                    state.add_assign_day(assign.get_weekday())
                    break
            assign.set_assign_day(members[predicted_assign_idx])

        # ------------------インターバル情報更新
        for state in member_states:
            state.update_interbal()

    if result:
        print("[info] 計算が正しく終了しました")
    return result


# ----------------------------------
# ある日の当直を決める
def _calc_core_night(
    assign: assign_data.Assign, member_list: list[member_data.MemberState]
) -> bool:
    # ランダム性を持たせるため並べ替え（リスト順で損する人が出ないように）
    shuffled_member_list = member_list
    random.shuffle(shuffled_member_list)

    # 比較用変数初期化
    min_assigned = 999
    min_assigned_sum = 999
    min_diff_assigned_weekday = 999
    predicted_assign_idx = -1

    # メンバーでループ
    for state in shuffled_member_list:
        # インターバルチェック
        test = (interbal_week_set - state.interbal_week) - 7
        if state.interbal_week > 0 or test == 0:
            continue

        # 週末チェック
        if is_shumatu and state.is_last_shumatu:
            continue

        # 明けなし当直チェック
        akenasi_weight = 0
        if is_akenasi_night:
            # 明けなし当直は2回続けてはならない
            if state.is_last_akenasi:
                continue
            else:
                # 明けなしウエイトの設定
                akenasi_weight = state.akenasi_num

        # 当直と日直のアサイン合計値が少ない人をぶちこむ
        if (
            state.assigned_num[0] + akenasi_weight + state.assigned_num[1]
            < min_assigned_sum
        ):
            min_assigned = state.assigned_num[0] + akenasi_weight
            min_assigned_sum = (
                state.assigned_num[0] + akenasi_weight + state.assigned_num[1]
            )
            min_diff_assigned_weekday = state.diff_assigned_weekday(
                assign.get_weekday()
            )
            predicted_assign_idx = state.idx
        # 同じ条件の人がいた場合は曜日の均等性で勝負
        elif (
            state.assigned_num[0] + akenasi_weight + state.assigned_num[1]
            == min_assigned_sum
        ):
            if (
                state.diff_assigned_weekday(assign.get_weekday())
                < min_diff_assigned_weekday
            ):
                min_assigned = state.assigned_num[0] + akenasi_weight
                min_assigned_sum = (
                    state.assigned_num[0] + akenasi_weight + state.assigned_num[1]
                )
                min_diff_assigned_weekday = state.diff_assigned_weekday(
                    assign.get_weekday()
                )
                predicted_assign_idx = state.idx
            # さらに同じ条件の人がいた場合は最も当直のアサイン数が少ない人をぶちこむ
            elif (
                state.diff_assigned_weekday(assign.get_weekday())
                == min_diff_assigned_weekday
            ):
                if state.assigned_num[0] + akenasi_weight < min_assigned:
                    min_assigned = state.assigned_num[0] + akenasi_weight
                    min_assigned_sum = (
                        state.assigned_num[0] + akenasi_weight + state.assigned_num[1]
                    )
                    min_diff_assigned_weekday = state.diff_assigned_weekday(
                        assign.get_weekday()
                    )
                    predicted_assign_idx = state.idx

    # アサインできる人がいなかったら強制終了
    if predicted_assign_idx < 0:
        print(
            "[warning] 条件を満たす人を当直にアサインできませんでした（",
            str(assign.get_year()),
            "/",
            str(assign.get_month()),
            "/",
            str(assign.get_date()) + " ）",
        )
        result = False
        break

    # アサインが決定したので各種値更新
    for state in member_states:
        if state.idx == predicted_assign_idx:
            state.add_assign_night(assign.get_weekday(), is_akenasi_night)
            break
    assign.set_assign_night(members[predicted_assign_idx])
