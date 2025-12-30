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

        # 当直の計算
        result = _calc_core_night(assign, member_list)
        if result == False:
            break

        # 日直の計算

        # ------------------インターバル情報更新
        for member in member_list:
            member.update_interbal()

    if result:
        print("[info] 全ての日にアサインできました")
    return result


# ----------------------------------
# ある日の当直を決める
def _calc_core_night(
    assign: assign_data.Assign, member_list: list[member_data.MemberState]
) -> bool:
    # ランダム性を持たせるため並べ替え（リスト順で損する人が出ないように）
    shuffled_member_list = member_list.copy()
    random.shuffle(shuffled_member_list)

    # 比較用変数初期化
    min_assigned = 999
    min_assigned_sum = 999
    min_diff_assigned_weekday = 999
    predicted_assign_idx = -1

    # メンバーでループ
    for member in shuffled_member_list:
        # 当直に入ることができない人をはじく
        if member.is_allow_night == False:
            continue

        # インターバルチェック
        if member.interbal_assign > 0:
            continue

        # 当直と日直のアサイン合計値が少ない人をぶちこむ
        if member.assigned_num[0] + member.assigned_num[1] < min_assigned_sum:
            min_assigned = member.assigned_num[0]
            min_assigned_sum = member.assigned_num[0] + member.assigned_num[1]
            min_diff_assigned_weekday = member.diff_assigned_weekday(
                assign.get_weekday()
            )
            predicted_assign_idx = member.idx
        # 同じ条件の人がいた場合は曜日の均等性で勝負
        elif member.assigned_num[0] + member.assigned_num[1] == min_assigned_sum:
            if (
                member.diff_assigned_weekday(assign.get_weekday())
                < min_diff_assigned_weekday
            ):
                min_assigned = member.assigned_num[0]
                min_assigned_sum = member.assigned_num[0] + member.assigned_num[1]
                min_diff_assigned_weekday = member.diff_assigned_weekday(
                    assign.get_weekday()
                )
                predicted_assign_idx = member.idx
            # さらに同じ条件の人がいた場合は最も当直のアサイン数が少ない人をぶちこむ
            elif (
                member.diff_assigned_weekday(assign.get_weekday())
                == min_diff_assigned_weekday
            ):
                if member.assigned_num[0] < min_assigned:
                    min_assigned = member.assigned_num[0]
                    min_assigned_sum = member.assigned_num[0] + member.assigned_num[1]
                    min_diff_assigned_weekday = member.diff_assigned_weekday(
                        assign.get_weekday()
                    )
                    predicted_assign_idx = member.idx

    # アサインできる人がいなかったら強制終了
    if predicted_assign_idx < 0:
        print(
            "[info] 条件を満たす人を当直にアサインできませんでした（",
            str(assign.get_year()),
            "/",
            str(assign.get_month()),
            "/",
            str(assign.get_date()) + " ）",
        )
        return False

    # アサインが決定したので各種値更新
    for member in member_list:
        if member.idx == predicted_assign_idx:
            member.add_assign_night(assign.get_weekday())
            assign.set_assign_night(member.label)
            break

    # 成功
    return True
