# ----------------------------------
# 勤務表の作成を妨げていたケースの回帰テスト
# ----------------------------------

from collections import Counter
from datetime import date
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "script"))

import assign_data
import calculator
import csv_util
import holiday_update
import holidays
from interface import SchedulerApp
from settings import BASE_KEYS, LEGACY_TYPE_KEYS, TYPE_KEYS, Settings, TypeSettings


class HolidayTests(unittest.TestCase):
    def test_workplace_holidays_mix_fixed_and_recurring_dates(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / holidays.COVERAGE_FILE_NAME).write_text("2024/3/1,2029/2/1\n")
            (folder / holidays.HOLIDAY_FILE_NAME).write_text(
                f"{holidays.DATE_HEADER},{holidays.NAME_HEADER}\n", encoding="utf-8",
            )
            (folder / holidays.WORKPLACE_FILE_NAME).write_text(
                "4/30,毎年の休日\n2/29,うるう年の休日\n2025/5/8,一度だけの休日\n2030/6/1,収録範囲外\n",
                encoding="utf-8",
            )
            data = holidays.HolidayData.load(folder)
            expected = {date(year, 4, 30) for year in range(2024, 2029)}
            expected.update((date(2028, 2, 29), date(2025, 5, 8), date(2030, 6, 1)))
            self.assertEqual(data.dates, expected)

    def test_workplace_default_holidays_cover_year_end_and_new_year(self):
        source = Path(__file__).resolve().parents[1] / "setting" / holidays.WORKPLACE_FILE_NAME
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / holidays.COVERAGE_FILE_NAME).write_text("2026/1/1,2027/12/31\n")
            (folder / holidays.HOLIDAY_FILE_NAME).write_text(
                f"{holidays.DATE_HEADER},{holidays.NAME_HEADER}\n2027/1/1,元日\n", encoding="utf-8",
            )
            (folder / holidays.WORKPLACE_FILE_NAME).write_bytes(source.read_bytes())
            data = holidays.HolidayData.load(folder)
            self.assertEqual(len(data.dates), 12)
            calendar = assign_data.create_calendar(date(2026, 12, 28), date(2027, 1, 4), data.dates)
            self.assertEqual([day.is_holiday() for day in calendar], [False, *([True] * 6), False])
            self.assertTrue(calendar[0].is_akenashi())

    def test_invalid_recurring_workplace_holiday_reports_line(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / holidays.COVERAGE_FILE_NAME).write_text("2026/1/1,2027/12/31\n")
            (folder / holidays.HOLIDAY_FILE_NAME).write_text(
                f"{holidays.DATE_HEADER},{holidays.NAME_HEADER}\n", encoding="utf-8",
            )
            (folder / holidays.WORKPLACE_FILE_NAME).write_text("12/29,休業\n4/31,無効\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, r"workplace_holidays\.csvの2行目.*年/月/日または月/日"):
                holidays.HolidayData.load(folder)

    def test_cancelling_download_confirmation_starts_no_worker(self):
        app = Mock(_busy=False)
        with patch("interface.messagebox.askokcancel", return_value=False) as confirm:
            with patch("interface.Thread") as worker:
                SchedulerApp._download_holidays(app)
        self.assertIn(holiday_update.URL, confirm.call_args.args[1])
        worker.assert_not_called()

    def test_official_update_keeps_workplace_holidays_and_rejects_invalid_replacement(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            workplace = folder / holidays.WORKPLACE_FILE_NAME
            workplace.write_text("2027/12/29,年末休業\n", encoding="utf-8")
            rows = [f"{holidays.DATE_HEADER},{holidays.NAME_HEADER}"]
            for year in range(1955, 2028):
                rows.extend((f"{year}/1/1,元日", f"{year}/11/23,勤労感謝の日"))
            content = "\n".join(rows).encode("cp932")
            holiday_update.install(folder, content)

            cache = folder / holidays.OFFICIAL_CACHE_NAME
            with ZipFile(cache) as archive:
                self.assertEqual(archive.read(holidays.HOLIDAY_FILE_NAME), content)
                self.assertEqual(archive.read(holidays.COVERAGE_FILE_NAME), b"1955/1/1,2027/12/31\n")
            data = holidays.HolidayData.load(folder)
            self.assertEqual(data.last_date, date(2027, 12, 31))
            self.assertIn(date(2027, 12, 29), data.dates)
            with self.assertRaises(ValueError):
                holiday_update.install(folder, "\n".join(rows[:-1]).encode("cp932"))
            with self.assertRaises(ValueError):
                holiday_update.install(folder, "\n".join(rows[:-2]).encode("cp932"))
            with patch("holiday_update.os.replace", side_effect=PermissionError):
                with self.assertRaises(PermissionError):
                    holiday_update.install(folder, content)
            self.assertEqual(holidays.HolidayData.load(folder), data)

    def test_download_reports_connection_failure_and_disallows_redirect(self):
        with patch("holiday_update.HTTPSConnection") as https:
            connection = https.return_value
            connection.request.side_effect = OSError("offline")
            with self.assertRaisesRegex(ValueError, "ネットワーク接続"):
                holiday_update.download()
            connection.close.assert_called_once()

            connection.reset_mock(side_effect=True)
            response = connection.getresponse.return_value.__enter__.return_value
            response.status = 302
            with self.assertRaisesRegex(ValueError, "HTTP 302"):
                holiday_update.download()
            connection.request.assert_called_once_with("GET", holiday_update.CSV_PATH)

    def test_coverage_accepts_empty_month_and_detects_missing_year(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / holidays.COVERAGE_FILE_NAME).write_text("2026/1/1,2026/12/31\n")
            (folder / holidays.HOLIDAY_FILE_NAME).write_text(
                "国民の祝日・休日月日,国民の祝日・休日名称\n2026/11/23,勤労感謝の日\n",
                encoding="cp932",
            )
            data = holidays.HolidayData.load(folder)
            start, end = assign_data.calendar_period(2026, 6, 1)
            self.assertEqual(data.missing_ranges(*assign_data.holiday_period(start, end)), [])
            calendar = assign_data.create_calendar(start, end, data.dates)
            self.assertEqual(sum(day.is_holiday() for day in calendar), 8)

            start, end = assign_data.calendar_period(2026, 11, 3)
            self.assertEqual(
                data.missing_ranges(*assign_data.holiday_period(start, end)),
                [(date(2027, 1, 1), date(2027, 2, 2))],
            )
            start, end = assign_data.calendar_period(2026, 12, 1)
            self.assertEqual(
                data.missing_ranges(*assign_data.holiday_period(start, end)),
                [(date(2027, 1, 1), date(2027, 1, 2))],
            )

    def test_invalid_holiday_reports_line_number(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / holidays.COVERAGE_FILE_NAME).write_text("2026/1/1,2026/12/31\n")
            (folder / holidays.HOLIDAY_FILE_NAME).write_text(
                "国民の祝日・休日月日,国民の祝日・休日名称\n2026/1/99,テスト\n",
                encoding="utf-8-sig",
            )
            with self.assertRaisesRegex(ValueError, "2行目"):
                holidays.HolidayData.load(folder)

    def test_holiday_in_next_month_affects_firstday(self):
        saturday = date(2026, 1, 31)
        two_days = assign_data.create_calendar(saturday, saturday, frozenset())
        three_days = assign_data.create_calendar(
            saturday, saturday, frozenset({date(2026, 2, 2)})
        )
        self.assertTrue(two_days[0].is_firstday())
        self.assertTrue(three_days[0].is_akenashi())
        self.assertFalse(three_days[0].is_firstday())


class SettingsTests(unittest.TestCase):
    def test_load_sixteen_types_and_disambiguate_csv_formats(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "save.csv"
            for keys, count in (
                (LEGACY_TYPE_KEYS, 11), (LEGACY_TYPE_KEYS, 12), (TYPE_KEYS[:-1], 12),
                (TYPE_KEYS, 7), (TYPE_KEYS, 11), (TYPE_KEYS, 16),
            ):
                with self.subTest(fields=len(keys), count=count):
                    rows = list(zip(BASE_KEYS, (2026, 12, 2)))
                    types = tuple(TypeSettings(f"タイプ{index}", member_count=2) for index in range(count))
                    for type_settings in types:
                        rows.extend(zip(keys, type_settings.values()))
                    csv_util.safe_write_csv(path, rows)
                    self.assertEqual(Settings.load(path), Settings(2026, 12, 2, types))

            values = [TypeSettings().values()] * 17
            with self.assertRaisesRegex(ValueError, "1～16"):
                Settings.from_values((2026, 12, 2), values)

    def test_legacy_roundtrip_and_invalid_interval(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "save.csv"
            legacy = (
                "開始年（~2999）,2025\n開始月（1~12）,3\n何ヶ月分作るか（1~24）,6\n"
                'タイプ名（あれば）,"医師,外科"\n人数,10\n最小アサイン間隔,5\n'
                "最小日直アサイン間隔,15\n当直アサイン可,1\n"
                "2連休初日当直可,0\n2連休初日当直優先,1\n"
            )
            path.write_text(legacy, encoding="cp932")
            settings = Settings.load(path)
            self.assertEqual(settings.types[0].label, "医師,外科")
            self.assertFalse(settings.types[0].is_allow_firstday)
            self.assertTrue(settings.types[0].is_prefer_firstday)
            self.assertIsNone(settings.types[0].monthly_day_count)
            self.assertIsNone(settings.types[0].monthly_night_count)
            self.assertFalse(settings.types[0].night_excluded_weekdays)
            self.assertEqual(settings.types[0].min_holiday_streak, 0)
            self.assertFalse(settings.types[0].allow_night_before_holiday)
            settings.save(path)
            self.assertEqual(Settings.load(path), settings)

            path.write_text(legacy.replace("最小アサイン間隔,5", "最小アサイン間隔,0"), encoding="cp932")
            with self.assertRaisesRegex(ValueError, "最小アサイン間隔"):
                Settings.load(path)

    def test_optional_rules_roundtrip_and_invalid_values(self):
        types = (TypeSettings("固定", 2, 3, 10, True, True, False, 1, 0,
                              frozenset({0, 2, 6}), 4, True), TypeSettings())
        with TemporaryDirectory() as directory:
            path = Path(directory) / "save.csv"
            settings = Settings(2026, 12, 2, types)
            settings.save(path)
            self.assertEqual(Settings.load(path), settings)
            member = Settings.load(path).create_members()[1]
            self.assertEqual((member.monthly_day_count, member.monthly_night_count), (1, 0))
            self.assertEqual(member.night_excluded_weekdays, frozenset({0, 2, 6}))
            self.assertEqual(member.min_holiday_streak, 4)
            self.assertTrue(member.allow_night_before_holiday)

            earlier_rows = [
                row for row in path.read_text(encoding="cp932").splitlines()
                if not row.startswith("翌日が休日なら曜日除外を解除,")
            ]
            path.write_text("\n".join(earlier_rows), encoding="cp932")
            earlier_type = Settings.load(path).types[0]
            self.assertEqual(earlier_type.values()[:-1], types[0].values()[:-1])
            self.assertFalse(earlier_type.allow_night_before_holiday)

        base = ("", 1, 1, 1, 1, 1, 0)
        for extensions in [(-1, "", "", 0, 0), ("", 32, "", 0, 0), ("", "", "祝", 0, 0),
                           ("", "", "", 2, 0), ("", "", "", 0, 2)]:
            with self.subTest(values=extensions), self.assertRaises(ValueError):
                TypeSettings.from_values(base + extensions, 1)
        night_disabled = TypeSettings.from_values(("", 1, 1, 1, 0, 1, 0, "", 1, "", 0, 0), 1)
        self.assertFalse(night_disabled.is_allow_night)
        self.assertEqual(night_disabled.monthly_night_count, 1)


class AllocationTests(unittest.TestCase):
    def test_pairing_reserves_only_day_candidate(self):
        settings = Settings.from_values(
            (2026, 5, 1), [("外科", 1, 1, 3, 1, 1, 0), ("内科", 1, 1, 3, 1, 0, 0)]
        )
        friday = assign_data.Assign(2026, 5, 1, 5, True)
        friday.set_is_firstday(True)
        saturday = assign_data.Assign(2026, 5, 2, 6, True)
        members = settings.create_members()
        self.assertTrue(calculator.calc_core([friday, saturday], members))
        self.assertEqual((friday.get_assign_night(), friday.get_assign_day()), ("A", "B"))
        self.assertEqual((saturday.get_assign_night(), saturday.get_assign_day()), ("B", "A"))
        calculator.validate_schedule([friday, saturday], members)
        saturday.set_assign_day("B")
        with self.assertRaisesRegex(ValueError, "重複"):
            calculator.validate_schedule([friday, saturday], members)

    def test_static_failure_reports_date_and_reason_without_retry(self):
        settings = Settings.from_values((2026, 5, 1), [("", 2, 5, 15, 0, 1, 0)])
        start, end = assign_data.calendar_period(2026, 5, 1)
        calendar = assign_data.create_calendar(start, end, frozenset())
        progress = []
        result = calculator.solve_schedule(
            calendar, settings.create_members(),
            progress=lambda *step: progress.append(step), cancelled=lambda: False,
        )
        self.assertEqual(result.status, "impossible")
        self.assertEqual(progress, [])
        self.assertIn("2026/5/1の当直", result.failure.describe())
        self.assertIn("当直不可 2人", result.failure.describe())

    def test_backtracking_recovers_from_later_holiday_failure(self):
        settings = Settings.from_values(
            (2026, 8, 1), [("", 1, 1, 2, 1, 1, 0), ("", 2, 3, 2, 1, 1, 0)]
        )
        calendar = assign_data.create_calendar(date(2026, 8, 1), date(2026, 8, 9), frozenset())
        members = settings.create_members()
        with patch.object(calculator, "_undo_pair", wraps=calculator._undo_pair) as undo:
            success, _ = calculator._try_schedule(
                calendar, members, random.Random(0), lambda: False
            )
        self.assertTrue(success)
        self.assertGreater(undo.call_count, 0)
        calculator.validate_schedule(calendar, members)

    def test_cancellation_undoes_partial_assignment(self):
        settings = Settings(2026, 5, 1, (
            TypeSettings(member_count=1, min_assign=1, min_day_assign=3,
                         monthly_day_count=1, monthly_night_count=1),
            TypeSettings(member_count=9, min_assign=1, min_day_assign=3),
        ))
        start, end = assign_data.calendar_period(2026, 5, 1)
        calendar = assign_data.create_calendar(start, end, frozenset())
        members = settings.create_members()
        checks = iter([False] * 6 + [True] * 2)
        result = calculator.solve_schedule(
            calendar, members, progress=lambda *_: None, cancelled=lambda: next(checks)
        )
        self.assertEqual(result.status, "cancelled")
        self.assertTrue(all(sum(member.assigned_num) == 0 for member in members))
        self.assertTrue(all(day.get_assign_night() == "-" for day in calendar))
        result = calculator.solve_schedule(
            calendar, members, progress=lambda *_: None, cancelled=lambda: False,
        )
        self.assertEqual(result.status, "success")

    def test_each_member_stays_within_caps_each_calendar_month(self):
        settings = Settings(2026, 12, 2, (
            TypeSettings("日直", 2, 4, 15, monthly_day_count=1, monthly_night_count=0),
            TypeSettings("日直・当直", 2, 4, 15, monthly_day_count=1, monthly_night_count=1),
            TypeSettings(member_count=10, min_assign=4),
        ))
        start, end = assign_data.calendar_period(2026, 12, 2)
        calendar = assign_data.create_calendar(start, end, frozenset())
        members = settings.create_members()
        with patch.object(calculator.random, "Random", return_value=random.Random(12)):
            result = calculator.solve_schedule(
                calendar, members, progress=lambda *_: None, cancelled=lambda: False, max_attempts=5,
            )
        self.assertEqual(result.status, "success")
        for month in (12, 1):
            days = Counter(assign.get_assign_day() for assign in calendar if assign.get_month() == month)
            nights = Counter(assign.get_assign_night() for assign in calendar if assign.get_month() == month)
            self.assertTrue(all(days[label] <= 1 for label in "ABCD"))
            self.assertEqual([nights[label] for label in "AB"], [0, 0])
            self.assertTrue(all(nights[label] <= 1 for label in "CD"))

    def test_monthly_cap_resets_at_year_boundary(self):
        calendar = assign_data.create_calendar(date(2026, 12, 31), date(2027, 1, 1), frozenset())
        members = Settings(2026, 12, 2, (
            TypeSettings(member_count=1, min_assign=1, monthly_night_count=1),
        )).create_members()
        result = calculator.solve_schedule(
            calendar, members, progress=lambda *_: None, cancelled=lambda: False,
        )
        self.assertEqual(result.status, "success")
        self.assertEqual([assign.get_assign_night() for assign in calendar], ["A", "A"])

    def test_validation_recounts_assignments_from_calendar(self):
        calendar = assign_data.create_calendar(date(2026, 5, 2), date(2026, 5, 3), frozenset())
        members = Settings(2026, 5, 1, (
            TypeSettings(member_count=1, min_assign=1, min_day_assign=1, monthly_day_count=1),
            TypeSettings(member_count=2, min_assign=1, min_day_assign=1),
        )).create_members()
        for assign, night in zip(calendar, "BC"):
            assign.set_assign_night(night)
            assign.set_assign_day("A")
        with self.assertRaisesRegex(ValueError, "2026/5のAの日直が上限の1回を超えています"):
            calculator.validate_schedule(calendar, members)
        for assign, day in zip(calendar, "CB"):
            assign.set_assign_day(day)
        calculator.validate_schedule(calendar, members)

    def test_monthly_caps_can_backtrack_across_weekends(self):
        settings = Settings(2026, 6, 1, (
            TypeSettings(member_count=1, min_assign=1, min_day_assign=6,
                         monthly_day_count=1, night_excluded_weekdays=frozenset({3})),
            TypeSettings(member_count=1, min_assign=1, min_day_assign=4,
                         monthly_day_count=4, monthly_night_count=1,
                         night_excluded_weekdays=frozenset({0, 1, 2, 6})),
            TypeSettings(member_count=1, min_assign=4, min_day_assign=1, monthly_day_count=1),
            TypeSettings(member_count=1, min_assign=4, min_day_assign=3,
                         is_allow_night=False, monthly_day_count=2),
        ))
        start, end = assign_data.calendar_period(2026, 6, 1)
        calendar = assign_data.create_calendar(start, end, frozenset())
        members = settings.create_members()
        with patch.object(calculator.random, "Random", return_value=random.Random(0)):
            result = calculator.solve_schedule(
                calendar, members, progress=lambda *_: None, cancelled=lambda: False, max_attempts=5,
            )
        self.assertEqual(result.status, "success")
        self.assertEqual(Counter(assign.get_assign_day() for assign in calendar if assign.is_holiday()),
                         {"A": 1, "B": 4, "C": 1, "D": 2})
        self.assertLessEqual(sum(assign.get_assign_night() == "B" for assign in calendar), 1)

    def test_infeasible_monthly_caps_are_reported_without_retries(self):
        start, end = assign_data.calendar_period(2026, 6, 1)
        calendar = assign_data.create_calendar(start, end, frozenset())
        for type_settings in (
            TypeSettings(member_count=2, min_day_assign=1, monthly_day_count=3),
            TypeSettings(member_count=10, monthly_night_count=1),
            TypeSettings(member_count=2, monthly_day_count=31),
        ):
            with self.subTest(settings=type_settings):
                result = calculator.solve_schedule(
                    calendar, Settings(2026, 6, 1, (type_settings,)).create_members(),
                    progress=lambda *_: self.fail("試行前に検出できる条件"), cancelled=lambda: False,
                )
                self.assertEqual(result.status, "impossible")
                self.assertIn("月の上限", result.failure.describe())

    def test_weekday_exclusion_exception_checks_next_day_only(self):
        holidays_in_june = frozenset({date(2026, 6, day) for day in (9, 15, 17)})
        calendar = assign_data.create_calendar(date(2026, 6, 6), date(2026, 6, 16), holidays_in_june)
        strict, with_exception = Settings(2026, 6, 1, (
            TypeSettings(member_count=1, night_excluded_weekdays=frozenset({0, 2, 6})),
            TypeSettings(member_count=1, night_excluded_weekdays=frozenset({0, 2, 6}),
                         allow_night_before_holiday=True),
        )).create_members()
        by_day = {assign.get_date(): assign for assign in calendar}
        for day in (6, 7, 9, 14, 16):
            self.assertEqual(calculator._night_restriction(by_day[day], strict), "曜日指定で当直不可")
        for day in (7, 9):
            self.assertEqual(calculator._night_restriction(by_day[day], with_exception), "曜日指定で当直不可")
        for day in (6, 14, 16):
            self.assertIsNone(calculator._night_restriction(by_day[day], with_exception))
            self.assertIsNone(calculator._day_restriction(by_day[day], with_exception))

    def test_long_holiday_excludes_both_shifts_at_calendar_edges(self):
        new_year = frozenset({date(2026, 12, 30), date(2026, 12, 31), date(2027, 1, 1)})
        member = Settings(2026, 12, 2, (
            TypeSettings(night_excluded_weekdays=frozenset({0, 5, 6}), min_holiday_streak=4,
                         allow_night_before_holiday=True),
        )).create_members()[0]
        for work_date in (date(2026, 12, 30), date(2027, 1, 1), date(2027, 1, 3)):
            with self.subTest(work_date=work_date):
                assign, = assign_data.create_calendar(work_date, work_date, new_year, 4)
                self.assertEqual(calculator._night_restriction(assign, member), "4連休以上の勤務不可")
                self.assertEqual(calculator._day_restriction(assign, member), "4連休以上の勤務不可")
        eve = date(2026, 12, 29)
        assign, = assign_data.create_calendar(eve, eve, new_year, 4)
        self.assertIsNone(calculator._night_restriction(assign, member))
        self.assertTrue(assign.is_akenashi())
        self.assertEqual(
            assign_data.holiday_period(eve, eve, 4), (date(2026, 12, 26), date(2027, 1, 1)),
        )


if __name__ == "__main__":
    unittest.main()
