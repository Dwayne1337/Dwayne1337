import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from xml.etree import ElementTree

from activity import fetch, periods, render


class ActivityTest(unittest.TestCase):
    def setUp(self):
        self.windows = list(periods(datetime(2024, 3, 5, tzinfo=timezone.utc)))

    def test_calendar(self):
        self.assertEqual(len(self.windows), 12)
        self.assertEqual(self.windows[0][0].month, 4)
        self.assertEqual(self.windows[-2][1].day, 29)
        for (_, end), (start, _) in zip(self.windows, self.windows[1:]):
            self.assertEqual(end + timedelta(seconds=1), start)

    @patch('activity.subprocess.check_output')
    def test_differences(self, call):
        call.return_value = b'''{"data":{"user":{
          "m0":{"restrictedContributionsCount":8,"contributionCalendar":{"totalContributions":10}},
          "m1":{"restrictedContributionsCount":9,"contributionCalendar":{"totalContributions":13},
                "totalCommitContributions":3,"totalPullRequestContributions":1}
        }}}'''
        self.assertEqual(fetch(self.windows[:2]), ([(10, 8), (3, 1)], 3, 1))
        query = call.call_args.args[0][-1]
        self.assertEqual(query.count('from:"2023-04-01'), 2)
        self.assertNotIn('repository', query)

    def test_themes_and_empty_rows(self):
        for dark in (True, False):
            for hidden in (0, 7):
                svg = render(self.windows, ([(7, hidden)] * 12, 0, 0), dark)
                root = ElementTree.fromstring(svg)
                self.assertEqual(len(root.findall('.//{*}rect')), 12)
                self.assertIn('84 contributions', svg)
                self.assertIn(f'{hidden*12} private', svg)

    def test_inconsistent_data(self):
        with self.assertRaises(ValueError):
            render(self.windows, ([(3, 4)] * 12, 0, 0), False)
