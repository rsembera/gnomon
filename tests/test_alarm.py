"""Session alert logic: when the tile flashes and what a click does."""

import time
from datetime import datetime

import pytest

from core import alarm

# 14:00:00 local time on an ordinary day.
NOW = time.mktime((2026, 10, 7, 14, 0, 0, 0, 0, -1))
END = NOW + 50 * 60   # 14:50
WARN = END - 5 * 60   # 14:45


def hm(stamp):
    moment = datetime.fromtimestamp(stamp)
    return (moment.hour, moment.minute, moment.second)


class TestSessionEnd:
    """The half of the day is the sooner one: no alert is 12 hours away."""

    morning = NOW - 2.5 * 3600  # 11:30

    def test_12_20_am_typed_at_11_30_am_means_12_20_pm(self):
        end = alarm.session_end(0, 20, self.morning)
        assert hm(end) == (12, 20, 0) and end - self.morning == 50 * 60

    def test_2_50_am_typed_at_2_pm_means_2_50_pm(self):
        assert alarm.session_end(2, 50, NOW) == END

    def test_the_right_half_is_left_alone(self):
        assert alarm.session_end(14, 50, NOW) == END

    def test_a_pm_time_typed_in_the_evening_crosses_midnight(self):
        evening = NOW + 9.5 * 3600  # 23:30
        end = alarm.session_end(12, 10, evening)  # "12:10 PM" meant as 00:10
        assert hm(end) == (0, 10, 0) and end - evening == 40 * 60

    @pytest.mark.parametrize("hour", range(24))
    def test_never_more_than_12_hours_away(self, hour):
        for minute in (0, 1, 29, 59):
            assert 0 < alarm.session_end(hour, minute, NOW + 17) - (NOW + 17) <= 12 * 3600


class TestEndTime:
    def test_later_today(self):
        end = alarm.next_occurrence(14, 50, NOW)
        assert end == END and hm(end) == (14, 50, 0)

    def test_a_time_already_past_means_tomorrow(self):
        end = alarm.next_occurrence(9, 0, NOW)
        assert hm(end) == (9, 0, 0)
        assert 18 * 3600 < end - NOW < 20 * 3600

    def test_this_very_minute_means_tomorrow_not_now(self):
        assert alarm.next_occurrence(14, 0, NOW + 20) > NOW + 23 * 3600

    def test_default_is_the_next_fifty_past(self):
        assert hm(alarm.default_end(50, NOW)) == (14, 50, 0)
        assert hm(alarm.default_end(50, NOW + 55 * 60)) == (15, 50, 0)

    def test_default_is_never_only_moments_away(self):
        # 14:47: offering 14:50 would be useless; offer 15:50.
        assert hm(alarm.default_end(50, NOW + 47 * 60)) == (15, 50, 0)

    def test_set_up_just_before_a_session_offers_its_end_not_its_start(self):
        # Sessions on the hour: at 14:50, for 15:00 to 16:00, offer 16:00.
        assert hm(alarm.default_end(0, NOW + 50 * 60)) == (16, 0, 0)
        # Fifty-minute hours: at 14:40, for 15:00 to 15:50, offer 15:50.
        assert hm(alarm.default_end(50, NOW + 40 * 60)) == (15, 50, 0)

    def test_default_follows_the_minute_last_used(self):
        assert hm(alarm.default_end(20, NOW)) == (14, 20, 0)
        assert hm(alarm.default_end(0, NOW)) == (15, 0, 0)


class TestSequence:
    def test_idle_then_warning_then_ended(self):
        a = alarm.arm(END, 5, NOW)
        assert alarm.phase(a, WARN - 1) == alarm.IDLE
        assert alarm.phase(a, WARN) == alarm.WARNING
        assert alarm.phase(a, END - 1) == alarm.WARNING
        assert alarm.phase(a, END) == alarm.ENDED

    def test_no_alarm_never_flashes(self):
        assert alarm.phase(None, NOW) == alarm.IDLE
        assert alarm.flashing(None, NOW) is None
        assert alarm.acknowledge(None, NOW) is None

    def test_flashes_from_the_warning_until_clicked(self):
        a = alarm.arm(END, 5, NOW)
        assert alarm.flashing(a, WARN - 1) is None
        assert alarm.flashing(a, WARN) == alarm.WARNING
        a = alarm.acknowledge(a, WARN + 10)
        assert a is not None and a.warn_acked
        assert alarm.flashing(a, WARN + 11) is None
        assert alarm.flashing(a, END - 1) is None

    def test_flashes_again_at_the_end_until_clicked(self):
        a = alarm.acknowledge(alarm.arm(END, 5, NOW), WARN)
        assert alarm.flashing(a, END) == alarm.ENDED
        assert alarm.acknowledge(a, END + 5) is None  # finished

    def test_unanswered_warning_becomes_the_end_flash(self):
        a = alarm.arm(END, 5, NOW)
        assert alarm.flashing(a, END - 1) == alarm.WARNING
        assert alarm.flashing(a, END) == alarm.ENDED

    def test_a_click_while_quiet_changes_nothing(self):
        a = alarm.arm(END, 5, NOW)
        assert alarm.acknowledge(a, NOW + 60) == a

    def test_zero_warning_skips_straight_to_the_end(self):
        a = alarm.arm(END, 0, NOW)
        assert alarm.flashing(a, END - 1) is None
        assert alarm.flashing(a, END) == alarm.ENDED

    @pytest.mark.parametrize("minutes", [1, 2, 3, 4, 5])
    def test_each_warning_length_starts_on_time(self, minutes):
        a = alarm.arm(END, minutes, NOW)
        assert alarm.flashing(a, END - 60 * minutes - 1) is None
        assert alarm.flashing(a, END - 60 * minutes) == alarm.WARNING

    def test_warning_is_kept_between_zero_and_five(self):
        assert alarm.arm(END, 12, NOW).warn_minutes == 5
        assert alarm.arm(END, -3, NOW).warn_minutes == 0

    def test_set_inside_the_warning_window_does_not_flash_at_once(self):
        a = alarm.arm(END, 5, END - 180)  # three minutes to go
        assert a.warn_acked
        assert alarm.flashing(a, END - 170) is None
        assert alarm.flashing(a, END) == alarm.ENDED

    def test_end_flash_gives_up_after_the_limit(self):
        a = alarm.arm(END, 5, NOW)
        assert alarm.flashing(a, END + alarm.END_FLASH_LIMIT - 1) == alarm.ENDED
        assert not alarm.is_spent(a, END + alarm.END_FLASH_LIMIT - 1)
        assert alarm.flashing(a, END + alarm.END_FLASH_LIMIT) is None
        assert alarm.is_spent(a, END + alarm.END_FLASH_LIMIT)

    def test_flash_alternates_by_the_second(self):
        assert alarm.flash_on(1000.0) and alarm.flash_on(1000.9)
        assert not alarm.flash_on(1001.0)
        assert alarm.flash_on(1002.0)


