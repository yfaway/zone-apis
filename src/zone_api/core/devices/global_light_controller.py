from typing import List

from zone_api.core.device import Device
from zone_api.models import SwitchItem


class GlobalLightController(Device):
    """
    Controls whether automatic light management is enabled globally. This is an optional device. If not present, 
    automatic light management is always enabled. If present, automatic light management is enabled if and only if all
    of the switches are off. This system does not turn off the switches automatically, it is up to the user to turn 
    them off when they want automatic light management to be enabled again.
    """

    def __init__(self, switch_items: List[SwitchItem]):
        if not switch_items:
            raise ValueError('switch_items must not be empty')

        super().__init__(switch_items[0], switch_items[1:])
        self._switch_items = list(switch_items)

    def is_light_control_enabled(self) -> bool:
        return not any(item.is_on() for item in self._switch_items)
