import unittest
from unittest.mock import patch

from zone_api.environment_canada import ENV_CANADA_REQUEST_TIMEOUT_SECONDS, EnvCanada


class EnvCanadaTest(unittest.TestCase):
    """ 
    Acceptance + unit tests for environment_canada.py. Certain tests will hit EnvCanada website directly.
    """
    def testRetrieveHourlyForecast_hourCountAboveThreshold_throwsException(self):
        with self.assertRaises(ValueError) as cm:
            EnvCanada.retrieve_hourly_forecast('Ottawa', 25)

        self.assertEqual("hourCount must be between 1 and 24.", cm.exception.args[0])

    def testRetrieveHourlyForecast_hourCountBelowThreshold_throwsException(self):
        with self.assertRaises(ValueError) as cm:
            EnvCanada.retrieve_hourly_forecast('Ottawa', 0)

        self.assertEqual("hourCount must be between 1 and 24.", cm.exception.args[0])

    def testRetrieveHourlyForecast_invalidCity_throwsException(self):
        with self.assertRaises(ValueError) as cm:
            EnvCanada.retrieve_hourly_forecast('blah')

        self.assertEqual("Can't map city name to URL for blah", cm.exception.args[0])

    def testHttpRequests_useConfiguredTimeout(self):
        with patch('zone_api.environment_canada.requests.get') as get, \
                patch('zone_api.environment_canada.pe.log_error'):
            get.return_value.text = ''
            EnvCanada.retrieve_hourly_forecast('Ottawa', 1)
            EnvCanada.retrieve_alert('Ottawa')

        self.assertEqual(
            [ENV_CANADA_REQUEST_TIMEOUT_SECONDS] * 2,
            [call.kwargs['timeout'] for call in get.call_args_list],
        )

    def testRetrieveHourlyForecast_validCity_returnsForecast(self):
        forecasts = EnvCanada.retrieve_hourly_forecast('Ottawa')
        self.assertTrue(len(forecasts) > 0)

        for forecast in forecasts:
            self.assertTrue(forecast.get_forecast_time() >= 0)
            self.assertTrue(len(forecast.get_condition()) > 0)
            self.assertTrue(len(forecast.get_precipitation_probability()) > 0)

    def testRetrieveHourlyForecast_validUrl_returnsForecast(self):
        forecasts = EnvCanada.retrieve_hourly_forecast(
            'ottawa',
            24)
        self.assertEqual(24, len(forecasts))

        for forecast in forecasts:
            self.assertTrue(forecast.get_forecast_time() >= 0)
            self.assertTrue(len(forecast.get_condition()) > 0)
            self.assertTrue(len(forecast.get_precipitation_probability()) > 0)

    def testRetrieveAlert_validCity_returnsForecast(self):
        alert, url, raw_data = EnvCanada.retrieve_alert('ottawa')
        self.assertTrue(len(url) > 0)

        if 'No alerts in effect.' in raw_data:
            self.assertTrue(alert is None)
        else:
            self.assertTrue(len(alert) > 0) # type: ignore
