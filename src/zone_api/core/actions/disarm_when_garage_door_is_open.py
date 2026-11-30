from threading import Timer
from typing import List

from zone_api import security_manager as sm
from zone_api.core.devices.contact import GarageDoor
from zone_api.core.devices.network_presence import NetworkPresence
from zone_api.core.parameters import positive_number_validator, ParameterConstraint, Parameters
from zone_api.core.zone_event import ZoneEvent
from zone_api.core.action import action, Action


@action(events=[ZoneEvent.DOOR_OPEN], has_all_devices=[GarageDoor], external=True)
class DisarmWhenGarageDoorIsOpen(Action):
    """
    Automatically disarm after the garage door is open and a network device is connected to WiFi.
    (indicates that a owner has just got home).
    """

    @staticmethod
    def supported_parameters() -> List[ParameterConstraint]:
        return Action.supported_parameters() + \
               [ParameterConstraint.optional('internalInSeconds', positive_number_validator),
                ParameterConstraint.optional('maximumIntervalCount', positive_number_validator)
                ]

    def __init__(self, parameters: Parameters):
        super().__init__(parameters)

        # Max wait time of 2 * 90 = 180 seconds.
        self.interval_in_seconds = self.parameters().get(self, self.supported_parameters()[-2].name(), 2)
        self.max_interval_count = self.parameters().get(self, self.supported_parameters()[-1].name(), 90)
        self.timer = None

    # noinspection PyMethodMayBeStatic
    def on_action(self, event_info):
        events = event_info.get_event_dispatcher()
        zone_manager = event_info.get_zone_manager()

        if not sm.has_security_system(zone_manager):
            return False

        if sm.is_unarmed(zone_manager):
            return False

        network_devices = zone_manager.get_devices_by_type(NetworkPresence)
        if len(network_devices) == 0:
            return False

        past_period_in_secs = 3 * 60
        initial_occupied_count = sum(1 for device in network_devices if device.is_occupied(past_period_in_secs))
        timer_count = 0

        def timer_handler():
            nonlocal timer_count

            occupied_count = sum(1 for device in network_devices if device.is_occupied(past_period_in_secs))

            if occupied_count > initial_occupied_count:
                sm.disarm(zone_manager, events)
                self.log_info("Owner arrives home; disarmed.")
            elif timer_count < self.max_interval_count:
                timer_count += 1

                self.timer = Timer(self.interval_in_seconds, timer_handler)
                self.timer.start()
            else:
                self.log_info("No owner detected; won't disarm.")

        timer_handler()

        return True
