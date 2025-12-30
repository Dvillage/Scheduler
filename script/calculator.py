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
    result = True

    # メインループ（日付で回す）
    for assign in assign_list:
        # 当直の計算 ------------------
        result = _calc_core_night(assign, member_list)
        if result == False:
            break

        # 日直の計算 ------------------
        result = _calc_core_day(assign, member_list)
        if result == False:
            break

        # インターバル情報更新 ------------------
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
    min_assigned_sum = 999  # 第一比較
    min_diff_assigned_weekday = 999  # 第二比較
    min_assigned_night = 999  # 第三比較
    predicted_assign_idx = -1

    # メンバーでループ
    for member in shuffled_member_list:
        # 優先度の調整につかう（負の値ならシフトに入りやすい）
        handicap_strong = 0
        handicap_weak = 0

        # 当直に入ることができない人をはじく
        if member.is_allow_night == False:
            continue

        # 2連休初日であれば、入ることができない人をはじく
        if assign.is_firstday() and member.is_allow_firstday == False:
            continue

        # インターバルチェック
        if member.interbal_assign > 0:
            continue

        # 今日が明けなしなら、ハンデに明けなし総数を追加（明けなし数をそろえたい）
        if assign.is_akenashi():
            handicap_weak += member.akenasi_num
            if member.is_last_akenasi:
                handicap_strong += 1  # 連続明けなしは強めのハンデ追加

        # 前回のアサインと同じ曜日なら強めのハンデ追加
        if member.last_weekday == assign.get_weekday():
            handicap_strong += 1

        # 2連休初日優先メンバーであれば、ある程度（度合いは適当）優先（かわいそうに）
        if assign.is_firstday() and member.is_prefer_firstday:
            handicap_weak -= 5

        # 判定に用いる指標を計算
        assigned_sum = member.assigned_num[0] + member.assigned_num[1] + handicap_strong
        diff_assigned_weekday = (
            member.diff_assigned_weekday(assign.get_weekday()) + handicap_weak
        )
        assigned_night = member.assigned_num[0]

        # 当直と日直のアサイン合計値が少ない人をぶちこむ
        if assigned_sum < min_assigned_sum:
            min_assigned_night = assigned_night
            min_assigned_sum = assigned_sum
            min_diff_assigned_weekday = diff_assigned_weekday
            predicted_assign_idx = member.idx
        # 同じ条件の人がいた場合は曜日の均等性で勝負
        elif assigned_sum == min_assigned_sum:
            if diff_assigned_weekday < min_diff_assigned_weekday:
                min_assigned_night = assigned_night
                min_assigned_sum = assigned_sum
                min_diff_assigned_weekday = diff_assigned_weekday
                predicted_assign_idx = member.idx
            # さらに同じ条件の人がいた場合は最も当直のアサイン数が少ない人をぶちこむ
            elif diff_assigned_weekday == min_diff_assigned_weekday:
                if assigned_night < min_assigned_night:
                    min_assigned_night = assigned_night
                    min_assigned_sum = assigned_sum
                    min_diff_assigned_weekday = diff_assigned_weekday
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
            member.add_assign_night(assign.get_weekday(), assign.is_akenashi())
            assign.set_assign_night(member.label)
            break

    # 成功
    return True


# ----------------------------------
# ある日の日直を決める
def _calc_core_day(
    assign: assign_data.Assign, member_list: list[member_data.MemberState]
) -> bool:
    # 日直が必要なのは休日のみ
    if not assign.is_holiday():
        return True

    # ランダム性を持たせるため並べ替え（リスト順で損する人が出ないように）
    shuffled_member_list = member_list.copy()
    random.shuffle(shuffled_member_list)

    # 比較用変数初期化
    min_assigned_sum = 999  # 第一比較
    min_assigned_day = 999  # 第二比較
    min_diff_assigned_weekday = 999  # 第三比較
    predicted_assign_idx = -1

    # メンバーでループ
    for member in shuffled_member_list:
        # 優先度の調整につかう（負の値ならシフトに入りやすい）
        handicap_strong = 0

        # インターバルチェック
        if member.interbal_assign > 0:
            continue
        if member.interbal_day_assign > 0:
            continue

        # 前回のアサインと同じ曜日なら強めのハンデ追加
        if member.last_weekday == assign.get_weekday():
            handicap_strong += 1

        # 判定に用いる指標を計算
        assigned_sum = member.assigned_num[0] + member.assigned_num[1] + handicap_strong
        assigned_day = member.assigned_num[1]
        diff_assigned_weekday = member.diff_assigned_weekday(assign.get_weekday())

        # 当直と日直のアサイン合計値が少ない人をぶちこむ
        if assigned_sum < min_assigned_sum:
            min_assigned_day = assigned_day
            min_assigned_sum = assigned_sum
            min_diff_assigned_weekday = diff_assigned_weekday
            predicted_assign_idx = member.idx
        # 同じ条件の人がいた場合は最も日直のアサイン数が少ない人をぶちこむ
        elif assigned_sum == min_assigned_sum:
            if assigned_day < min_assigned_day:
                min_assigned_day = assigned_day
                min_assigned_sum = assigned_sum
                min_diff_assigned_weekday = diff_assigned_weekday
                predicted_assign_idx = member.idx
            # さらに同じ条件の人がいた場合は曜日の均等性で勝負
            elif assigned_day == min_assigned_day:
                if diff_assigned_weekday < min_diff_assigned_weekday:
                    min_assigned_day = assigned_day
                    min_assigned_sum = assigned_sum
                    min_diff_assigned_weekday = diff_assigned_weekday
                    predicted_assign_idx = member.idx

    # アサインできる人がいなかったら強制終了
    if predicted_assign_idx < 0:
        print(
            "[info] 条件を満たす人を日直にアサインできませんでした（",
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
            member.add_assign_day(assign.get_weekday())
            assign.set_assign_day(member.label)
            break

    # 成功
    return True
