"""The XP and creation rules must hold on the server, not only in the buttons the page shows."""
from unittest import mock

from domainmanager import views
from domainmanager.models import CharacterProperty, CharacterShopping, Domain, Property, Xpspent
from domainmanager.logic import characterTools
from domainmanager.templatetags import customTags

from .test_characterization import STAT, GameTestCase

ACCEPTED = CharacterShopping.STATUS.accepted


def otherRequestFirst(model, change):
    """Stands in for get_object_or_404 in the views: after the object is read, a second request
    (a double-click) changes it in the database, as if it had run in between."""
    real = views.get_object_or_404

    def fetch(fetchModel, *args, **kwargs):
        obj = real(fetchModel, *args, **kwargs)
        if fetchModel is model:
            model.objects.filter(pk=obj.pk).update(**change)
        return obj

    return mock.patch('domainmanager.views.get_object_or_404', side_effect=fetch)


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

    def test_double_click_raises_and_charges_once(self):
        cp = CharacterProperty.objects.create(character=self.character(xp=100), property=self.strength, value=2)
        with otherRequestFirst(CharacterProperty, {'value': 3}):
            self.lvlup(cp)
        self.assertEqual(cp.value, 3)  # raised once, by the other click
        self.assertFalse(Xpspent.objects.filter(character=cp.character).exists())  # which also paid for it; this one charges nothing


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


class PurchaseTest(GameTestCase):

    def buy(self, character, prop):
        self.login(1)
        self.client.post(f'/domainmanager/charactershopping/{character.pk}/buy', {'property': prop.pk})
        return CharacterShopping.objects.filter(character=character, property=prop).last()

    def accept(self, item):
        self.login(3, staff=True)  # Budapest GM
        return self.client.post(f'/domainmanager/adminshopping_validation/{item.pk}/{item.hash_gm}/{ACCEPTED}')

    def test_shop_saves_only_what_it_offers(self):
        character = self.character(xp=3)
        CharacterProperty.objects.create(character=character, property=self.strength)
        self.types[STAT.disciplines].xpinitialprize = 4
        self.types[STAT.disciplines].save()
        warsaw = Property.objects.create(name='Warsaw only', type=self.types[STAT.talents], domain=Domain.objects.get(pk=2))
        for prop in (self.strength, self.dominate, warsaw):  # owned, too expensive, other domain
            self.assertIsNone(self.buy(character, prop))
        self.assertIsNotNone(self.buy(character, self.athletics))

    def test_gm_cannot_accept_what_the_character_cannot_afford(self):
        character = self.character(xp=5)
        first, second = self.buy(character, self.dominate), self.buy(character, self.athletics)  # 3 XP each
        self.accept(first)
        response = self.accept(second)
        self.assertContains(self.client.get(response.url), 'not enough XP')
        second.refresh_from_db()
        self.assertEqual(second.approvedbygm, CharacterShopping.STATUS.waiting)
        self.assertEqual(characterTools.getXPforCharacter(character), 2)
        self.assertFalse(CharacterProperty.objects.filter(character=character, property=self.athletics).exists())

    def test_gm_cannot_accept_a_property_twice(self):
        character = self.character(xp=10)
        first = self.buy(character, self.dominate)
        second = CharacterShopping.objects.create(character=character, property=self.dominate, hash_gm='x')
        self.accept(first)
        self.accept(second)
        self.assertEqual(CharacterProperty.objects.filter(character=character, property=self.dominate).count(), 1)
        self.assertEqual(characterTools.getXPforCharacter(character), 7)

    def test_flaw_is_accepted_without_xp(self):
        character = self.character(xp=3)  # the shop lists a flaw only with its type's initial price in XP
        self.accept(self.buy(character, self.flaw))
        self.assertEqual(characterTools.getXPforCharacter(character), 5)  # a flaw gives XP

    def test_double_click_on_accept_adds_once(self):
        character = self.character(xp=10)
        item = self.buy(character, self.dominate)
        with otherRequestFirst(CharacterShopping, {'approvedbygm': ACCEPTED}):
            self.accept(item)
        self.assertFalse(CharacterProperty.objects.filter(character=character, property=self.dominate).exists())
        self.assertEqual(characterTools.getXPforCharacter(character), 10)
