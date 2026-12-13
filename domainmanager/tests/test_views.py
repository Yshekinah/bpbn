"""Player and GM views that the other test files don't reach."""
from domainmanager.models import Character

from .test_security import FixtureTestCase


class SireSearchTest(FixtureTestCase):
    """The sire search on character creation finds characters of the player's own domain only."""

    def setUp(self):
        self.login(1)  # Budapest

    def search(self, text):
        return self.client.post('/domainmanager/charactersheet/siresearch/', {'search_text': text})

    def test_finds_characters_of_the_own_domain(self):
        response = self.search('Sarah')
        self.assertEqual(list(response.context['sires']), [Character.objects.get(pk=48)])  # 55 is in Warsaw

    def test_get_and_missing_text_are_rejected_without_an_error(self):
        self.assertEqual(self.client.get('/domainmanager/charactersheet/siresearch/').status_code, 405)
        self.assertEqual(self.client.post('/domainmanager/charactersheet/siresearch/').status_code, 200)

