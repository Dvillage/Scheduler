# ----------------------------------
# 勤務表の作成を妨げていたケースの回帰テスト
# ----------------------------------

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
import holiday_update
import holidays
from interface import SchedulerApp
from settings import Settings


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
            settings.save(path)
            self.assertEqual(Settings.load(path), settings)

            path.write_text(legacy.replace("最小アサイン間隔,5", "最小アサイン間隔,0"), encoding="cp932")
            with self.assertRaisesRegex(ValueError, "最小アサイン間隔"):
                Settings.load(path)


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
        settings = Settings.from_values((2026, 5, 1), [("", 10, 1, 3, 1, 1, 0)])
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


if __name__ == "__main__":
    unittest.main()
