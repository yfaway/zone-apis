from datetime import datetime, timedelta
import holidays
from enum import unique, Enum

from zone_api.audio_manager import get_nearby_audio_sink
from zone_api.core.action import action, Action
from zone_api.core.devices.switch import Light
from zone_api.core.event_info import EventInfo
from zone_api.core.immutable_zone_manager import ImmutableZoneManager
from zone_api.core.zone_event import ZoneEvent


@action(events=[ZoneEvent.TIMER], zone_name_pattern='.*Kitchen.*')
class TellKidsToGoToBed(Action):
    """
    If there is one or more lights turned on on the first floor, the first audio message asks kids
    to clean up and prepare to go to bed. The second message is played 5' later

    This action is not applicable from the Friday before Christmas through the day before the first
    Monday after January 1.
    """

    @unique
    class Type(Enum):
        FIRST_NOTICE = 1
        SECOND_NOTICE = 2

    def on_startup(self, event_info: EventInfo):

        # start timer here. Main logic remains in on_action.
        def first_notice_timer_handler():
            if self._is_applicable():
                self.on_action(self.create_timer_event_info(event_info, TellKidsToGoToBed.Type.FIRST_NOTICE))

        def second_notice_timer_handler():
            if self._is_applicable():
                self.on_action(self.create_timer_event_info(event_info, TellKidsToGoToBed.Type.SECOND_NOTICE))

        scheduler = event_info.get_zone_manager().get_scheduler()
        scheduler.every().day.at('20:40').do(first_notice_timer_handler)
        scheduler.every().day.at('20:45').do(second_notice_timer_handler)

    def on_action(self, event_info: EventInfo):
        zone = event_info.get_zone()
        zone_manager: ImmutableZoneManager = event_info.get_zone_manager()

        sink = get_nearby_audio_sink(zone, zone_manager)
        if sink is None:
            self.log_warning(f"{zone.get_name()}: Missing audio device; can't play music.")
            return False

        time_str = datetime.now().strftime("%I:%M")

        if event_info.get_custom_parameter() == TellKidsToGoToBed.Type.FIRST_NOTICE:
            sink.play_message(
                f'Kids, it is {time_str}; please put away everything and prepare to go to bed.')
        else:
            sink.play_message(f'Kids, it is {time_str}; go to bed now.')

            if zone_manager.is_light_control_enabled():
                foyer_zone = None
                for z in zone_manager.get_zones():
                    if z.get_level() == zone.get_level():
                        if "Foyer" in z.get_name():
                            foyer_zone = z
                        else:
                            # z.turn_off_lights(event_info.get_event_dispatcher())
                            pass

                if foyer_zone is not None:
                    for light in foyer_zone.get_devices_by_type(Light):
                        light.turn_on(event_info.get_event_dispatcher()) # type: ignore

        return True

    # noinspection PyMethodMayBeStatic
    def _is_applicable(self, now=None):
        """Returns whether the next day is a school day, excluding the Christmas break."""
        now = now or datetime.now()

        christmas = datetime(now.year if now.month == 12 else now.year - 1, 12, 25)
        friday_before_christmas = christmas - timedelta(days=(christmas.weekday() - 4) % 7 or 7)
        january_first = datetime(christmas.year + 1, 1, 1)
        january_second = january_first + timedelta(days=1)
        first_monday_after_new_year = january_second + timedelta(days=(-january_second.weekday()) % 7)

        if friday_before_christmas <= now < first_monday_after_new_year:
            return False

        if (0 <= now.weekday() < 4) or now.weekday() == 6:  # Mon - Thursday and Sunday
            tomorrow = now + timedelta(days=1)
            tomorrow_is_holiday = tomorrow.date() in holidays.country_holidays("CA")
            if tomorrow_is_holiday:
                return False

            if now.month >= 9 or now.month <= 5:  # Between Sept and June 20
                return True
            elif now.month == 6:
                return now.day <= 20
            else:
                return False
        else:
            return False

