from zone_api import platform_encapsulator as pe
from zone_api.core.actions.announce_garage_door_open import (
    GARAGE_DOOR_OPEN_ANNOUNCEMENT,
    AnnounceGarageDoorOpen,
)
from zone_api.core.devices.contact import Door, GarageDoor
from zone_api.core.map_parameters import MapParameters
from zone_api.core.neighbor import Neighbor, NeighborType
from zone_api.core.zone import Level, Zone
from zone_api.core.zone_event import ZoneEvent
from zone_api.models import SwitchItem
from zone_api_test.core.device_test import DeviceTest, create_zone_manager
from zone_api.core.event_info import EventInfo


class AnnounceGarageDoorOpenTest(DeviceTest):
    def setUp(self):
        self.sink, sink_items = self.create_audio_sink()
        self.alarm_partition, alarm_items = self.create_alarm_partition()
        self.garage_door_item = SwitchItem("GarageDoor", "OFF")
        self.foyer_door_item = SwitchItem("FoyerDoor", "OFF")
        self.mudroom_door_item = SwitchItem("MudroomDoor", "OFF")
        self.porch_door_item = SwitchItem("PorchDoor", "OFF")
        self.unrelated_door_item = SwitchItem("UnrelatedDoor", "OFF")

        self.set_items(sink_items + alarm_items + [
            self.garage_door_item,
            self.foyer_door_item,
            self.mudroom_door_item,
            self.porch_door_item,
            self.unrelated_door_item,
        ])
        super().setUp()

        self.garage_door = GarageDoor(self.garage_door_item)
        self.foyer_door = Door(self.foyer_door_item)
        self.mudroom_door = Door(self.mudroom_door_item)
        self.porch_door = Door(self.porch_door_item)
        self.unrelated_door = Door(self.unrelated_door_item)
        self.action = AnnounceGarageDoorOpen(MapParameters({}))

        self.foyer_zone = Zone(
            "Foyer",
            [self.sink, self.alarm_partition, self.foyer_door],
            Level.FIRST_FLOOR,
        )
        self.mudroom_zone = Zone(
            "Mudroom",
            [self.mudroom_door],
            Level.FIRST_FLOOR,
        )
        self.porch_zone = Zone.create_external_zone(
            "porch",
            Level.FIRST_FLOOR,
        ).add_device(self.porch_door)
        self.unrelated_zone = Zone(
            "Unrelated",
            [self.unrelated_door],
            Level.FIRST_FLOOR,
        )
        self.garage_zone = Zone.create_external_zone("garage").add_device(self.garage_door)
        self.garage_zone = self.garage_zone.add_action(self.action)
        self.garage_zone = self.garage_zone.add_neighbor(
            Neighbor(self.foyer_zone.get_id(), NeighborType.OPEN_SPACE)
        )
        self.garage_zone = self.garage_zone.add_neighbor(
            Neighbor(self.mudroom_zone.get_id(), NeighborType.CLOSED_SPACE)
        )
        self.garage_zone = self.garage_zone.add_neighbor(
            Neighbor(self.porch_zone.get_id(), NeighborType.OPEN_SPACE)
        )
        self.zone_manager = create_zone_manager([
            self.foyer_zone,
            self.mudroom_zone,
            self.porch_zone,
            self.unrelated_zone,
            self.garage_zone,
        ])

    def _invoke_action(self):
        event_info = EventInfo(
            ZoneEvent.DOOR_OPEN,
            self.garage_door_item,
            self.garage_zone,
            self.zone_manager,
            pe.get_event_dispatcher(),
        )
        return self.action.on_action(event_info)

    def testOnAction_notArmedAwayAndFoyerDoorNotRecentlyOpened_announces(self):
        self.assertTrue(self._invoke_action())
        self.assertEqual(GARAGE_DOOR_OPEN_ANNOUNCEMENT, self.sink.get_last_tts_message())
        self.assertIsNone(self.zone_manager.get_alert_manager()._lastEmailedSubject)

    def testOnAction_armedAway_doesNotAnnounce(self):
        self.alarm_partition.arm_away(pe.get_event_dispatcher())

        self.assertFalse(self._invoke_action())
        self.assertIsNone(self.sink.get_last_tts_message())

    def testOnAction_armedStay_announces(self):
        self.alarm_partition.arm_stay(pe.get_event_dispatcher())

        self.assertTrue(self._invoke_action())
        self.assertEqual(GARAGE_DOOR_OPEN_ANNOUNCEMENT, self.sink.get_last_tts_message())
        self.assertIsNone(self.zone_manager.get_alert_manager()._lastEmailedSubject)

    def testOnAction_foyerDoorRecentlyOpened_doesNotAnnounce(self):
        self.foyer_door.update_last_activated_timestamp()

        self.assertFalse(self._invoke_action())
        self.assertIsNone(self.sink.get_last_tts_message())

    def testOnAction_doorInAnotherNeighboringZoneRecentlyOpened_doesNotAnnounce(self):
        self.mudroom_door.update_last_activated_timestamp()

        self.assertFalse(self._invoke_action())
        self.assertIsNone(self.sink.get_last_tts_message())

    def testOnAction_nonNeighboringDoorRecentlyOpened_announces(self):
        self.unrelated_door.update_last_activated_timestamp()

        self.assertTrue(self._invoke_action())
        self.assertEqual(GARAGE_DOOR_OPEN_ANNOUNCEMENT, self.sink.get_last_tts_message())

    def testOnAction_externalNeighborDoorRecentlyOpened_announces(self):
        self.porch_door.update_last_activated_timestamp()

        self.assertTrue(self._invoke_action())
        self.assertEqual(GARAGE_DOOR_OPEN_ANNOUNCEMENT, self.sink.get_last_tts_message())
