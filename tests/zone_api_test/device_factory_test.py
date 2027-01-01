from unittest.mock import MagicMock

from zone_api.device_factory import create_global_light_controller
from zone_api.models import SwitchItem

from zone_api_test.core.device_test import DeviceTest


class DeviceFactoryTest(DeviceTest):
    def setUp(self):
        self.items = [
            SwitchItem('FF_Virtual_DisableLightControlFor_30m', 'OFF'),
            SwitchItem('FF_Virtual_DisableLightControlFor_15m', 'OFF'),
            SwitchItem('VT_OtherSwitch', 'OFF'),
            SwitchItem('VT_DisableLightControlFor_10m', 'OFF'),
        ]
        self.set_items(self.items)
        super().setUp()

        self.zone_manager = MagicMock()
        self.zone_manager.get_items.return_value = self.items

    def testCreateGlobalLightController_gathersMatchingItemsOnce(self):
        self.assertIsNone(create_global_light_controller(self.zone_manager, self.items[0]))

        controller = create_global_light_controller(self.zone_manager, self.items[1])

        self.assertIsNotNone(controller)
        self.assertEqual(self.items[1::-1], controller.get_all_items())
        self.assertIsNone(create_global_light_controller(self.zone_manager, self.items[0]))
        self.assertIsNone(create_global_light_controller(self.zone_manager, self.items[3]))