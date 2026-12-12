"""The XP and creation rules must hold on the server, not only in the buttons the page shows."""
from unittest import mock

from domainmanager import views
from domainmanager.models import CharacterProperty, CharacterShopping, Domain, Property, Xpspent
from domainmanager.logic import characterTools
from domainmanager.templatetags import customTags

from .test_characterization import STAT, GameTestCase

ACCEPTED = CharacterShopping.STATUS.accepted


class LevelUpTest(GameTestCase):

    def lvlup(self, cp):
        self.login(1)
        self.client.post(f'/domainmanager/lvlup/{cp.pk}')
        cp.refresh_from_db()

    def test_button_shows_with_exactly_enough_xp(self):
        character = self.character(xp=6)
        cp = CharacterProperty.objects.create(character=character, property=self.strength, value=2)  # (2 + 1) * 2 = 6
        self.assertEqual(customTags.renderLvlUpButton(cp.pk, cp.value)['xpCost'], 6)
        self.lvlup(cp)  # and the server agrees
        self.assertEqual(cp.value, 3)
