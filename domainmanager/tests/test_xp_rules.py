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

    def test_stops_at_the_age_category_limit(self):
        self.age.lvluplimit = 3
        self.age.save()
        cp = CharacterProperty.objects.create(character=self.character(xp=100), property=self.strength, value=3)
        self.lvlup(cp)
        self.assertEqual(cp.value, 3)
        self.assertFalse(Xpspent.objects.filter(character=cp.character).exists())


class AdvancedLevelUpTest(GameTestCase):

    def test_stops_at_the_age_category_limit(self):
        self.age.advancedlvluplimit = 2
        self.age.startingabilities = 10
        self.age.save()
        cp = CharacterProperty.objects.create(character=self.character(), property=self.strength, value=2)
        self.login(1)
        self.client.post(f'/domainmanager/advancedlvlup/{cp.pk}/raise')
        cp.refresh_from_db()
        self.assertEqual(cp.value, 2)

    def test_finished_character_cannot_move_creation_points(self):
        character = self.character()
        character.finished = True
        character.save()
        cp = CharacterProperty.objects.create(character=character, property=self.strength, value=2)
        self.login(1)
        self.assertEqual(self.client.post(f'/domainmanager/advancedlvlup/{cp.pk}/lower').status_code, 404)
        cp.refresh_from_db()
        self.assertEqual(cp.value, 2)
