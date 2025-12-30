# ----------------------------------
# file  : interface.py
# author: Yuji Demura
#
# ツールのインターフェース
# SchedulerAppが本体
# ----------------------------------

# 外部モジュール
import os
import tkinter as tk
from tkinter import ttk  # ttkは見た目と機能を改善したもの
from tkinter import messagebox
from datetime import datetime  # 今年が何年か取得

# 内部モジュール
import csv_util
import assign_data
import member_data
import calculator

# 定数など
APP_NAME = "Scheduler Tool"
SAVE_FILE_NAME = "setting/save.csv"
HOLIDAY_FILE_NAME = "setting/syukujitsu.csv"
OUTPUT_FILE_NAME = "out/schedule.csv"
BASE_PARAM0 = "開始年（~2999）"
BASE_PARAM1 = "開始月（1~12）"
BASE_PARAM2 = "何ヶ月分作るか（1~24）"
TYPE_PARAM0 = "タイプ名（あれば）"
TYPE_PARAM1 = "人数"
TYPE_PARAM2 = "最小アサイン間隔"
TYPE_PARAM3 = "最小日直アサイン間隔"
TYPE_PARAM4 = "当直アサイン可"
TYPE_PARAM5 = "2連休初日当直可"
TYPE_PARAM6 = "2連休初日当直優先"


# ----------------------------------
# 基本設定フレーム
class _BaseSettingFlame(ttk.LabelFrame):
    # ----------------------------------
    # 初期化
    def __init__(self, master: ttk.LabelFrame):
        super().__init__(master, text="")

        # 開始年
        now = datetime.now()
        self.start_year = tk.IntVar(value=now.year)
        ttk.Label(self, text=BASE_PARAM0).grid(row=0, column=0, sticky="w")
        ttk.Spinbox(
            self,
            increment=1,
            from_=now.year,
            to=2999,
            textvariable=self.start_year,
            width=10,
            state="readonly",
        ).grid(row=0, column=1)

        # 開始月
        self.start_month = tk.IntVar(value=now.month)
        ttk.Label(self, text=BASE_PARAM1).grid(row=1, column=0, sticky="w")
        ttk.Spinbox(
            self,
            increment=1,
            from_=1,
            to=12,
            textvariable=self.start_month,
            width=10,
            state="readonly",
        ).grid(row=1, column=1)

        # 期間
        self.duration_month = tk.IntVar(value=6)
        ttk.Label(self, text=BASE_PARAM2).grid(row=2, column=0, sticky="w")
        ttk.Spinbox(
            self,
            increment=1,
            from_=1,
            to=24,
            textvariable=self.duration_month,
            width=10,
            state="readonly",
        ).grid(row=2, column=1)


