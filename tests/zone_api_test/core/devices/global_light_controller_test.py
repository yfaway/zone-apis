from zone_api.core.devices.global_light_controller import GlobalLightController
from zone_api.models import SwitchItem

from zone_api_test.core.device_test import DeviceTest


class GlobalLightControllerTest(DeviceTest):
    def setUp(self):
        self.items = [
            SwitchItem('FF_Virtual_DisableLightControlFor_15m', 'OFF'),
            SwitchItem('FF_Virtual_DisableLightControlFor_30m', 'OFF'),
        ]
        self.set_items(self.items)
        super().setUp()

        self.controller = GlobalLightController(self.items)

    def testGetAllItems_includesPrimaryAndAdditionalSwitchItems(self):
        self.assertEqual(self.items, self.controller.get_all_items())
        self.assertIs(self.items[0], self.controller.get_item())

    def testIsLightControlEnabled_noSwitchIsOn_returnsTrue(self):
        self.assertTrue(self.controller.is_light_control_enabled())

    def testIsLightControlEnabled_anySwitchIsOn_returnsFalse(self):
        self.items[1].on()

        self.assertFalse(self.controller.is_light_control_enabled())

    def testConstructor_noItems_raisesValueError(self):
        with self.assertRaises(ValueError):
            GlobalLightController([])
