# ----------------------------------
# file  : interface.py
# author: Yuji Demura
#
# ツールのインターフェース
# ----------------------------------

# 外部モジュール
import tkinter as tk
from tkinter import ttk  # ttkは見た目と機能を改善したもの
from tkinter import messagebox
from datetime import datetime  # 今年が何年か取得


# ----------------------------------
# 基本設定フレーム
class BaseSettingFlame(ttk.LabelFrame):
    def __init__(self, master):
        super().__init__(master, text="")

        # 開始年
        now = datetime.now()
        self.start_year = tk.IntVar(value=now.year)
        ttk.Label(self, text=f"開始年 ({now.year}-2999):").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Spinbox(
            self,
            increment=1,
            from_=now.year,
            to=2999,
            textvariable=self.start_year,
            width=10,
        ).grid(row=0, column=1)

        # 開始月
        self.start_month = tk.IntVar(value=4)
        ttk.Label(self, text="開始月 (1-12): ").grid(row=1, column=0, sticky="w")
        ttk.Spinbox(
            self,
            increment=1,
            from_=1,
            to=12,
            textvariable=self.start_month,
            width=10,
        ).grid(row=1, column=1)

        # 期間
        self.duration_month = tk.IntVar(value=6)
        ttk.Label(self, text="何ヶ月分作るか (1-24): ").grid(
            row=2, column=0, sticky="w"
        )
        ttk.Spinbox(
            self,
            increment=1,
            from_=1,
            to=24,
            textvariable=self.duration_month,
            width=10,
        ).grid(row=2, column=1)


# ----------------------------------
# タイプ設定フレーム
class TypeSettingFrame(ttk.LabelFrame):
    def __init__(self, master, type_name):
        super().__init__(master, text=type_name)

        __row = 0

        # タイプ名設定
        self.label = tk.StringVar(value="")
        ttk.Label(self, text="タイプ名(あれば): ").grid(row=__row, column=0, sticky="w")
        self.en_label = ttk.Entry(self, textvariable=self.label, width=8)
        self.en_label.grid(row=__row, column=1)
        __row += 1

        # 人数指定
        self.member_count = tk.IntVar(value=5)
        ttk.Label(self, text="人数: ").grid(row=__row, column=0, sticky="w")
        self.en_member_count = ttk.Spinbox(
            self,
            increment=1,
            from_=1,
            to=99,
            textvariable=self.member_count,
            width=8,
        )
        self.en_member_count.grid(row=__row, column=1)
        __row += 1

        # アサイン間隔
        self.min_assign = tk.IntVar(value=5)
        ttk.Label(self, text="最小アサイン間隔: ").grid(row=__row, column=0, sticky="w")
        ttk.Spinbox(
            self,
            increment=1,
            from_=1,
            to=30,
            textvariable=self.min_assign,
            width=8,
        ).grid(row=__row, column=1)
        __row += 1

        # 日直アサイン間隔
        self.min_day_assign = tk.IntVar(value=15)
        ttk.Label(self, text="最小日直アサイン間隔: ").grid(
            row=__row, column=0, sticky="w"
        )
        ttk.Spinbox(
            self,
            increment=1,
            from_=1,
            to=30,
            textvariable=self.min_day_assign,
            width=8,
        ).grid(row=__row, column=1)
        __row += 1

        # 当直アサイン
        self.allow_night = tk.BooleanVar(value=True)
        self.cb_allow_night = ttk.Checkbutton(
            self, text="当直アサイン可", variable=self.allow_night
        )
        self.cb_allow_night.grid(row=__row, column=0, columnspan=2, sticky="w")
        self.allow_night.trace_add("write", lambda *args: self.__bool_check())
        __row += 1

        # 2連休初日当直
        self.allow_firstday = tk.BooleanVar(value=True)
        self.cb_allow_firstday = ttk.Checkbutton(
            self, text="2連休初日当直可", variable=self.allow_firstday
        )
        self.cb_allow_firstday.grid(row=__row, column=0, columnspan=2, sticky="w")
        self.allow_firstday.trace_add("write", lambda *args: self.__bool_check())
        __row += 1

        # 2連休初日当直優先
        self.prefer_firstday = tk.BooleanVar(value=False)
        self.cb_prefer_firstday = ttk.Checkbutton(
            self, text="2連休初日当直優先", variable=self.prefer_firstday
        )
        self.cb_prefer_firstday.grid(row=__row, column=0, columnspan=2, sticky="w")
        self.prefer_firstday.trace_add("write", lambda *args: self.__bool_check())
        __row += 1

        # 初回ステート更新
        self.__bool_check()

    # ステート更新
    def __bool_check(self):
        if self.allow_night.get():
            # 当直に入ることができる
            self.cb_allow_firstday.state(["!disabled"])
            if self.allow_firstday.get():
                # 2連休初日当直に入ることができる
                self.cb_prefer_firstday.state(["!disabled"])
            else:
                # 2連休初日当直には入ることはできない
                self.cb_prefer_firstday.state(["disabled"])
        else:
            # 当直に入ることができない
            self.cb_allow_firstday.state(["disabled"])
            self.cb_prefer_firstday.state(["disabled"])

    # 値取得
    def get_values(self):
        return {
            "min_assign": self.min_assign.get(),
            "min_day_assign": self.min_day_assign.get(),
            "allow_night": self.allow_night.get(),
            "allow_firstday": self.allow_firstday.get(),
            "prefer_firstday": self.prefer_firstday.get(),
        }


