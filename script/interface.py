# ----------------------------------
# file  : interface.py
# author: Yuji Demura
#
# ツールのインターフェース
# ----------------------------------

import csv
import os
from pathlib import Path
from queue import Empty, Queue
import sys
from threading import Event, Thread
import tkinter as tk
from tkinter import messagebox, ttk

import assign_data
import calculator
import csv_util
import holiday_update
import holidays
from settings import (
    MAX_HOLIDAY_STREAK, MAX_MONTHLY_COUNT, MAX_TYPES, MAX_YEAR,
    MIN_HOLIDAY_STREAK, MIN_YEAR, WEEKDAY_LABELS, Settings, member_label,
)


APP_NAME = "Scheduler Tool"
APP_DIR = (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False)
           else Path(__file__).resolve().parents[1])
SETTING_DIR = APP_DIR / "setting"
SAVE_PATH = SETTING_DIR / "save.csv"
OUTPUT_PATH = APP_DIR / "out" / "schedule.csv"
ERROR_LABEL_STYLE = "Error.TLabel"


class _BaseSettingFrame(ttk.LabelFrame):
    def __init__(self, master, defaults):
        super().__init__(master, text="基本設定", padding=8)
        self.variables = [
            tk.StringVar(value=defaults.start_year),
            tk.StringVar(value=defaults.start_month),
            tk.StringVar(value=defaults.duration_month),
        ]
        fields = [
            ("開始年", MIN_YEAR, MAX_YEAR),
            ("開始月", 1, 12),
            ("作成月数", 1, 24),
        ]
        for column, ((label, minimum, maximum), variable) in enumerate(zip(fields, self.variables)):
            ttk.Label(self, text=label).grid(row=0, column=column * 2, padx=(0, 4))
            ttk.Spinbox(
                self, from_=minimum, to=maximum, textvariable=variable, width=6
            ).grid(row=0, column=column * 2 + 1, padx=(0, 12))

    def values(self):
        return tuple(variable.get() for variable in self.variables)


