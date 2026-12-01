from zone_api import security_manager as sm
from zone_api.alert import Alert
from zone_api.core.action import action, Action
from zone_api.core.devices.contact import Door, GarageDoor
from zone_api.core.parameters import Parameters
from zone_api.core.zone_event import ZoneEvent


NEIGHBOR_DOOR_RECENTLY_OPENED_SECONDS = 15
GARAGE_DOOR_OPEN_ANNOUNCEMENT = "The garage door is open."


@action(events=[ZoneEvent.DOOR_OPEN], has_all_devices=[GarageDoor], external=True)
class AnnounceGarageDoorOpen(Action):
    """Announce a garage door opening unless a neighboring door was just opened."""

    def __init__(self, parameters: Parameters):
        super().__init__(parameters)

    def on_action(self, event_info):
        zone = event_info.get_zone()
        zone_manager = event_info.get_zone_manager()

        if sm.is_armed_away(zone_manager):
            return False

        neighboring_doors = [
            door
            for neighboring_zone in zone.get_neighbor_zones(zone_manager)
            if neighboring_zone.is_internal()
            for door in neighboring_zone.get_devices_by_type(Door)
        ]
        if any(door.was_recently_activated(NEIGHBOR_DOOR_RECENTLY_OPENED_SECONDS)
               for door in neighboring_doors):
            return False

        alert = Alert.create_audio_warning_alert(GARAGE_DOOR_OPEN_ANNOUNCEMENT)
        return self.send_notification(zone_manager, alert)