class TestDescribe:
    def test_twelve_and_twenty_four_hour(self):
        a = alarm.arm(END, 5, NOW)
        assert alarm.describe(a, NOW, twenty_four=False) == "2:50 p.m., 5 min warning"
        assert alarm.describe(a, NOW, twenty_four=True) == "14:50, 5 min warning"

    def test_no_warning(self):
        assert alarm.describe(alarm.arm(END, 0, NOW), NOW, False) == "2:50 p.m., no warning"

    def test_the_wrong_half_of_the_day_is_visible(self):
        # At 2 p.m., meaning 2:50 p.m. but entering 2:50 AM: the menu must show it.
        wrong = alarm.arm(alarm.next_occurrence(2, 50, NOW), 5, NOW)
        assert alarm.describe(wrong, NOW, False) == "2:50 a.m. tomorrow, 5 min warning"
        # In the morning, meaning 10:50 a.m. but entering 10:50 PM: same day, still caught.
        morning = NOW - 4 * 3600  # 10:00
        late = alarm.arm(alarm.next_occurrence(22, 50, morning), 5, morning)
        assert alarm.describe(late, morning, False) == "10:50 p.m., 5 min warning"

    def test_noon_and_midnight(self):
        morning = NOW - 4 * 3600
        noon = alarm.arm(alarm.next_occurrence(12, 0, morning), 0, morning)
        assert alarm.describe(noon, morning, False) == "12:00 p.m., no warning"
        midnight = alarm.arm(alarm.next_occurrence(0, 0, NOW), 0, NOW)
        assert alarm.describe(midnight, NOW, False) == "12:00 a.m. tomorrow, no warning"

    def test_24_hour_times_stay_bare(self):
        a = alarm.arm(alarm.next_occurrence(2, 50, NOW), 5, NOW)
        assert alarm.describe(a, NOW, True) == "02:50 tomorrow, 5 min warning"

    def test_a_session_that_ended_before_midnight_is_not_tomorrow(self):
        end = alarm.next_occurrence(23, 55, NOW)
        assert alarm.describe(alarm.Alarm(end), end + 6 * 60, False) == "11:55 p.m., 5 min warning"

    def test_tomorrow_is_said_out_loud(self):
        # A mistyped (already past) end time arms for tomorrow; the menu says so.
        a = alarm.arm(alarm.next_occurrence(9, 0, NOW), 5, NOW)
        assert alarm.describe(a, NOW, False) == "9:00 a.m. tomorrow, 5 min warning"


class TestLiteralEnd:
    """A 24-hour form has no a.m./p.m. to be left over: taken as typed."""

    def test_21_00_typed_at_8_00_means_21_00(self):
        eight = NOW - 6 * 3600
        end = alarm.session_end(21, 0, eight, literal=True)
        assert hm(end) == (21, 0, 0) and end - eight == 13 * 3600

    def test_the_12_hour_reading_of_the_same_is_9_00(self):
        eight = NOW - 6 * 3600
        assert hm(alarm.session_end(21, 0, eight)) == (9, 0, 0)


class TestJustPassed:
    """2:50 typed at 2:51 is a slip, not a request for 2:50 tomorrow."""

    def test_a_minute_ago(self):
        assert alarm.just_passed(14, 50, END + 60)

    def test_this_very_minute(self):
        assert alarm.just_passed(14, 50, END + 30)

    def test_either_half_of_the_day_on_a_12_hour_form(self):
        assert alarm.just_passed(2, 50, END + 60)
        assert not alarm.just_passed(2, 50, END + 60, literal=True)

    def test_still_to_come_is_not_passed(self):
        assert not alarm.just_passed(14, 50, NOW)
        assert not alarm.just_passed(14, 50, END - 1)

    def test_more_than_an_hour_ago_is_the_next_time_round(self):
        assert alarm.just_passed(14, 50, END + alarm.JUST_PASSED - 1)
        assert not alarm.just_passed(14, 50, END + alarm.JUST_PASSED)

    def test_just_after_midnight(self):
        midnight = NOW + 10 * 3600  # 00:00 the next day
        assert alarm.just_passed(23, 55, midnight + 120)
        assert not alarm.just_passed(0, 30, midnight + 120)
