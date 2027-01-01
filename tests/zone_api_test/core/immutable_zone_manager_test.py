from typing import List

from zone_api.core.device import Device
from zone_api.core.devices.activity_times import ActivityType
from zone_api.core.devices.astro_sensor import AstroSensor
from zone_api.core.devices.global_light_controller import GlobalLightController
from zone_api.core.devices.thermostat import EcobeeThermostat
from zone_api.core.immutable_zone_manager import ImmutableZoneManager
from zone_api.core.neighbor import Neighbor
from zone_api.core.zone_manager import ZoneManager
from zone_api import platform_encapsulator as pe

from zone_api.core.zone import Zone, Level
from zone_api.core.zone_event import ZoneEvent
from zone_api.core.devices.switch import Fan, Light
from zone_api.core.devices.illuminance_sensor import IlluminanceSensor
from zone_api.core.devices.motion_sensor import MotionSensor

from zone_api_test.core.device_test import DeviceTest
from zone_api.models import NumberItem, StringItem, SwitchItem


class ImmutableZoneManagerTest(DeviceTest):
    """ Unit tests for immutable_zone_manager.py. """

    def setUp(self):
        items = [SwitchItem('FF_Kitchen_TestLightName', "OFF"),
                 SwitchItem('TestMotionSensorName', "OFF"),
                 NumberItem('IlluminanceSensorName', None),
                 SwitchItem('BM_Utility_TestFanName', "OFF"),
                 SwitchItem('SharedLight', "OFF"),
                 StringItem('EcobeeName', None),
                 StringItem('EcobeeEventType', None),
                 StringItem('AstroSensorName', None),
                 ]

        self.set_items(items)
        super(ImmutableZoneManagerTest, self).setUp()

        [self.lightItem, self.motionSensorItem, self.illuminanceSensorItem,
         self.fanItem, self.shared_light_item, self.ecobee_name_item, self.ecobee_event_type,
         self.astroSensorItem] = items

        self.motionSensor = MotionSensor(self.motionSensorItem)
        self.light = Light(self.lightItem, 2)
        self.illuminanceSensor = IlluminanceSensor(self.illuminanceSensorItem)
        self.fan = Fan(self.fanItem, 2)
        self.shared_light = Light(self.shared_light_item, 2)
        self.thermostat = EcobeeThermostat(self.ecobee_name_item, self.ecobee_event_type)
        self.astroSensor = AstroSensor(self.astroSensorItem)

        self.dispatched_zones = []

        class MyZone(Zone):
            """ Subclass Zone to simplify the behavior of dispatch_event. """

            def __init__(self, dispatched_list, name, devices: List[Device] = None, level=Level.UNDEFINED,
                         neighbors: List[Neighbor] = None, actions=None, external=False,
                         display_icon=None, display_order=9999):
                super().__init__(name, devices, level, neighbors, actions, external, display_icon, display_order)

                self.dispatched_zones = dispatched_list

            def dispatch_event(self, zone_event, open_hab_events, device, item,
                               immutable_zone_manager, owning_zone=None):

                if zone_event != ZoneEvent.STARTUP:
                    self.dispatched_zones.append(self)
                return True

        self.zone1 = MyZone(self.dispatched_zones, 'Foyer', [self.fan, self.motionSensor, self.shared_light],
                            Level.FIRST_FLOOR)
        self.zone2 = MyZone(self.dispatched_zones, 'Kitchen', [self.light, self.shared_light], Level.FIRST_FLOOR)
        self.zone3 = MyZone(self.dispatched_zones, 'GreatRoom', [self.thermostat], Level.FIRST_FLOOR)
        self.zone4 = MyZone(self.dispatched_zones, 'Virtual', [self.astroSensor], Level.FIRST_FLOOR)

        self.zone_manager = ZoneManager().add_zone(self.zone1).add_zone(self.zone2)
        self.immutable_zm = self.zone_manager.get_immutable_instance()
        self.immutable_zm.start()

    def tearDown(self):
        self.immutable_zm.stop()
        self.zone_manager.stop_auto_report_watch_dog()
        self.fan._cancel_timer()
        self.light._cancel_timer()

        super(ImmutableZoneManagerTest, self).tearDown()

    def testDispatch_itemNameMappableToZone_correctZoneDispatchedFirst(self):
        self.assertTrue(self.immutable_zm.dispatch_event(
            ZoneEvent.MOTION, pe.get_event_dispatcher(), self.light, self.lightItem))
        self.assertEqual(self.dispatched_zones, [self.zone2, self.zone1])

    def testDispatch_itemInMultipleZones_returnsTrue(self):
        self.assertTrue(self.immutable_zm.dispatch_event(
            ZoneEvent.MOTION, pe.get_event_dispatcher(), self.shared_light, self.shared_light_item))
        self.assertTrue(self.zone1 in self.dispatched_zones)
        self.assertTrue(self.zone2 in self.dispatched_zones)

    def testDispatch_itemNotInAnyZone_dispatchToAllZoneAndReturnsTrue(self):
        self.assertTrue(self.immutable_zm.dispatch_event(
            ZoneEvent.MOTION, pe.get_event_dispatcher(), self.illuminanceSensor, self.illuminanceSensorItem))
        self.assertTrue(self.zone1 in self.dispatched_zones, [self.zone1, self.zone2])

    def testIsInVacation_noDeviceImplementVacation_returnsFalse(self):
        self.assertFalse(self.immutable_zm.is_in_vacation())

    def testIsInVacation_oneDeviceImplementVacationButNotInVacation_returnsFalse(self):
        zm = ZoneManager().add_zone(self.zone1).add_zone(self.zone2).add_zone(self.zone3)
        izm = zm.get_immutable_instance()

        self.assertFalse(izm.is_in_vacation())

    def testIsInVacation_inVacationMode_returnsTrue(self):
        self.ecobee_event_type.set_value('vacation')
        zm = ZoneManager().add_zone(self.zone1).add_zone(self.zone2).add_zone(self.zone3)
        izm = zm.get_immutable_instance()

        self.assertTrue(izm.is_in_vacation())

    def testIsLightOnTime_noSensor_returnsNone(self):
        self.assertEqual(None, self.immutable_zm.is_light_on_time())

    def testIsLightOnTime_withSensorIndicatesDayTime_returnsFalse(self):
        self.astroSensorItem.set_value('MORNING')
        izm = ZoneManager().add_zone(self.zone4).get_immutable_instance()
        self.assertFalse(izm.is_light_on_time())

    def testIsLightOnTime_withSensorIndicatesEveningTime_returnsTrue(self):
        self.astroSensorItem.set_value(AstroSensor.LIGHT_ON_TIMES[0])
        izm = ZoneManager().add_zone(self.zone4).get_immutable_instance()
        self.assertTrue(izm.is_light_on_time())

    def testIsLightControlEnabled_noController_returnsTrue(self):
        self.assertTrue(self.immutable_zm.is_light_control_enabled())

    def testIsLightControlEnabled_controllerReflectsAllSwitchItems(self):
        control_items = [SwitchItem('FF_Virtual_DisableLightControlFor_15m', 'OFF'),
                         SwitchItem('FF_Virtual_DisableLightControlFor_30m', 'OFF')]
        controller = GlobalLightController(control_items)
        control_zone = Zone('LightControl', [controller], Level.VIRTUAL)
        izm = ZoneManager().add_zone(control_zone).get_immutable_instance()

        self.assertTrue(izm.is_light_control_enabled())

        control_items[1].on()
        self.assertFalse(izm.is_light_control_enabled())

    def testCreateActivityTimes_missingSystemObj_throwsException(self):
        with self.assertRaises(ValueError) as cm:
            ImmutableZoneManager._create_activity_times({})

        self.assertEqual("Expect 'system' object.", cm.exception.args[0])

    def testCreateActivityTimes_missingActivityTimeObj_throwsException(self):
        yaml_string = """
            system:
              alerts: 3"""
        import io
        import yaml
        config = yaml.safe_load(io.StringIO(yaml_string))

        with self.assertRaises(ValueError) as cm:
            ImmutableZoneManager._create_activity_times(config)

        self.assertEqual("Expect 'system -> activity-times' object.", cm.exception.args[0])

    def testCreateActivityTimes_invalidActivity_throwsException(self):
        yaml_string = """
            system:
              activity-times:
                wakeup: '6:35 - 9'
                lunch: '12:00 - 13:30'
                bad-key: '12:00 - 13:30'"""
        import io
        import yaml
        config = yaml.safe_load(io.StringIO(yaml_string))

        with self.assertRaises(ValueError) as cm:
            ImmutableZoneManager._create_activity_times(config)

        self.assertEqual("'bad-key' is not a valid ActivityType", cm.exception.args[0])

    def testCreateActivityTimes_validActivityTypes_returnSuccessfully(self):
        yaml_string = f"""
            system:
              activity-times:
                {ActivityType.WAKE_UP.value}: '6:35 - 9'
                {ActivityType.LUNCH.value}: '12:00 - 13:30'
                {ActivityType.QUIET.value}: '14:00 - 16:00 20:00 - 22:59'
                {ActivityType.DINNER.value}: '17:50 - 20:00'
                {ActivityType.SLEEP.value}: '23:00 - 7:00'
                {ActivityType.AUTO_ARM_STAY.value}: '20:00 - 2:00'
                {ActivityType.TURN_OFF_PLUGS.value}: '23:00 - 2:00'"""

        import io
        import yaml
        config = yaml.safe_load(io.StringIO(yaml_string))

        activity_times = ImmutableZoneManager._create_activity_times(config)
        self.assertTrue(activity_times is not None)