# ----------------------------------
# タイプ設定フレーム
class _TypeSettingFrame(ttk.LabelFrame):
    # ----------------------------------
    # 初期化
    def __init__(self, master: ttk.LabelFrame, type_name: str):
        super().__init__(master, text=type_name)

        __row = 0

        # タイプ名設定
        self.label = tk.StringVar(value="")
        ttk.Label(self, text=TYPE_PARAM0).grid(row=__row, column=0, sticky="w")
        self.en_label = ttk.Entry(self, textvariable=self.label, width=10)
        self.en_label.grid(row=__row, column=1)
        __row += 1

        # 人数指定
        self.member_count = tk.IntVar(value=10)
        ttk.Label(self, text=TYPE_PARAM1).grid(row=__row, column=0, sticky="w")
        self.en_member_count = ttk.Spinbox(
            self,
            increment=1,
            from_=1,
            to=99,
            textvariable=self.member_count,
            width=8,
            state="readonly",
        )
        self.en_member_count.grid(row=__row, column=1)
        __row += 1

        # アサイン間隔
        self.min_assign = tk.IntVar(value=5)
        ttk.Label(self, text=TYPE_PARAM2).grid(row=__row, column=0, sticky="w")
        ttk.Spinbox(
            self,
            increment=1,
            from_=1,
            to=30,
            textvariable=self.min_assign,
            width=8,
            state="readonly",
        ).grid(row=__row, column=1)
        __row += 1

        # 日直アサイン間隔
        self.min_day_assign = tk.IntVar(value=15)
        ttk.Label(self, text=TYPE_PARAM3).grid(row=__row, column=0, sticky="w")
        ttk.Spinbox(
            self,
            increment=1,
            from_=1,
            to=30,
            textvariable=self.min_day_assign,
            width=8,
            state="readonly",
        ).grid(row=__row, column=1)
        __row += 1

        # 当直アサイン
        self.is_allow_night = tk.BooleanVar(value=True)
        self.cb_allow_night = ttk.Checkbutton(
            self, text=TYPE_PARAM4, variable=self.is_allow_night
        )
        self.cb_allow_night.grid(row=__row, column=0, columnspan=2, sticky="w")
        self.is_allow_night.trace_add("write", lambda *args: self.__on_bool_change())
        __row += 1

        # 2連休初日当直
        self.is_allow_firstday = tk.BooleanVar(value=True)
        self.cb_allow_firstday = ttk.Checkbutton(
            self, text=TYPE_PARAM5, variable=self.is_allow_firstday
        )
        self.cb_allow_firstday.grid(row=__row, column=0, columnspan=2, sticky="w")
        self.is_allow_firstday.trace_add("write", lambda *args: self.__on_bool_change())
        __row += 1

        # 2連休初日当直優先
        self.is_prefer_firstday = tk.BooleanVar(value=False)
        self.cb_prefer_firstday = ttk.Checkbutton(
            self, text=TYPE_PARAM6, variable=self.is_prefer_firstday
        )
        self.cb_prefer_firstday.grid(row=__row, column=0, columnspan=2, sticky="w")
        self.is_prefer_firstday.trace_add(
            "write", lambda *args: self.__on_bool_change()
        )
        __row += 1

        # 初回ステート更新
        self.__on_bool_change()

    # ----------------------------------
    # ステート更新（bool）
    def __on_bool_change(self):
        if self.is_allow_night.get():
            # 当直に入ることができる
            self.cb_allow_firstday.state(["!disabled"])
            if self.is_allow_firstday.get():
                # 2連休初日当直に入ることができる
                self.cb_prefer_firstday.state(["!disabled"])
            else:
                # 2連休初日当直には入ることはできない
                self.cb_prefer_firstday.state(["disabled"])
        else:
            # 当直に入ることができない
            self.cb_allow_firstday.state(["disabled"])
            self.cb_prefer_firstday.state(["disabled"])


