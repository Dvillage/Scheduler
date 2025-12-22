# ----------------------------------
# file  : main.py
# author: Yuji Demura
#
# スケジュール作成ツールのスタートアップファイル
# ----------------------------------

# 内部モジュール
import interface
import assign
import calculator


# ----------------------------------
def main():
    print("++++++++++++++++++++++++")
    print("     Scheduler Tool     ")
    print("++++++++++++++++++++++++")

    # 情報の作成
    duration_args = assign.DurationArgs()
    members = []
    holidays = []
    assign.input_setting_csv(members, duration_args, holidays)
    infos = assign.create_assign_info_list(duration_args, holidays)

    # 計算
    print("[info] 計算方式: Sequential Filling")

    i = 1
    while 1:
        result = calculator.calc_with_sequential_filling(
            infos, members, duration_args.interbal_week, duration_args.interbal_month
        )
        if result:
            # 成功してcsv出力
            assign.output_assign_csv(infos, members, "out/schedule.csv")
            print("[info] " + str(i) + "回目 正常終了")
            break
        elif i >= 10000:
            # 失敗
            print("[error] リトライ数が上限に達したので強制終了します")
            break
        print("[info] 計算結果が得られなかったのでリトライします（" + str(i) + "）")
        i += 1


if __name__ == "__main__":

    app = interface.SchedulerApp()
    app.mainloop()

    try:
        main()
        print("正常終了")
    except Exception as e:
        print("[fatal] 予期せぬエラーが発生しました:", e)
        input("Enterキーで終了します...")
        raise