class _TypeSettingFrame(ttk.Frame):
    def __init__(self, master, type_settings, on_change):
        super().__init__(master, padding=(10, 0, 0, 0))
        self.columnconfigure(1, weight=1)
        self.label = tk.StringVar(value=type_settings.label)
        self.member_count = tk.StringVar(value=type_settings.member_count)
        self.min_assign = tk.StringVar(value=type_settings.min_assign)
        self.min_day_assign = tk.StringVar(value=type_settings.min_day_assign)
        self.allow_night = tk.BooleanVar(value=type_settings.is_allow_night)
        self.allow_first = tk.BooleanVar(value=type_settings.is_allow_firstday)
        self.prefer = tk.BooleanVar(value=type_settings.is_prefer_firstday)
        self.day_count = tk.StringVar(value=type_settings.monthly_day_count)
        self.night_count = tk.StringVar(value=type_settings.monthly_night_count)
        self.weekdays = {
            label: tk.BooleanVar(value=index in type_settings.night_excluded_weekdays)
            for index, label in enumerate(WEEKDAY_LABELS)
        }
        self.allow_night_before_holiday = tk.BooleanVar(value=type_settings.allow_night_before_holiday)
        self.exclude_long_holidays = tk.BooleanVar(value=bool(type_settings.min_holiday_streak))
        self.streak = tk.StringVar(value=type_settings.min_holiday_streak or 4)
        ttk.Label(self, text="タイプ名（任意）").grid(row=0, column=0, sticky="w", pady=2)
        ttk.Entry(self, textvariable=self.label, width=16).grid(row=0, column=1, sticky="ew")

        fields = [
            ("人数", self.member_count, 1, 99),
            ("最小アサイン間隔（日）", self.min_assign, 1, 30),
            ("最小日直アサイン間隔（日）", self.min_day_assign, 1, 30),
            ("月ごとの日直上限（1人あたり）", self.day_count, 0, MAX_MONTHLY_COUNT),
            ("月ごとの当直上限（1人あたり）", self.night_count, 0, MAX_MONTHLY_COUNT),
        ]
        for row, (label, variable, minimum, maximum) in enumerate(fields, 1):
            ttk.Label(self, text=label).grid(row=row, column=0, sticky="w", padx=(0, 5), pady=2)
            ttk.Spinbox(self, from_=minimum, to=maximum, textvariable=variable, width=6).grid(
                row=row, column=1, sticky="w"
            )
        ttk.Label(self, text="空欄で上限なし、0でその勤務なし").grid(
            row=6, column=0, columnspan=2, sticky="w", pady=(0, 4)
        )

        self.night_button = ttk.Checkbutton(self, text="当直アサイン可", variable=self.allow_night)
        self.first_button = ttk.Checkbutton(self, text="2連休初日当直可", variable=self.allow_first)
        self.prefer_button = ttk.Checkbutton(self, text="2連休初日当直優先", variable=self.prefer)
        for row, button in enumerate((self.night_button, self.first_button, self.prefer_button), 7):
            button.grid(row=row, column=0, columnspan=2, sticky="w")

        weekday_group = ttk.LabelFrame(self, text="当直を除外する曜日", padding=(4, 2))
        weekday_group.grid(row=10, column=0, columnspan=2, sticky="ew", pady=4)
        self.weekday_buttons = []
        for label, variable in self.weekdays.items():
            button = ttk.Checkbutton(weekday_group, text=label, variable=variable)
            button.grid(row=0, column=len(self.weekday_buttons), sticky="w")
            self.weekday_buttons.append(button)
        self.before_holiday_button = ttk.Checkbutton(
            weekday_group, text="翌日が休日なら曜日除外を解除",
            variable=self.allow_night_before_holiday,
        )
        self.before_holiday_button.grid(row=1, column=0, columnspan=len(self.weekday_buttons), sticky="w")

        ttk.Checkbutton(
            self, text="連休中の日直・当直を除外", variable=self.exclude_long_holidays,
        ).grid(
            row=11, column=0, sticky="w", padx=(0, 5), pady=2
        )
        streak_frame = ttk.Frame(self)
        streak_frame.grid(row=11, column=1, sticky="w")
        self.streak_spinbox = ttk.Spinbox(
            streak_frame, from_=MIN_HOLIDAY_STREAK, to=MAX_HOLIDAY_STREAK,
            textvariable=self.streak, width=4, state="readonly",
        )
        self.streak_spinbox.pack(side="left")
        ttk.Label(streak_frame, text="日以上").pack(side="left", padx=(4, 0))

        self.update_controls()
        for variable in (
            self.label, self.member_count, self.min_assign, self.min_day_assign,
            self.allow_night, self.allow_first, self.prefer, self.day_count,
            self.night_count, *self.weekdays.values(), self.allow_night_before_holiday,
            self.exclude_long_holidays, self.streak,
        ):
            variable.trace_add("write", on_change)

    def update_controls(self):
        night_enabled = self.allow_night.get() and self.night_count.get().strip() != "0"
        for button in (self.first_button, *self.weekday_buttons):
            button.state(["!disabled" if night_enabled else "disabled"])
        self.prefer_button.state(["!disabled" if night_enabled and self.allow_first.get() else "disabled"])
        has_weekdays = any(variable.get() for variable in self.weekdays.values())
        self.before_holiday_button.state(["!disabled" if night_enabled and has_weekdays else "disabled"])
        self.streak_spinbox.state(["!disabled" if self.exclude_long_holidays.get() else "disabled"])

    def values(self):
        return (
            self.label.get(), self.member_count.get(), self.min_assign.get(),
            self.min_day_assign.get(), self.allow_night.get(), self.allow_first.get(),
            self.prefer.get(), self.day_count.get(), self.night_count.get(),
            "".join(label for label, variable in self.weekdays.items() if variable.get()),
            self.streak.get() if self.exclude_long_holidays.get() else 0,
            self.allow_night_before_holiday.get(),
        )


class SchedulerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        ttk.Style(self).configure(ERROR_LABEL_STYLE, foreground="#B42318")
        try:
            self.iconbitmap(str(SETTING_DIR / "scheduler.ico"))
        except tk.TclError:
            pass  # アイコンがなくても設定や計算は使える

        self._types = []
        self._selected_type = 0
        self._preview_job = None
        self._messages = Queue()
        self._cancel = Event()
        self._busy = False
        self._disabled_widgets = []
        self._output_available = False
        self._active_calendar = None
        self._active_members = None

        defaults = Settings.defaults()
        load_error = None
        try:
            initial = Settings.load(SAVE_PATH)
        except FileNotFoundError:
            initial = defaults
        except (OSError, ValueError, csv.Error) as error:
            initial = defaults
            load_error = str(error)

        content = ttk.Frame(self, padding=10)
        content.pack(fill="both", expand=True)
        content.columnconfigure(0, weight=1)
        content.rowconfigure(2, weight=1)

        self.base = _BaseSettingFrame(content, initial)
        self.base.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        for variable in self.base.variables:
            variable.trace_add("write", self._on_change)

        self.preview = ttk.LabelFrame(content, text="対象期間・祝日データ", padding=8)
        self.preview.grid(row=1, column=0, sticky="ew", pady=(0, 6))
        self.preview.columnconfigure(0, weight=1)
        self.period_text = tk.StringVar()
        self.holiday_text = tk.StringVar()
        ttk.Label(self.preview, textvariable=self.period_text, wraplength=560).grid(row=0, column=0, sticky="w")
        self.holiday_label = ttk.Label(self.preview, textvariable=self.holiday_text, wraplength=560)
        self.holiday_label.grid(row=1, column=0, sticky="w", pady=(3, 0))
        self.reload_button = ttk.Button(self.preview, text="祝日データ再読み込み", command=self._refresh_preview)
        self.reload_button.grid(row=0, column=1, padx=(8, 0), sticky="e")
        self.download_button = ttk.Button(
            self.preview, text="祝日自動取得", command=self._download_holidays
        )
        self.download_button.grid(row=1, column=1, padx=(8, 0), pady=(3, 0), sticky="e")

        groups = ttk.Panedwindow(content, orient="horizontal")
        groups.grid(row=2, column=0, sticky="nsew", pady=(0, 6))
        self.type_group = ttk.LabelFrame(groups, text="タイプ設定", padding=8)
        self.type_group.rowconfigure(0, weight=1)
        self.type_group.columnconfigure(1, weight=1)
        groups.add(self.type_group, weight=3)

        type_list = ttk.Frame(self.type_group)
        type_list.grid(row=0, column=0, sticky="ns")
        list_panel = ttk.Frame(type_list)
        list_panel.pack(fill="both", expand=True)
        type_scrollbar = ttk.Scrollbar(list_panel, orient="vertical")
        type_scrollbar.pack(side="right", fill="y")
        self.type_list = tk.Listbox(
            list_panel, height=8, width=18, exportselection=False,
            yscrollcommand=type_scrollbar.set,
        )
        self.type_list.pack(side="left", fill="both", expand=True)
        type_scrollbar.config(command=self.type_list.yview)
        self.type_list.bind("<<ListboxSelect>>", self._on_select)
        buttons = ttk.Frame(type_list)
        buttons.pack(fill="x", pady=(5, 0))
        self.add_button = ttk.Button(buttons, text="追加", width=5, command=self._add_type)
        self.add_button.pack(side="left")
        self.delete_button = ttk.Button(buttons, text="削除", width=5, command=self._delete_type)
        self.delete_button.pack(side="left", padx=(4, 0))
        self.type_editor = ttk.Frame(self.type_group)
        self.type_editor.grid(row=0, column=1, sticky="nsew")
        self.type_editor.columnconfigure(0, weight=1)

        members = ttk.LabelFrame(groups, text="メンバー一覧", padding=8)
        groups.add(members, weight=1)
        scrollbar = ttk.Scrollbar(members, orient="vertical")
        scrollbar.pack(side="right", fill="y")
        self.member_list = tk.Listbox(members, height=9, width=22, exportselection=False,
                                      yscrollcommand=scrollbar.set)
        self.member_list.pack(fill="both", expand=True)
        scrollbar.config(command=self.member_list.yview)

        actions = ttk.Frame(content)
        actions.grid(row=3, column=0, sticky="ew", pady=(0, 6))
        self.save_button = ttk.Button(actions, text="設定保存", command=self._save)
        self.save_button.pack(side="left")
        self.folder_button = ttk.Button(actions, text="保存先を開く", command=lambda: self._open(OUTPUT_PATH.parent))
        self.folder_button.pack(side="left", padx=(6, 0))
        self.open_button = ttk.Button(actions, text="CSVを開く", command=lambda: self._open(OUTPUT_PATH))
        self.open_button.pack(side="left", padx=(6, 0))
        self.run_button = ttk.Button(actions, text="スケジュール作成", command=self._run)
        self.run_button.pack(side="right")
        self.cancel_button = ttk.Button(actions, text="中止", command=self._cancel_run)
        self.cancel_button.pack(side="right", padx=(0, 6))
        self.status_text = tk.StringVar(value="作成条件を確認してください")
        self.status_label = ttk.Label(content, textvariable=self.status_text, wraplength=650)
        self.status_label.grid(row=4, column=0, sticky="ew")
        self.progress = ttk.Progressbar(content, mode="determinate")
        self.progress.grid(row=5, column=0, sticky="ew", pady=(3, 0))

        for type_settings in initial.types:
            self._types.append(_TypeSettingFrame(self.type_editor, type_settings, self._on_change))
        self._show_type(0)
        self._set_busy(False)
        self._refresh_preview()
        self.update_idletasks()
        self.minsize(min(self.winfo_reqwidth(), 760), self.winfo_reqheight())
        self.protocol("WM_DELETE_WINDOW", self._close)
        if load_error:
            self._set_status("設定の読み込みに失敗したため、初期設定で開きました", error=True)
            self.after_idle(lambda: messagebox.showerror(
                APP_NAME, f"設定の読み込みに失敗したため、初期設定で開きました。\n{load_error}",
                parent=self,
            ))

    def _current_settings(self):
        return Settings.from_values(self.base.values(), [frame.values() for frame in self._types])

    def _set_status(self, text, *, error=False):
        # エラーの後に作成や保存が成功したら、通常の文字色に戻す
        self.status_label.configure(style=ERROR_LABEL_STYLE if error else "TLabel")
        self.status_text.set(text)

    def _on_change(self, *_):
        for frame in self._types:
            frame.update_controls()
        self._queue_preview()

    def _queue_preview(self):
        if self._preview_job is not None:
            self.after_cancel(self._preview_job)
        self._preview_job = self.after(180, self._refresh_preview)

    def _type_list_labels(self):
        labels = []
        for i, frame in enumerate(self._types, 1):
            label = frame.label.get()
            labels.append(f"{i}. {label}" if label else f"タイプ {i}")
        if self.type_list.get(0, tk.END) != tuple(labels):
            self.type_list.delete(0, tk.END)
            self.type_list.insert(tk.END, *labels)
            self.type_list.selection_set(self._selected_type)
            self.type_list.see(self._selected_type)

    def _show_type(self, index):
        self._selected_type = index
        self._type_list_labels()
        for frame in self._types:
            frame.grid_remove()
        self._types[index].grid(row=0, column=0, sticky="new")
        self.type_list.selection_clear(0, tk.END)
        self.type_list.selection_set(index)
        self.type_list.see(index)
        self._update_type_buttons()

    def _on_select(self, _):
        selection = self.type_list.curselection()
        if selection:
            self._show_type(selection[0])

    def _update_type_buttons(self):
        self.add_button.state(["disabled" if self._busy or len(self._types) >= MAX_TYPES else "!disabled"])
        self.delete_button.state(["disabled" if self._busy or len(self._types) <= 1 else "!disabled"])

    def _add_type(self):
        if len(self._types) < MAX_TYPES:
            default_type = Settings.defaults().types[0]
            self._types.append(_TypeSettingFrame(self.type_editor, default_type, self._on_change))
            self._show_type(len(self._types) - 1)
            self._refresh_preview()

    def _delete_type(self):
        if len(self._types) <= 1:
            return
        index = self._selected_type
        label = self.type_list.get(index)
        if messagebox.askyesno(APP_NAME, f"「{label}」を削除しますか？", parent=self):
            self._types.pop(index).destroy()
            self._show_type(min(index, len(self._types) - 1))
            self._refresh_preview()

    def _update_member_list(self):
        self.member_list.delete(0, tk.END)
        index = 0
        for frame in self._types:
            try:
                count = int(frame.member_count.get())
            except ValueError:
                continue
            if not 1 <= count <= 99:
                continue
            label = frame.label.get()
            for _ in range(count):
                name = member_label(index)
                self.member_list.insert(tk.END, f"{name} [{label}]" if label else name)
                index += 1

    def _prepare_calendar(self):
        settings = self._current_settings()
        start, end = assign_data.calendar_period(
            settings.start_year, settings.start_month, settings.duration_month
        )
        members = settings.create_members()
        night_members = sum(member.is_allow_night and member.monthly_night_count != 0 for member in members)
        period_summary = f"{start:%Y/%m/%d} ～ {end:%Y/%m/%d}　当直 {((end - start).days + 1)}枠・当直可能 {night_members}人"
        self.period_text.set(period_summary)
        holiday_data = holidays.HolidayData.load(SETTING_DIR)
        coverage = f"祝日データ収録範囲 {holiday_data.first_date:%Y/%m/%d} ～ {holiday_data.last_date:%Y/%m/%d}"
        min_holiday_streak = max(type_settings.min_holiday_streak for type_settings in settings.types)
        required_range = assign_data.holiday_period(start, end, min_holiday_streak)
        missing = holiday_data.missing_ranges(*required_range)
        if missing:
            ranges = "、".join(f"{first:%Y/%m/%d} ～ {last:%Y/%m/%d}" for first, last in missing)
            raise ValueError(f"{coverage}\n不足範囲 {ranges}（連休判定に必要な前後の日を含む）")

        assign_list = assign_data.create_calendar(start, end, holiday_data.dates, min_holiday_streak)
        day_slots = sum(assign.is_holiday() for assign in assign_list)
        self.period_text.set(f"{period_summary}・日直 {day_slots}枠")
        self.holiday_text.set(coverage)
        return assign_list, members

    def _refresh_preview(self):
        if self._preview_job is not None:
            self.after_cancel(self._preview_job)
            self._preview_job = None
        self._type_list_labels()
        self._update_member_list()
        self.period_text.set("")
        self.holiday_text.set("")
        self.holiday_label.configure(style="TLabel")
        try:
            return self._prepare_calendar()
        except (OSError, ValueError, csv.Error) as error:
            self.holiday_label.configure(style=ERROR_LABEL_STYLE)
            self.holiday_text.set(str(error))
            return None

    def _download_holidays(self):
        if self._busy:
            return
        notice = (
            f"内閣府の次のURLにアクセスし、祝日CSVを取得します。\n\n"
            f"{holiday_update.URL}\n\n"
            "接続して祝日データを更新しますか？"
        )
        if ((SETTING_DIR / holidays.HOLIDAY_FILE_NAME).exists()
                and not (SETTING_DIR / holidays.OFFICIAL_CACHE_NAME).exists()):
            notice += (
                "\n\n現在の祝日CSVに職場独自の休日を追記している場合は、"
                "更新前に setting/workplace_holidays.csv にその行をコピーしてください。"
            )
        if not messagebox.askokcancel(APP_NAME, notice, default="cancel", parent=self):
            return

        self._set_busy(True)
        self.cancel_button.state(["disabled"])
        self._set_status("内閣府の祝日CSVを取得しています…")
        result = Queue()

        def fetch():
            try:
                result.put((holiday_update.download(), None))
            except ValueError as error:
                result.put((None, error))

        Thread(target=fetch, daemon=True).start()
        self.after(40, self._finish_holiday_download, result)

    def _finish_holiday_download(self, result):
        try:
            content, error = result.get_nowait()
        except Empty:
            self.after(40, self._finish_holiday_download, result)
            return

        self._set_busy(False)
        try:
            if error is not None:
                raise error
            holiday_update.install(SETTING_DIR, content)
        except (OSError, ValueError, csv.Error) as error:
            self._set_status("祝日データを更新できませんでした", error=True)
            messagebox.showerror(
                APP_NAME, f"祝日データを更新できませんでした。\n{error}", parent=self
            )
            return

        self._refresh_preview()
        self._set_status("祝日データを更新しました")

    def _save(self):
        try:
            self._current_settings().save(SAVE_PATH)
        except (OSError, ValueError, csv.Error) as error:
            self._set_status("設定の保存に失敗しました", error=True)
            messagebox.showerror(APP_NAME, f"設定の保存に失敗しました。\n{error}", parent=self)
        else:
            self._set_status("設定を保存しました")

    def _set_busy(self, busy):
        self._busy = busy
        if busy:
            # 中止ボタン以外の編集操作を止め、実行中の設定を画面に残す
            form = [
                self.base, self.type_editor, self.reload_button, self.download_button,
                self.save_button, self.run_button,
            ]
            while form:
                widget = form.pop()
                form.extend(widget.winfo_children())
                if isinstance(widget, (ttk.Entry, ttk.Checkbutton, ttk.Button)) and not widget.instate(["disabled"]):
                    widget.state(["disabled"])
                    self._disabled_widgets.append(widget)
        else:
            for widget in self._disabled_widgets:
                widget.state(["!disabled"])
            self._disabled_widgets.clear()
        self.type_list.configure(state="disabled" if busy else "normal")
        self._update_type_buttons()
        self.cancel_button.state(["!disabled" if busy else "disabled"])
        self.folder_button.state(["!disabled" if self._output_available and not busy else "disabled"])
        self.open_button.state(["!disabled" if self._output_available and not busy else "disabled"])

    def _run(self):
        prepared = self._refresh_preview()
        if prepared is None:
            messagebox.showerror(APP_NAME, self.holiday_text.get(), parent=self)
            return
        self._active_calendar, self._active_members = prepared
        self._cancel.clear()
        self._set_busy(True)
        self.progress.configure(value=0, maximum=calculator.MAX_ATTEMPTS)
        self._set_status("割り当て条件を確認しています…")
        Thread(target=self._calculate, args=prepared, daemon=True).start()
        self.after(40, self._poll_worker)

    def _calculate(self, assign_list, members):
        # ワーカースレッドからTkのウィジェットには触らない
        def progress(attempt, limit):
            if attempt == 1 or attempt % 10 == 0:
                self._messages.put(("progress", (attempt, limit)))

        try:
            result = calculator.solve_schedule(
                assign_list, members, progress=progress, cancelled=self._cancel.is_set
            )
        except Exception as error:
            self._messages.put(("error", error))
        else:
            self._messages.put(("result", result))

    def _poll_worker(self):
        while True:
            try:
                kind, value = self._messages.get_nowait()
            except Empty:
                self.after(40, self._poll_worker)
                return
            if kind == "progress":
                attempt, limit = value
                self.progress.configure(value=attempt)
                if not self._cancel.is_set():
                    self._set_status(f"計算中　{attempt} / {limit} 回")
            else:
                if self._cancel.is_set():
                    self._set_status("作成を中止しました")
                elif kind == "error":
                    self._set_status("計算した結果を確認できませんでした", error=True)
                    messagebox.showerror(APP_NAME, f"計算に失敗しました。\n{value}", parent=self)
                else:
                    self._handle_result(value)
                self._active_calendar = self._active_members = None
                self._set_busy(False)
                return

    def _handle_result(self, result):
        self.progress.configure(value=result.attempts)
        if result.status == "success":
            self._write_output(result.attempts)
            return
        if result.status == "cancelled":
            self._set_status("作成を中止しました")
            return
        summary = ("割り当て条件を満たせない勤務枠があります"
                   if result.status == "impossible"
                   else f"試行上限の{result.attempts}回以内で勤務表が見つかりませんでした")
        self._set_status(summary, error=True)
        detail = f"\n\n{result.failure.describe()}" if result.failure else ""
        messagebox.showinfo(APP_NAME, summary + detail, parent=self)

    def _write_output(self, attempts):
        if OUTPUT_PATH.exists() and not messagebox.askyesno(
            APP_NAME, f"既存の勤務表を上書きしますか？\n{OUTPUT_PATH}", parent=self
        ):
            self._set_status("新しい勤務表の保存を取り消しました")
            return
        try:
            rows = assign_data.create_output_data(self._active_calendar, self._active_members)
            csv_util.safe_write_csv(OUTPUT_PATH, rows)
        except (OSError, ValueError, csv.Error) as error:
            self._set_status("勤務表を保存できませんでした", error=True)
            messagebox.showerror(APP_NAME, f"勤務表の保存に失敗しました。\n{error}", parent=self)
            return
        self._output_available = True
        self.progress.configure(value=calculator.MAX_ATTEMPTS)
        self._set_status(f"勤務表を保存しました（試行 {attempts} 回）　{OUTPUT_PATH}")

    def _cancel_run(self):
        self._cancel.set()
        self.cancel_button.state(["disabled"])
        self._set_status("計算を中止しています…")

    def _open(self, path):
        try:
            os.startfile(path)
        except OSError as error:
            self._set_status("勤務表または保存先を開けませんでした", error=True)
            messagebox.showerror(APP_NAME, f"開けませんでした。\n{path}\n{error}", parent=self)

    def _close(self):
        self._cancel.set()
        self.destroy()