# ----------------------------------
# メイン処理
class SchedulerApp(tk.Tk):
    # ----------------------------------
    # 初期化
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.iconbitmap("setting/Scheduler.ico")
        self.resizable(width=False, height=False)

        # --- 基本設定フレーム ---
        self.base_frame = ttk.LabelFrame(self, text="基本設定")
        self.base_frame.pack(padx=10, pady=10, fill="both", expand=True)
        # 基本設定
        self.base_setting_frame = _BaseSettingFlame(self.base_frame)
        self.base_setting_frame.grid(row=0, column=0, padx=10, pady=10)

        # --- タイプ設定フレーム ---
        self.type_frame = ttk.LabelFrame(self, text="タイプ設定")
        self.type_frame.pack(padx=10, pady=10, fill="both", expand=True)
        # タイプ設定を保持する配列
        self.type_setting_frames: list[_TypeSettingFrame] = []
        # タイプ増減ボタン
        type_btn_frame = ttk.Frame(self.type_frame)
        type_btn_frame.grid(row=0, column=0, padx=2)
        ttk.Button(type_btn_frame, text="タイプ追加", command=self.__add_type).grid(
            row=0, column=0
        )
        ttk.Button(type_btn_frame, text="タイプ削除", command=self.__remove_type).grid(
            row=0, column=1
        )

        # --- メンバー設定フレーム ---
        self.member_frame = ttk.LabelFrame(self, text="メンバー一覧")
        self.member_frame.pack(padx=10, pady=10, fill="both", expand=True)

        # メンバーリスト
        self.member_label_listbox = tk.Listbox(self.member_frame, height=20)
        self.member_label_listbox.pack(
            side="left", fill="both", expand=True, padx=10, pady=10
        )

        # スクロールバー
        self.member_scrollbar = ttk.Scrollbar(self.member_frame, orient="vertical")
        self.member_scrollbar.pack(side="left", fill="y")
        self.member_label_listbox.config(yscrollcommand=self.member_scrollbar.set)
        self.member_scrollbar.config(command=self.member_label_listbox.yview)

        # --- 実行ボタンフレーム ---
        self.button_frame = ttk.LabelFrame(self, text="")
        self.button_frame.pack(padx=10, pady=10, fill="both", expand=True)
        # 右寄せにするための空白設定
        self.button_frame.columnconfigure(0, weight=1)
        # 実行ボタン
        ttk.Button(
            self.button_frame, text="スケジュール作成", command=self.__run, width=20
        ).grid(row=0, column=1, padx=10, pady=10)
        ttk.Button(
            self.button_frame, text="設定保存", command=self.__save, width=20
        ).grid(row=0, column=2, padx=10, pady=10)

        # 初回更新
        self.__load()
        self.__update_member_view()

    # ----------------------------------
    # タイプ追加
    def __add_type(self):
        number = len(self.type_setting_frames)
        if number < 8:
            frame = _TypeSettingFrame(self.type_frame, f"タイプ {number+1}")
            frame.grid(row=1, column=number, padx=10, pady=10)
            self.type_setting_frames.append(frame)
            # 全タイプメンバー増減コールバックを設定
            frame.member_count.trace_add(
                "write", lambda *args: self.__update_member_view()
            )
            frame.label.trace_add("write", lambda *args: self.__update_member_view())
            # メンバー更新
            self.__update_member_view()

    # ----------------------------------
    # タイプ削除
    def __remove_type(self):
        number = len(self.type_setting_frames)
        if number > 1:
            frame = self.type_setting_frames.pop()
            frame.destroy()
            # メンバー更新
            self.__update_member_view()

    # ----------------------------------
    # エクセル方式ラベル計算
    def __index_to_alphabet(self, n: int) -> str:
        # A → B → ... → Z → AA → AB → ...
        label = ""
        n += 1
        while n > 0:
            n, r = divmod(n - 1, 26)
            label = chr(ord("A") + r) + label
        return label

    # ----------------------------------
    # メンバービューを更新
    def __update_member_view(self):
        member_names = []
        whole_index = 0

        for frame in self.type_setting_frames:
            try:
                count = frame.member_count.get()
            except tk.TclError:
                # 数字じゃなかったら0人扱い
                count = 0
            # クランプを入れる
            count = max(0, min(99, count))

            for _ in range(count):
                alphabet = self.__index_to_alphabet(whole_index)
                label = frame.label.get()
                if label:
                    member_names.append(f"{alphabet} [{label}]")
                else:
                    member_names.append(alphabet)
                whole_index += 1

        # Listbox 更新
        self.member_label_listbox.delete(0, tk.END)
        for name in member_names:
            self.member_label_listbox.insert(tk.END, name)

    # ----------------------------------
    # 設定保存処理
    def __save(self):
        try:
            # rows は [["開始年", "2025"], ["開始月", "1"], ...] の形式
            rows = []

            # --- baseframe の基本情報 ---
            rows.append([BASE_PARAM0, str(self.base_setting_frame.start_year.get())])
            rows.append([BASE_PARAM1, str(self.base_setting_frame.start_month.get())])
            rows.append(
                [BASE_PARAM2, str(self.base_setting_frame.duration_month.get())]
            )

            # --- type_setting_frames の繰り返し ---
            for frame in self.type_setting_frames:
                rows.append([TYPE_PARAM0, frame.label.get()])
                rows.append([TYPE_PARAM1, str(frame.member_count.get())])
                rows.append([TYPE_PARAM2, str(frame.min_assign.get())])
                rows.append([TYPE_PARAM3, str(frame.min_day_assign.get())])

                # bool → 0/1 に変換
                rows.append([TYPE_PARAM4, str(1 if frame.is_allow_night.get() else 0)])
                rows.append(
                    [TYPE_PARAM5, str(1 if frame.is_allow_firstday.get() else 0)]
                )
                rows.append(
                    [TYPE_PARAM6, str(1 if frame.is_prefer_firstday.get() else 0)]
                )

            csv_util.safe_write_csv(SAVE_FILE_NAME, rows)

            print("[Info] 設定ファイルを正常に保存しました")
            messagebox.showinfo(
                APP_NAME,
                "設定を保存しました",
            )
        except Exception as e:
            print(f"[Error] 設定ファイル保存中にエラー「{e}」が発生しました")
            messagebox.showerror(
                APP_NAME,
                f"設定の保存に失敗しました\n{e}",
            )

    # ----------------------------------
    # 設定読み込み処理
    def __load(self):
        try:
            # --- ファイルが存在しない場合は正常扱いで終了 ---
            if not os.path.exists(SAVE_FILE_NAME):
                print(
                    "[Info] 保存した設定ファイルが存在しないためデフォルト設定で起動します"
                )
                self.__add_type()  # 最低1つはタイプがいる
                return
            rows = csv_util.safe_read_csv(SAVE_FILE_NAME, 2)

            # rows は [["開始年","2025"], ["開始月","1"], ...] の形式
            idx = 0

            # --- baseframe の基本情報 ---
            self.base_setting_frame.start_year.set(int(rows[idx][1]))
            idx += 1
            self.base_setting_frame.start_month.set(int(rows[idx][1]))
            idx += 1
            self.base_setting_frame.duration_month.set(int(rows[idx][1]))
            idx += 1

            # --- 既存の type_setting_frames を全削除 ---
            self.type_setting_frames.clear()

            # --- 残り行数からタイプ数を計算 ---
            remaining = len(rows) - idx
            TYPE_BLOCK = 7  # 1 タイプあたり 7 行
            if remaining % TYPE_BLOCK != 0 or remaining == 0:
                raise ValueError("設定ファイルの形式が不正です（行数が合いません）")
            type_count = remaining // TYPE_BLOCK  # //はfloor演算子

            # --- タイプを必要数だけ新規生成 ---
            for _ in range(type_count):
                self.__add_type()

            # --- 各タイプの値をセット ---
            for frame in self.type_setting_frames:
                frame.label.set(rows[idx][1])
                idx += 1
                frame.member_count.set(int(rows[idx][1]))
                idx += 1
                frame.min_assign.set(int(rows[idx][1]))
                idx += 1
                frame.min_day_assign.set(int(rows[idx][1]))
                idx += 1

                frame.is_allow_night.set(bool(int(rows[idx][1])))
                idx += 1
                frame.is_allow_firstday.set(bool(int(rows[idx][1])))
                idx += 1
                frame.is_prefer_firstday.set(bool(int(rows[idx][1])))
                idx += 1

            print("[Info] 設定ファイルを正常に読み込みました")

        except Exception as e:
            self.type_setting_frames.clear()
            self.__add_type()  # 最低1つはタイプがいる
            print(f"[Error] 設定ファイル読み込み中にエラー「{e}」が発生しました")
            messagebox.showerror(APP_NAME, f"設定の読み込みに失敗しました\n{e}")

    # ----------------------------------
    # 祝日csvを変換
    def __convert_rows_to_holidays(
        self, rows: list[list[str]]
    ) -> list[assign_data.Holiday]:
        # rows は [["国民の祝日・休日月日"], ["1955/1/1"], ...] の形式
        holiday_list: list[assign_data.Holiday] = []

        for row in rows:
            if not row:
                continue  # 空行スキップ

            text = row[0].strip()
            if "/" not in text:
                continue  # 説明文などをスキップ

            parts = text.split("/")
            if len(parts) != 3:
                continue  # 不正フォーマットは無視

            try:
                year = int(parts[0])
                month = int(parts[1])
                date = int(parts[2])
            except ValueError:
                continue  # 数値変換できない場合もスキップ

            holiday_list.append(assign_data.Holiday(year, month, date))

        return holiday_list

    # ----------------------------------
    # 対象期間に祝日が1つも無ければ False を返す（＝警告が必要）
    def __check_holiday_data(
        self,
        start_year: int,
        start_month: int,
        duration_month: int,
        holidays: list[assign_data.Holiday],
    ) -> bool:
        # 対象期間の (year, month) を列挙
        target_months = []
        y, m = start_year, start_month
        for _ in range(duration_month):
            target_months.append((y, m))
            m += 1
            if m > 12:
                m = 1
                y += 1

        # 対象期間に該当する祝日があるかチェック
        for h in holidays:
            if (h.year, h.month) in target_months:
                return True  # 祝日が1つでもあれば警告不要

        return False  # 1つも無い → 警告が必要

    # ----------------------------------
    # 実行処理
    def __run(self):
        # 祝日リストの読み取り
        holiday_list: list[assign_data.Holiday] = []
        try:
            # --- ファイルが存在しない場合はエラー ---
            if not os.path.exists(HOLIDAY_FILE_NAME):
                print("[Warning] 祝日データが見つかりませんでした")
                messagebox.showerror(
                    APP_NAME,
                    f"祝日データが見つかりません\n{HOLIDAY_FILE_NAME}を用意してください",
                )
                return
            # 1列目だけ読めばいい
            rows = csv_util.safe_read_csv(HOLIDAY_FILE_NAME, 1)
            holiday_list = self.__convert_rows_to_holidays(rows)
            print("[Info] 祝日データを正常に読み込みました")

        except Exception as e:
            self.type_setting_frames.clear()
            self.__add_type()  # 最低1つはタイプがいる
            print(f"[Error] 祝日データ読み込み中にエラー「{e}」が発生しました")
            messagebox.showerror(APP_NAME, f"祝日データの読み込みに失敗しました\n{e}")
            return

        start_year = self.base_setting_frame.start_year.get()
        start_month = self.base_setting_frame.start_month.get()
        duration_month = self.base_setting_frame.duration_month.get()

        # 祝日リストのチェック
        if not self.__check_holiday_data(
            start_year, start_month, duration_month, holiday_list
        ):
            print(f"[Error] 祝日データが対象期間に存在しません")
            messagebox.showerror(
                APP_NAME,
                f"対象期間に祝日が1つもありません\n{HOLIDAY_FILE_NAME}が古い可能性があります",
            )
            return

        # 失敗しても1000回まで試行する
        for trynum in range(1000):
            # カレンダー作成
            assign_list: list[assign_data.Assign] = []
            assign_list = assign_data.create_calendar(
                start_year, start_month, duration_month, holiday_list
            )

            # メンバー情報作成
            member_list: list[member_data.MemberState] = []
            member_idx = 0  # メンバーごとのidx
            type_idx = 0  # タイプごとのidx
            for frame in self.type_setting_frames:
                for _ in range(frame.member_count.get()):
                    member_state = member_data.MemberState(
                        self.__index_to_alphabet(member_idx),
                        frame.label.get(),
                        member_idx,
                        frame.min_assign.get(),
                        frame.min_day_assign.get(),
                        frame.is_allow_night.get(),
                        frame.is_allow_firstday.get(),
                        frame.is_prefer_firstday.get(),
                    )
                    member_list.append(member_state)
                    member_idx += 1
                type_idx += 1

            # 計算
            result = calculator.calc_core(assign_list, member_list)
            if result:
                # 成功したら結果を出力して抜ける
                print(f"[info] 試行回数{trynum+1}回")
                try:
                    csv_util.safe_write_csv(
                        OUTPUT_FILE_NAME,
                        assign_data.create_output_data(assign_list, member_list),
                    )
                    messagebox.showinfo(
                        APP_NAME,
                        f"スケジュールを作成し{OUTPUT_FILE_NAME}に保存しました",
                    )
                except Exception as e:
                    print(f"[Error] スケジュール保存中にエラー「{e}」が発生しました")
                    messagebox.showerror(
                        APP_NAME,
                        f"スケジュールの保存に失敗しました\n{e}",
                    )
                break

        # メッセージボックス
        if result == False:
            messagebox.showinfo(
                APP_NAME,
                "条件を満たすスケジュールを作成できませんでした\n再度試すか条件を変更してください",
            )
