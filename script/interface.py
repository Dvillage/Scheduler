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


# ----------------------------------
# 基本設定フレーム
class BaseSettingFlame(ttk.LabelFrame):
    def __init__(self, master):
        super().__init__(master, text="")

        # 開始年
        self.start_year = tk.IntVar(value=2026)
        ttk.Label(self, text="開始年 (1-9999):").grid(row=0, column=0, sticky="w")
        ttk.Entry(self, textvariable=self.start_year, width=10).grid(row=0, column=1)

        # 開始月
        self.start_month = tk.IntVar(value=4)
        ttk.Label(self, text="開始月 (1-12):").grid(row=1, column=0, sticky="w")
        ttk.Entry(self, textvariable=self.start_month, width=10).grid(row=1, column=1)

        # 期間
        self.duration_month = tk.IntVar(value=12)
        ttk.Label(self, text="期間（月） (1-24):").grid(row=2, column=0, sticky="w")
        ttk.Entry(self, textvariable=self.duration_month, width=10).grid(
            row=2, column=1
        )


# ----------------------------------
# タイプ設定フレーム
class TypeSettingFrame(ttk.LabelFrame):
    def __init__(self, master, type_name):
        super().__init__(master, text=type_name)

        # 人数指定
        self.member_count = tk.IntVar(value=14)
        ttk.Label(self, text="人数 (1-26):").grid(row=0, column=0, sticky="w")
        ttk.Entry(self, textvariable=self.member_count, width=8).grid(row=0, column=1)

        # アサイン間隔
        self.min_assign = tk.IntVar(value=5)
        ttk.Label(self, text="最小アサイン間隔").grid(row=1, column=0, sticky="w")
        ttk.Entry(self, textvariable=self.min_assign, width=8).grid(row=1, column=1)

        # 日直アサイン間隔
        self.min_day_assign = tk.IntVar(value=15)
        ttk.Label(self, text="最小日直アサイン間隔").grid(row=2, column=0, sticky="w")
        ttk.Entry(self, textvariable=self.min_day_assign, width=8).grid(row=2, column=1)

        # 当直アサイン
        self.allow_night = tk.BooleanVar(value=True)
        self.cb_allow_night = ttk.Checkbutton(
            self, text="当直アサイン可", variable=self.allow_night
        )
        self.cb_allow_night.grid(row=3, column=0, columnspan=2, sticky="w")
        self.allow_night.trace_add("write", lambda *args: self.bool_check())

        # 2連休初日当直
        self.allow_firstday = tk.BooleanVar(value=True)
        self.cb_allow_firstday = ttk.Checkbutton(
            self, text="2連休初日当直可", variable=self.allow_firstday
        )
        self.cb_allow_firstday.grid(row=4, column=0, columnspan=2, sticky="w")
        self.allow_firstday.trace_add("write", lambda *args: self.bool_check())

        # 2連休初日当直優先
        self.prefer_firstday = tk.BooleanVar(value=False)
        self.cb_prefer_firstday = ttk.Checkbutton(
            self, text="2連休初日当直優先", variable=self.prefer_firstday
        )
        self.cb_prefer_firstday.grid(row=5, column=0, columnspan=2, sticky="w")
        self.prefer_firstday.trace_add("write", lambda *args: self.bool_check())

        # 初回ステート更新
        self.bool_check()

    # ステート更新
    def bool_check(self):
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

        # --- 基本設定フレーム ---
        base_frame = ttk.LabelFrame(self, text="基本設定")
        base_frame.pack(padx=10, pady=10, fill="both", expand=True)
        # 基本設定
        base_setting_frame = BaseSettingFlame(base_frame)
        base_setting_frame.grid(row=0, column=0, padx=10, pady=10)

        # --- タイプ設定フレーム ---
        type_frame = ttk.LabelFrame(self, text="タイプ設定")
        type_frame.pack(padx=10, pady=10, fill="both", expand=True)
        # 横並びに4つのタイプ設定
        type_setting_frames = []
        for i in range(4):
            frame = TypeSettingFrame(type_frame, f"タイプ {i+1}")
            frame.grid(row=0, column=i, padx=10, pady=10)
            type_setting_frames.append(frame)

        # --- メンバー設定フレーム ---
        member_frame = ttk.LabelFrame(self, text="メンバー設定")
        member_frame.pack(padx=10, pady=10, fill="both", expand=True)

        # メンバーリスト
        self.member_listbox = tk.Listbox(member_frame, height=8)
        self.member_listbox.pack(side="left", fill="both", expand=True, padx=5, pady=5)

        # スクロールバー
        scrollbar = ttk.Scrollbar(member_frame, orient="vertical")
        scrollbar.pack(side="left", fill="y")
        self.member_listbox.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.member_listbox.yview)

        # --- 実行ボタンフレーム ---
        button_frame = ttk.LabelFrame(self, text="")
        button_frame.pack(padx=10, pady=10, fill="both", expand=True)

        button_frame.columnconfigure(0, weight=1)

        ttk.Button(button_frame, text="実行", command=self.run, width=20).grid(
            row=0, column=1, padx=10, pady=10
        )
        ttk.Button(button_frame, text="設定保存", command=self.run, width=20).grid(
            row=0, column=2, padx=10, pady=10
        )

    # ----------------------------------
    # メンバーリストを更新
    def update_member_list(self):
        try:
            count = self.member_count_var.get()
        except tk.TclError:
            count = 0
        count = max(0, min(26, count))  # 範囲制限

        # A, B, C ... を生成
        new_members = [chr(ord("A") + i) for i in range(count)]

        # Listbox 更新
        self.member_listbox.delete(0, tk.END)
        for name in new_members:
            self.member_listbox.insert(tk.END, name)

    # ----------------------------------
    # 実行処理（後でロジックを差し込む）
    def run(self):
        year = self.start_year.get()
        month = self.start_month.get()
        period = self.duration_month.get()
        members = list(self.member_listbox.get(0, tk.END))

        messagebox.showinfo(
            "確認",
            f"開始: {year}/{month}\n期間: {period}ヶ月\nメンバー数: {len(members)}",
        )
