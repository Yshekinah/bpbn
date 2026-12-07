from datetime import date
from unittest import mock

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase

from domainmanager.logic import characterTools
from domainmanager.models import Action, Boon, CharacterCreation, CharacterProperty, CharacterShopping, Downtime


class RandomStringTest(SimpleTestCase):

    def test_uses_cryptographic_randomness(self):
        with mock.patch('domainmanager.logic.characterTools.secrets.choice', return_value='x') as choice:
            self.assertEqual(characterTools.random_string(5), 'xxxxx')
        self.assertEqual(choice.call_count, 5)

    def test_matches_url_pattern(self):
        # the validation URLs accept [A-Za-z0-9]+ and the hash fields hold 20 characters
        value = characterTools.random_string()
        self.assertRegex(value, r'^[A-Za-z0-9]{20}$')


class FixtureTestCase(TestCase):
    """Fixture users: 1 owns characters 1 and 48, 2 owns character 2 (all domain 1, Budapest);
    5 owns characters 54 and 55 (domain 2, Warsaw). None of them is a superuser."""
    fixtures = ['dump.json']

    def login(self, user_id, staff=False):
        user = User.objects.get(pk=user_id)
        user.is_staff = staff
        user.save()
        self.client.force_login(user)


class AccessControlTest(FixtureTestCase):
    """User 1 tries to read or change things that belong to user 2's character 2."""

    def setUp(self):
        self.login(1)

    def test_foreign_charactersheet_is_404(self):
        CharacterCreation.objects.create(character_id=2)
        self.assertEqual(self.client.get('/domainmanager/charactersheet/2').status_code, 404)

    def test_cannot_cancel_foreign_purchase(self):
        item = CharacterShopping.objects.create(character_id=2)
        self.assertEqual(self.client.post(f'/domainmanager/charactershopping/2/{item.pk}/cancel').status_code, 404)
        # own character in the URL, foreign item
        self.assertEqual(self.client.post(f'/domainmanager/charactershopping/1/{item.pk}/cancel').status_code, 404)
        self.assertTrue(CharacterShopping.objects.filter(pk=item.pk).exists())

    def test_can_cancel_own_purchase(self):
        item = CharacterShopping.objects.create(character_id=1)
        self.client.post(f'/domainmanager/charactershopping/1/{item.pk}/cancel')
        self.assertFalse(CharacterShopping.objects.filter(pk=item.pk).exists())

    def test_cannot_level_up_foreign_property(self):
        prop = CharacterProperty.objects.create(character_id=2, property_id=1, value=1)
        self.assertEqual(self.client.post(f'/domainmanager/lvlup/{prop.pk}').status_code, 404)
        CharacterCreation.objects.create(character_id=2)
        self.assertEqual(self.client.post(f'/domainmanager/advancedlvlup/{prop.pk}/raise').status_code, 404)
        prop.refresh_from_db()
        self.assertEqual(prop.value, 1)

    def test_unknown_property_or_action_is_404_not_500(self):
        self.assertEqual(self.client.post('/domainmanager/lvlup/999999').status_code, 404)
        self.assertEqual(self.client.post('/domainmanager/advancedlvlup/1/explode').status_code, 404)

    def test_cannot_edit_foreign_downtime_action(self):
        downtime = Downtime.objects.create(name='Q1', start=date(2026, 1, 1), end=date(2026, 3, 31))
        action = Action.objects.create(character_id=2, downtime=downtime)
        self.assertEqual(self.client.get(f'/domainmanager/characteraction_edit/{action.pk}').status_code, 404)
        self.assertEqual(self.client.post(f'/domainmanager/characteraction_edit/{action.pk}').status_code, 404)

    def test_cannot_create_character_for_another_player(self):
        response = self.client.post('/domainmanager/character_create/', {'player': 2})
        self.assertIn('player', response.context['form'].errors)


class GmDomainTest(FixtureTestCase):
    """Staff user 5 (Warsaw) must not approve items of Budapest characters; staff user 3 (Budapest) may."""

    def setUp(self):
        self.item = CharacterShopping.objects.create(character_id=1, property_id=48, hash_gm='h' * 20)  # Budapest
        self.boon = Boon.objects.create(master_id=48, slave_id=1, category_id=1, hash_gm='g' * 20)

    def approve(self):
        accepted = CharacterShopping.STATUS.accepted
        shop = self.client.post(f'/domainmanager/adminshopping_validation/{self.item.pk}/{"h" * 20}/{accepted}')
        boon = self.client.post(f'/domainmanager/adminboon_validation/{self.boon.pk}/{"g" * 20}/{Boon.STATUS.accepted}')
        self.item.refresh_from_db()
        self.boon.refresh_from_db()
        return shop.status_code, boon.status_code

    def test_gm_of_other_domain_cannot_approve(self):
        self.login(5, staff=True)
        self.assertEqual(self.approve(), (404, 404))
        self.assertEqual(self.item.approvedbygm, CharacterShopping.STATUS.waiting)
        self.assertEqual(self.boon.approvedbygm, Boon.STATUS.waiting)

    def test_gm_of_own_domain_can_approve(self):
        self.login(3, staff=True)
        self.assertEqual(self.approve(), (302, 302))
        self.assertEqual(self.item.approvedbygm, CharacterShopping.STATUS.accepted)
        self.assertEqual(self.boon.approvedbygm, Boon.STATUS.accepted)
