from datetime import datetime, timedelta
from unittest.mock import patch

from zone_api import platform_encapsulator as pe
from zone_api.core.actions.tell_kids_to_go_to_bed import TellKidsToGoToBed
from zone_api.core.devices.switch import Light
from zone_api.core.map_parameters import MapParameters

from zone_api_test.core.device_test import DeviceTest, create_zone_manager
from zone_api.core.event_info import EventInfo
from zone_api.core.zone import Zone, Level
from zone_api.core.zone_event import ZoneEvent
from zone_api.models import SwitchItem


class TellKidsToGoToBedTest(DeviceTest):
    """ Unit tests for TellKidsToGoToBed. """

    def setUp(self):
        self.sink, items = self.create_audio_sink()

        items.append(SwitchItem('Light1', "OFF"))
        items.append(SwitchItem('Light2', "OFF"))
        self.light1_item = items[-2]
        self.light2_item = items[-1]

        self.set_items(items)
        super(TellKidsToGoToBedTest, self).setUp()

        self.kitchen_light = Light(self.light1_item, 5)
        self.foyer_light = Light(self.light2_item, 5)

        self.action = TellKidsToGoToBed(MapParameters({}))

        self.foyer = Zone('Foyer', [self.foyer_light], Level.FIRST_FLOOR)
        self.kitchen = Zone('kitchen', [self.kitchen_light, self.sink], Level.FIRST_FLOOR).add_action(self.action)
        self.zm = create_zone_manager([self.foyer, self.kitchen])

    def tearDown(self):
        self.foyer_light._cancel_timer()
        self.kitchen_light._cancel_timer()

        super(TellKidsToGoToBedTest, self).tearDown()

    def testOnAction_firstNotice_returnsTrue(self):
        event_info = EventInfo(ZoneEvent.TIMER, None, self.kitchen, self.zm, pe.get_event_dispatcher())
        value = self.action.on_action(
            self.action.create_timer_event_info(event_info, TellKidsToGoToBed.Type.FIRST_NOTICE))
        self.assertTrue(value)

        self.assertTrue('put away everything' in self.sink.get_last_tts_message()) # type: ignore

    def testOnAction_secondNotice_returnsTrue(self):
        self.foyer_light.get_item().off()
        self.kitchen_light.get_item().on()

        event_info = EventInfo(ZoneEvent.TIMER, None, self.kitchen, self.zm, pe.get_event_dispatcher())
        value = self.action.on_action(
            self.action.create_timer_event_info(event_info, TellKidsToGoToBed.Type.SECOND_NOTICE))
        self.assertTrue(value)

        self.assertTrue('go to bed now' in self.sink.get_last_tts_message()) # type: ignore
        # self.assertFalse(self.kitchen_light.is_on())
        self.assertTrue(self.foyer_light.is_on())

    def testIsApplicable_excludesChristmasBreakForFutureYears(self):
        with patch('zone_api.core.actions.tell_kids_to_go_to_bed.holidays.country_holidays',
                   return_value=set()):
            for year in range(datetime.now().year, datetime.now().year + 2): # next 2 years
                christmas = datetime(year, 12, 25)
                friday_before_christmas = christmas - timedelta(days=(christmas.weekday() - 4) % 7 or 7)
                january_second = datetime(year + 1, 1, 2)
                first_monday_after_new_year = january_second + timedelta(days=(-january_second.weekday()) % 7)

                self.assertTrue(self.action._is_applicable(friday_before_christmas - timedelta(days=1)))
                last_day_of_break = first_monday_after_new_year - timedelta(days=1)
                middle_day_of_break = friday_before_christmas + timedelta(
                    days=(last_day_of_break - friday_before_christmas).days // 2)

                for day in (friday_before_christmas, middle_day_of_break, last_day_of_break):
                    self.assertFalse(self.action._is_applicable(day),
                                     f"Expected {day.date()} to be in the Christmas break")
                self.assertTrue(self.action._is_applicable(first_monday_after_new_year))
