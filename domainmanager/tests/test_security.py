from unittest import mock

from django.test import SimpleTestCase

from domainmanager.logic import characterTools


class RandomStringTest(SimpleTestCase):

    def test_uses_cryptographic_randomness(self):
        with mock.patch('domainmanager.logic.characterTools.secrets.choice', return_value='x') as choice:
            self.assertEqual(characterTools.random_string(5), 'xxxxx')
        self.assertEqual(choice.call_count, 5)

    def test_matches_url_pattern(self):
        # the validation URLs accept [A-Za-z0-9]+ and the hash fields hold 20 characters
        value = characterTools.random_string()
        self.assertRegex(value, r'^[A-Za-z0-9]{20}$')
