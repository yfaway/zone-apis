import time
from typing import Union, cast

from zone_api import platform_encapsulator as pe
from zone_api.core.device import Device
from zone_api.models import DimmerItem, PlayerItem, StringItem, SwitchItem
from zone_api.music_streams import MusicStream

MAX_SAY_WAIT_TIME_IN_SECONDS = 30


class ChromeCastAudioSink(Device):
    """
    Represents a ChromeCast audio sink.
    """

    def __init__(self, sink_name, player_item, volume_item: DimmerItem, title_item, idling_item, out_current_stream_item=None):
        """
        Ctor

        :param str sink_name: the sink name for voice and audio play. The sink
            name can be retrieved by running "openhab-cli console" and then
            "smarthome:audio sinks".
        :param PlayerItem player_item:
        :param NumberItem volume_item:
        :param StringItem title_item:
        :param SwitchItemItem idling_item:
        :param StringItem out_current_stream_item: the optional item to display the current music stream name
        :raise ValueError: if any parameter is invalid
        """
        Device.__init__(self, StringItem(f'Chromecast-{sink_name}', None),
                        [player_item, volume_item, title_item, idling_item])

        self._sink_name = sink_name

        self._volume_item = volume_item
        self._title_item = title_item
        self._player_item = player_item
        self._idling_item = idling_item
        self._out_current_stream_item = out_current_stream_item

        self.streamUrl = None
        self.lastTtsMessage: Union[str, None] = None

        self._testMode = False
        self._testLastCommand = None

        self._lastCommandTimestamp = time.time()
        self._lastCommand = None

    def play_message(self, message, volume=50):
        """
        Play the given message on one or more ChromeCast and wait till it finishes 
        (up to MAX_SAY_WAIT_TIME_IN_SECONDS seconds). Afterward, pause the player.
        After this call, cast.isActive() will return False.

        If self._testMode is True, no message will be sent to the cast.

        :param str message: the message to tts
        :param int volume: the volume value, 0 to 100 inclusive
        :return: boolean True if success; False if stream name is invalid.
        :raise: ValueError if volume is not in the 0 - 100 inclusive range, or if\
        message is None or empty.
        """
        if volume < 0 or volume > 100:
            raise ValueError('volume must be between 0 and 100')

        if message is None or '' == message:
            raise ValueError('message must not be null or empty')

        was_active = self.is_active()
        previous_volume = int(self._volume_item.percentage())

        self._volume_item.set_percentage(volume)
        if not self._testMode:
            pe.play_text_to_speech_message(self.get_sink_name(), message)
        else:
            self._testLastCommand = 'playMessage'

        self.lastTtsMessage = message

        if not self._testMode:
            # Wait until the cast is available again or a specific number of seconds 
            # has passed. This is a workaround for the limitation that the OpenHab
            # 'say' method is non-blocking.
            seconds = 5
            time.sleep(seconds)

            while seconds <= MAX_SAY_WAIT_TIME_IN_SECONDS:
                if self._has_title():  # this means the announcement is still happening.
                    time.sleep(1)
                    seconds += 1
                else:  # announcement is finished.
                    seconds = MAX_SAY_WAIT_TIME_IN_SECONDS + 1

            self.pause()

        if was_active:
            self._volume_item.set_percentage(previous_volume)
            self.resume()

        return True

    def play_sound_file(self, local_file, duration_in_secs, volume=None):
        """
        Plays the provided local sound file. See '/etc/openhab/sound'.

        :param volume:
        :param str local_file: a sound file located in '/etc/openhab/sound'
        :param int duration_in_secs: the duration of the sound file in seconds
        :rtype: boolean
        """

        self._lastCommandTimestamp = time.time()
        self._lastCommand = local_file

        if self._testMode:
            self._testLastCommand = 'playSoundFile'
            return True

        was_active = self.is_active()
        previous_volume = int(self._volume_item.percentage())

        if volume is not None:
            self._volume_item.set_percentage(volume)

        pe.play_local_audio_file(self.get_sink_name(), local_file)

        if was_active:
            time.sleep(duration_in_secs + 1)
            self._volume_item.set_percentage(previous_volume)
            self.resume()

        return True

    def play_stream(self, url_or_stream: Union[str, MusicStream], volume=None):
        """
        Play the given stream url.

        :param volume:
        :param str url_or_stream: a string Url or a MusicStream object
        :return: boolean True if success; False if stream name is invalid.
        """

        if volume is not None and (volume < 0 or volume > 100):
            raise ValueError('volume must be between 0 and 100.')

        if url_or_stream is None:
            raise ValueError('url_or_stream must be specified.')

        if self._testMode:
            self._testLastCommand = 'playStream'
            return True

        if volume is not None:
            self._volume_item.set_percentage(volume)

        if isinstance(url_or_stream, MusicStream):
            url = url_or_stream.url
            if self._out_current_stream_item is not None:
                self._out_current_stream_item.set_value(url_or_stream.name)
        else:
            url = url_or_stream

        if url is not None:
            pe.clear_audio_tream(self.get_sink_name())
            pe.play_stream_url(self.get_sink_name(), url)
            self.streamUrl = url

        return True

    def pause(self):
        """
        Pauses the chrome cast player.
        """
        if self._testMode:
            self._testLastCommand = 'pause'
            return

        cast(PlayerItem, self._player_item).pause()

    def resume(self):
        """
        Resumes playing.
        """

        if self._testMode:
            self._testLastCommand = 'resume'
            return

        pe.play_stream_url(self.get_sink_name(), self.get_stream_url())
        cast(PlayerItem, self._player_item).play()

    def is_active(self):
        """
        Return true if the chromecast is playing something.
        """
        return not cast(SwitchItem, self._idling_item).is_on() and cast(PlayerItem, self._player_item).is_playing()

    def _has_title(self):
        """
        :rtype: bool
        """
        title = self._title_item.get_value()
        return title is not None and title != ''

    def get_stream_url(self):
        """
        Returns the current stream Uri or None if no stream set.

        :rtype: str
        """
        return self.streamUrl

    def get_last_tts_message(self) -> Union[str, None]:
        """
        :rtype: str
        """
        return self.lastTtsMessage

    def get_sink_name(self):
        """
        Return the sink name for Voice.say and Audio.playStream usages.

        :rtype: str
        """
        return self._sink_name

    def _set_test_mode(self):
        self._testMode = True
        self._testLastCommand = None

    def _get_last_test_command(self):
        return self._testLastCommand
