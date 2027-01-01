from unittest.mock import patch

from zone_api import platform_encapsulator as pe
from zone_api.core.actions.simulate_nighttime_presence import SimulateNighttimePresence
from zone_api.core.devices.astro_sensor import AstroSensor
from zone_api.core.devices.global_light_controller import GlobalLightController
from zone_api.core.devices.switch import Light
from zone_api.core.devices.thermostat import EcobeeThermostat

from zone_api.core.event_info import EventInfo
from zone_api.core.map_parameters import MapParameters
from zone_api.core.zone import Zone
from zone_api.core.zone_event import ZoneEvent
from zone_api_test.core.device_test import DeviceTest, create_zone_manager
from zone_api.models import StringItem, SwitchItem


class SimulateNighttimePresenceTest(DeviceTest):
    """ Unit tests for SimulateNighttimePresence. """

    def setUp(self):
        items = [SwitchItem('_testLight1', "OFF"),
                 SwitchItem('_testLight2', "OFF"),
                 StringItem('_testAstroItem', None),
                 StringItem('_testThermostatName', None),
                 StringItem('_testThermostatState', None),
                 SwitchItem('FF_Virtual_DisableLightControlFor_15m', 'OFF')
                 ]
        self.set_items(items)
        super(SimulateNighttimePresenceTest, self).setUp()

        self.light1_item, self.light2_item, self.astro_item, self.thermostat_name, self.thermostat_state, \
            self.light_control_item = items

        self.light1 = Light(self.light1_item, 2)
        self.light2 = Light(self.light2_item, 2)
        self.astro = AstroSensor(self.astro_item)
        self.thermostat = EcobeeThermostat(self.thermostat_name, self.thermostat_state)
        self.light_controller = GlobalLightController([self.light_control_item])

        parameters = MapParameters({'SimulateNighttimePresence.minimumLightOnDurationInMinutes': 1/60,
                                    'SimulateNighttimePresence.maximumLightOnDurationInMinutes': 3/60,
                                    })
        self.action = SimulateNighttimePresence(parameters)
        self.zone1 = Zone("foyer", [self.light1])
        self.zone2 = Zone("great-room", [self.light2, self.astro, self.thermostat])
        control_zone = Zone("light control", [self.light_controller])

        self.izm = create_zone_manager([self.zone1, self.zone2, control_zone])

    def tearDown(self):
        self.thermostat_state.set_value('not vacation')
        self.action.cancel_timer()

        super(SimulateNighttimePresenceTest, self).tearDown()

    def testOnAction_lightOnEventButNotInVacation_returnsFalse(self):
        event_info = EventInfo(ZoneEvent.ASTRO_LIGHT_ON, self.astro_item, self.zone2,
                               self.izm, pe.get_event_dispatcher())
        value = self.action.on_action(event_info)
        self.assertFalse(value)

    def testOnAction_vacationOnEventButNotInLightOnTime_returnsFalse(self):
        self.thermostat_state.set_value(EcobeeThermostat.VACATION_EVENT_TYPE)
        self.astro_item.set_value("DAY")
        event_info = EventInfo(ZoneEvent.VACATION_MODE_ON, self.thermostat_state, self.zone2,
                               self.izm, pe.get_event_dispatcher())
        value = self.action.on_action(event_info)
        self.assertFalse(value)

    def testOnAction_vacationOnEvent_returnsTrue(self):
        self.thermostat_state.set_value(EcobeeThermostat.VACATION_EVENT_TYPE)
        self.astro_item.set_value("EVENING")

        event_info = EventInfo(ZoneEvent.VACATION_MODE_ON, self.thermostat_state, self.zone2,
                               self.izm, pe.get_event_dispatcher(), self.thermostat)
        self.invoke_and_assert_simulation_running(event_info)

    def testOnAction_lightOnEvent_returnsTrue(self):
        self.thermostat_state.set_value(EcobeeThermostat.VACATION_EVENT_TYPE)
        self.astro_item.set_value("EVENING")

        event_info = EventInfo(ZoneEvent.ASTRO_LIGHT_ON, self.astro_item, self.zone2,
                               self.izm, pe.get_event_dispatcher(), self.astro)
        self.invoke_and_assert_simulation_running(event_info)

        #time.sleep(6)  # wait for timer to kick in for multiple iterations
        #self.assertTrue(self.action.iteration_count > 1)
        #self.action.cancel_timer()

    def testOnAction_lightControlDisabled_waitsUntilEnabledToStartSimulation(self):
        self.thermostat_state.set_value(EcobeeThermostat.VACATION_EVENT_TYPE)
        self.astro_item.set_value("EVENING")
        self.light_control_item.on()
        event_info = EventInfo(ZoneEvent.ASTRO_LIGHT_ON, self.astro_item, self.zone2,
                               self.izm, pe.get_event_dispatcher(), self.astro)

        with patch('zone_api.core.actions.simulate_nighttime_presence.Timer') as timer_class, \
                patch('zone_api.core.actions.simulate_nighttime_presence.random.randint', return_value=2):
            self.assertTrue(self.action.on_action(event_info))
            self.assertIsNotNone(self.action.timer)
            self.assertEqual(2, timer_class.call_args.args[0])
            self.assertFalse(self.light1.is_on())
            self.assertFalse(self.light2.is_on())

            self.light_control_item.off()
            timer_class.call_args.args[1]()

            self.assertEqual(1, self.action.iteration_count)
            self.assertEqual(2, timer_class.call_count)
            self.assertTrue(self.light1.is_on() or self.light2.is_on())

    def testOnAction_lightControlDisabledDuringSimulation_rechecksUntilEnabled(self):
        self.thermostat_state.set_value(EcobeeThermostat.VACATION_EVENT_TYPE)
        self.astro_item.set_value("EVENING")
        event_info = EventInfo(ZoneEvent.ASTRO_LIGHT_ON, self.astro_item, self.zone2,
                               self.izm, pe.get_event_dispatcher(), self.astro)

        with patch('zone_api.core.actions.simulate_nighttime_presence.Timer') as timer_class, \
                patch('zone_api.core.actions.simulate_nighttime_presence.random.randint', return_value=2):
            self.action.on_action(event_info)
            self.light_control_item.on()

            next_iteration = timer_class.call_args.args[1]
            lights_before_pause_retry = (self.light1.is_on(), self.light2.is_on())
            next_iteration()

            self.assertEqual(2, timer_class.call_count)
            self.assertEqual(2, timer_class.call_args.args[0])
            self.assertIsNotNone(self.action.timer)
            self.assertEqual(lights_before_pause_retry, (self.light1.is_on(), self.light2.is_on()))

            self.light_control_item.off()
            resume_iteration = timer_class.call_args.args[1]
            resume_iteration()

            self.assertEqual(2, self.action.iteration_count)
            self.assertEqual(3, timer_class.call_count)
            self.assertIsNotNone(self.action.timer)

    def testOnAction_lightOffEvent_returnsTrue(self):
        self.thermostat_state.set_value(EcobeeThermostat.VACATION_EVENT_TYPE)
        self.astro_item.set_value("EVENING")

        # turn on light simulation first
        event_info = EventInfo(ZoneEvent.ASTRO_LIGHT_ON, self.astro_item, self.zone2,
                               self.izm, pe.get_event_dispatcher(), self.astro)
        self.invoke_and_assert_simulation_running(event_info)

        # light off
        event_info = EventInfo(ZoneEvent.ASTRO_LIGHT_OFF, self.astro_item, self.zone2,
                               self.izm, pe.get_event_dispatcher(), self.astro)
        self.invoke_and_assert_simulation_turned_off(event_info)

    def testOnAction_bedTimeEvent_returnsTrue(self):
        self.thermostat_state.set_value(EcobeeThermostat.VACATION_EVENT_TYPE)
        self.astro_item.set_value(AstroSensor.BED_TIME)

        # turn on light simulation first
        event_info = EventInfo(ZoneEvent.ASTRO_LIGHT_ON, self.astro_item, self.zone2,
                               self.izm, pe.get_event_dispatcher(), self.astro)
        self.invoke_and_assert_simulation_running(event_info)

        # light off
        event_info = EventInfo(ZoneEvent.ASTRO_BED_TIME, self.astro_item, self.zone2,
                               self.izm, pe.get_event_dispatcher(), self.astro)
        self.invoke_and_assert_simulation_turned_off(event_info)

    def testOnAction_vacationModeOffEvent_returnsTrue(self):
        self.thermostat_state.set_value(EcobeeThermostat.VACATION_EVENT_TYPE)
        self.astro_item.set_value("EVENING")

        # turn on light simulation first
        event_info = EventInfo(ZoneEvent.ASTRO_LIGHT_ON, self.astro_item, self.zone2,
                               self.izm, pe.get_event_dispatcher(), self.astro)
        self.invoke_and_assert_simulation_running(event_info)

        # light off
        event_info = EventInfo(ZoneEvent.VACATION_MODE_OFF, self.thermostat_state, self.zone2,
                               self.izm, pe.get_event_dispatcher(), self.thermostat)
        self.invoke_and_assert_simulation_turned_off(event_info)

    def invoke_and_assert_simulation_running(self, event_info):
        value = self.action.on_action(event_info)
        self.assertTrue(value)
        self.assertTrue(self.light1.is_on() or self.light2.is_on())

    def invoke_and_assert_simulation_turned_off(self, event_info):
        value = self.action.on_action(event_info)
        self.assertTrue(value)
        self.assertTrue(not self.light1.is_on() and not self.light2.is_on())
        self.assertTrue(self.action.timer is None)
