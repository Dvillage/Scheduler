# ----------------------------------
# file  : main.py
# author: Yuji Demura
#
# スケジュール作成ツールのスタートアップファイル
# ----------------------------------

# 内部モジュール
import interface


# ----------------------------------
# エントリポイント
if __name__ == "__main__":
    app = interface.SchedulerApp()
    app.mainloop()