# ----------------------------------
# メイン処理
class SchedulerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Scheduler")
        self.iconbitmap("setting/Scheduler.ico")
        self.resizable(width=False, height=False)

        # --- 基本設定フレーム ---
        self.base_frame = ttk.LabelFrame(self, text="基本設定")
        self.base_frame.pack(padx=10, pady=10, fill="both", expand=True)
        # 基本設定
        self.base_setting_frame = BaseSettingFlame(self.base_frame)
        self.base_setting_frame.grid(row=0, column=0, padx=10, pady=10)

        # --- タイプ設定フレーム ---
        self.type_frame = ttk.LabelFrame(self, text="タイプ設定")
        self.type_frame.pack(padx=10, pady=10, fill="both", expand=True)
        # タイプ設定を保持する配列
        self.type_setting_frames = []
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
        self.member_listbox = tk.Listbox(self.member_frame, height=20)
        self.member_listbox.pack(
            side="left", fill="both", expand=True, padx=10, pady=10
        )

        # スクロールバー
        self.member_scrollbar = ttk.Scrollbar(self.member_frame, orient="vertical")
        self.member_scrollbar.pack(side="left", fill="y")
        self.member_listbox.config(yscrollcommand=self.member_scrollbar.set)
        self.member_scrollbar.config(command=self.member_listbox.yview)

        # --- 実行ボタンフレーム ---
        self.button_frame = ttk.LabelFrame(self, text="")
        self.button_frame.pack(padx=10, pady=10, fill="both", expand=True)
        # 右寄せにするための空白設定
        self.button_frame.columnconfigure(0, weight=1)
        # 実行ボタン
        ttk.Button(self.button_frame, text="実行", command=self.__run, width=20).grid(
            row=0, column=1, padx=10, pady=10
        )
        ttk.Button(
            self.button_frame, text="設定保存", command=self.__run, width=20
        ).grid(row=0, column=2, padx=10, pady=10)

        # 初回更新
        self.__add_type()
        self.__update_member_list()

    # ----------------------------------
    # タイプ追加
    def __add_type(self):
        number = len(self.type_setting_frames)
        if number < 8:
            frame = TypeSettingFrame(self.type_frame, f"タイプ {number+1}")
            frame.grid(row=1, column=number, padx=10, pady=10)
            self.type_setting_frames.append(frame)
            # 全タイプメンバー増減コールバックを設定
            frame.member_count.trace_add(
                "write", lambda *args: self.__update_member_list()
            )
            frame.label.trace_add("write", lambda *args: self.__update_member_list())
            # メンバー更新
            self.__update_member_list()

    # ----------------------------------
    # タイプ削除
    def __remove_type(self):
        number = len(self.type_setting_frames)
        if number > 1:
            frame = self.type_setting_frames.pop()
            frame.destroy()
            # メンバー更新
            self.__update_member_list()

    # ----------------------------------
    # エクセル方式ラベル計算
    def __index_to_alphabet(self, n):
        # A → B → ... → Z → AA → AB → ...
        label = ""
        n += 1
        while n > 0:
            n, r = divmod(n - 1, 26)
            label = chr(ord("A") + r) + label
        return label

    # ----------------------------------
    # メンバーリストを更新
    def __update_member_list(self):
        members = []
        whole_index = 0

        for frame in self.type_setting_frames:
            try:
                count = frame.member_count.get()
            except tk.TclError:
                # 数字じゃなかったら0人扱い
                count = 0
            # クランプを入れる
            count = max(0, min(99, count))

            for i in range(count):
                alphabet = self.__index_to_alphabet(whole_index)
                label = frame.label.get()
                if label:
                    members.append(f"{alphabet} [{label}]")
                else:
                    members.append(alphabet)
                whole_index += 1

        # Listbox 更新
        self.member_listbox.delete(0, tk.END)
        for name in members:
            self.member_listbox.insert(tk.END, name)

    # ----------------------------------
    # 実行処理（後でロジックを差し込む）
    def __run(self):
        year = self.start_year.get()
        month = self.start_month.get()
        period = self.duration_month.get()
        members = list(self.member_listbox.get(0, tk.END))

        messagebox.showinfo(
            "確認",
            f"開始: {year}/{month}\n期間: {period}ヶ月\nメンバー数: {len(members)}",
        )
