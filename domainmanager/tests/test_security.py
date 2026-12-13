import io
import tempfile
from datetime import date, timedelta
from unittest import mock

import PIL.Image
from django.contrib.auth.models import User
from django.contrib.staticfiles import finders
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models import ProtectedError
from django.test import Client, SimpleTestCase, TestCase, override_settings

from domainmanager.logic import characterTools
from domainmanager.models import (Action, Boon, Character, CharacterCreation, CharacterProperty, CharacterShopping,
                                  Domain, Downtime, Event, News, Person, Property, SchreckNet, Vision, Xpearned,
                                  Xpspent)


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


class PostOnlyTest(FixtureTestCase):
    """State-changing URLs refuse GET (no change) and are protected by CSRF."""

    def setUp(self):
        self.login(1)

    def test_get_is_refused(self):
        for url in ['/domainmanager/setfinish/1', '/domainmanager/setlevelup/1/yes', '/domainmanager/setquickedit/1/yes',
                    '/domainmanager/lvlup/1', '/domainmanager/advancedlvlup/1/raise', '/domainmanager/logout',
                    '/domainmanager/charactershopping/1/1/cancel', f'/domainmanager/characterboon_validation/53/{"x" * 20}/4',
                    f'/domainmanager/adminshopping_validation/1/{"x" * 20}/2', f'/domainmanager/adminboon_validation/53/{"x" * 20}/2']:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 405)
        self.assertFalse(Character.objects.get(pk=1).levelup)

    def test_post_without_csrf_token_is_refused(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(User.objects.get(pk=1))
        self.assertEqual(client.post('/domainmanager/setlevelup/1/yes').status_code, 403)
        self.assertFalse(Character.objects.get(pk=1).levelup)

    def test_pages_carry_the_post_helper_with_a_csrf_token(self):
        CharacterCreation.objects.create(character_id=1)
        html = self.client.get('/domainmanager/charactersheet/1').content.decode()
        self.assertIn('function postTo(url)', html)
        self.assertRegex(html, r"token\.value = '[A-Za-z0-9]{32,}';")
        self.assertIn('postTo("/domainmanager/setlevelup/1/yes")', html)


class BoonValidationTest(FixtureTestCase):
    """Boon from master character 48 (user 1) to slave character 2 (user 2)."""

    def setUp(self):
        self.boon = Boon.objects.create(master_id=48, slave_id=2, category_id=1, hash_slave='s' * 20, hash_master='m' * 20)

    def answer(self, hash, answer):
        response = self.client.post(f'/domainmanager/characterboon_validation/{self.boon.pk}/{hash}/{answer}')
        self.boon.refresh_from_db()
        return response.status_code

    def test_slave_can_accept(self):
        self.login(2)
        self.assertEqual(self.answer('s' * 20, Boon.STATUS.accepted), 302)
        self.assertEqual(self.boon.approvedbyslave, Boon.STATUS.accepted)

    def test_hash_alone_is_not_enough(self):
        self.login(1)  # owns the master, not the slave
        self.assertEqual(self.answer('s' * 20, Boon.STATUS.accepted), 404)
        self.assertEqual(self.boon.approvedbyslave, Boon.STATUS.waiting)

    def test_wrong_hash_or_answer_changes_nothing(self):
        self.login(2)
        self.assertEqual(self.answer('w' * 20, Boon.STATUS.accepted), 404)
        self.assertEqual(self.answer('s' * 20, 99), 404)
        self.assertEqual(self.answer('s' * 20, Boon.STATUS.resolved), 404)  # only the master resolves
        self.assertEqual(self.boon.approvedbyslave, Boon.STATUS.waiting)


class ShoppingValidationTest(FixtureTestCase):

    def test_purchase_is_charged_only_once(self):
        self.login(3, staff=True)  # Budapest staff
        item = CharacterShopping.objects.create(character_id=1, property_id=48, hash_gm='h' * 20)
        url = f'/domainmanager/adminshopping_validation/{item.pk}/{"h" * 20}/{CharacterShopping.STATUS.accepted}'
        self.client.post(url)
        spent = Xpspent.objects.filter(character_id=1).count()
        self.client.post(url)
        self.assertEqual(Xpspent.objects.filter(character_id=1).count(), spent)
        self.assertEqual(CharacterProperty.objects.filter(character_id=1, property_id=48).count(), 1)

    def test_invalid_answer_is_refused(self):
        self.login(3, staff=True)
        item = CharacterShopping.objects.create(character_id=1, property_id=48, hash_gm='h' * 20)
        self.assertEqual(self.client.post(f'/domainmanager/adminshopping_validation/{item.pk}/{"h" * 20}/5').status_code, 404)
        item.refresh_from_db()
        self.assertEqual(item.approvedbygm, CharacterShopping.STATUS.waiting)


EVIL = '<b>kept</b><script>alert("x")</script><img src="x" onerror="alert(1)">'


class RichTextXssTest(FixtureTestCase):
    """Rich text keeps its formatting but loses scripts and event handlers, on every page that shows it."""

    def setUp(self):
        self.login(1)  # character 1: domain Budapest, vision and SchreckNet level >= 0

    def assertSafe(self, html):
        self.assertIn('<b>kept</b>', html)
        self.assertNotIn('<script>alert', html)
        self.assertNotIn('onerror', html)

    def test_news(self):
        news = News.objects.create(caption='c', preface=EVIL, content=EVIL, author_id=1)
        news.domains.add(1)
        self.assertSafe(self.client.get('/domainmanager/').content.decode())

    def test_visions_and_schrecknet(self):
        Vision.objects.create(caption='c', preface=EVIL, content=EVIL, domain_id=1, author_id=1, visionlevel=0)
        SchreckNet.objects.create(caption='c', preface=EVIL, content=EVIL, domain_id=1, author_id=1, schrecknetlevel=0)
        self.assertSafe(self.client.get('/domainmanager/charactervisions/1').content.decode())
        self.assertSafe(self.client.get('/domainmanager/characterschrecknet/1').content.decode())

    def test_property_description_cannot_break_out_of_the_onclick_handler(self):
        prop = CharacterProperty.objects.filter(character_id=1).first().property
        prop.description = "');alert(1);('" + EVIL
        prop.save()
        CharacterCreation.objects.create(character_id=1)
        html = self.client.get('/domainmanager/charactersheet/1').content.decode()
        self.assertNotIn("');alert(1);('", html)  # HTML-decoded quotes would end the JS string
        self.assertNotIn('onerror', html)


class ScriptValueTest(FixtureTestCase):
    """Text from players or GMs inside inline JavaScript cannot end its string. In an onclick attribute the
    browser turns &#x27; back into ' before the script runs, so HTML escaping alone is not enough."""
    BREAKOUT = "');alert(1);('"

    def setUp(self):
        self.login(1, staff=True)  # owns character 1 in domain 1

    def assertNoBreakout(self, url):
        html = self.client.get(url).content.decode()
        self.assertIn('\\u0027)\\u003Balert(1)', html)  # the escapejs form is there ...
        self.assertNotIn("'&#x27;);alert(1)", html)  # ... the HTML-escaped one in a JS string, which breaks out, is not

    def test_boon_note(self):
        Boon.objects.create(master_id=1, slave_id=2, category_id=1, note=self.BREAKOUT, hash_gm='g' * 20)
        self.assertNoBreakout('/domainmanager/characterboons/1')
        self.assertNoBreakout('/domainmanager/adminboons')

    def test_xp_note(self):
        Xpearned.objects.create(value=1, note=self.BREAKOUT).characters.add(1)
        self.assertNoBreakout('/domainmanager/characterxps/1')

    def test_property_name_on_level_up_button(self):
        CharacterCreation.objects.create(character_id=1)
        prop = CharacterProperty.objects.get(character_id=1, property__name='Resources').property
        prop.name = self.BREAKOUT
        prop.save()
        Xpearned.objects.create(value=500).characters.add(1)
        self.assertNoBreakout('/domainmanager/charactersheet/1')

    def test_event_name_in_calendar(self):
        Event.objects.create(name='"</script><b>x', description='d', domain_id=1, start_date=date.today(),
                             end_date=date.today())
        html = self.client.get('/domainmanager/').content.decode()
        self.assertNotIn('</script><b>x', html)
        # HTML-escaped first (the calendar inserts the title as HTML), then escaped for the JS string
        self.assertIn('\\u0026quot\\u003B\\u0026lt\\u003B/script', html)
        self.assertNotIn('orf.at', html)


class FrontendLibrariesTest(FixtureTestCase):

    def test_pages_load_only_local_patched_libraries(self):
        self.login(1)
        html = self.client.get('/domainmanager/').content.decode()
        self.assertIn('/static/js/jquery-3.8.0.min.js', html)
        self.assertNotRegex(html, r'<(script|link)[^>]+(src|href)="https?://')  # no third-party code or CSS
        with open(finders.find('js/bootstrap.min.js'), encoding='utf-8') as f:
            self.assertIn('Bootstrap v3.4.1', f.read(200))


class ShoppingTest(FixtureTestCase):

    def test_purchase_without_property_is_not_saved(self):
        # an empty property list (nothing left of that type) used to save a purchase that crashed on approval
        self.login(1)
        before = CharacterShopping.objects.count()
        self.client.post('/domainmanager/charactershopping/1/buy', {'propertytype': 1})
        self.assertEqual(CharacterShopping.objects.count(), before)

    def test_purchase_with_property_is_saved(self):
        self.login(1)
        self.client.post('/domainmanager/charactershopping/1/buy', {'property': 48})
        self.assertTrue(CharacterShopping.objects.filter(character_id=1, property_id=48).exists())


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class ActionUploadTest(FixtureTestCase):
    """Uploads are served from the app's own origin: a player's HTML or SVG file would run scripts as the GM."""

    def setUp(self):
        self.login(1)
        downtime = Downtime.objects.create(name='Q1', start=date.today(), end=date.today() + timedelta(days=30))
        self.action = Action.objects.create(character_id=1, downtime=downtime)

    def upload(self, name):
        return self.client.post(f'/domainmanager/characteraction_edit/{self.action.pk}',
                                {'action': SimpleUploadedFile(name, b'<script>alert(1)</script>')})

    def test_html_and_svg_are_rejected(self):
        for name in ('evil.html', 'evil.svg', 'evil.htm'):
            self.assertIn('action', self.upload(name).context['form'].errors)
        self.action.refresh_from_db()
        self.assertFalse(self.action.action)

    def test_document_is_accepted(self):
        self.assertEqual(self.upload('plan.pdf').status_code, 302)
        self.action.refresh_from_db()
        self.assertTrue(self.action.action.name.endswith('.pdf'))

    def test_too_large_file_is_rejected(self):
        with mock.patch('domainmanager.models.MAX_UPLOAD_MB', 0):  # any file is now too large
            self.assertIn('action', self.upload('plan.pdf').context['form'].errors)

    def test_too_large_character_image_is_rejected(self):
        png = io.BytesIO()
        PIL.Image.new('RGB', (1, 1)).save(png, 'PNG')
        image = SimpleUploadedFile('me.png', png.getvalue(), content_type='image/png')
        with mock.patch('domainmanager.models.MAX_UPLOAD_MB', 0):
            response = self.client.post('/domainmanager/characterinformation/1/edit/', {
                'firstname': 'a', 'lastname': 'b', 'image': image})
        self.assertIn('image', response.context['form'].errors)


class ProtectedDeleteTest(FixtureTestCase):
    """Deleting master data must not silently delete domains or XP history."""

    def test_gm_cannot_be_deleted_while_running_a_domain(self):
        domain = Domain.objects.get(pk=1)
        with self.assertRaises(ProtectedError):
            Person.objects.get(pk=domain.gm_id).delete()
        with self.assertRaises(ProtectedError):
            Person.objects.get(pk=domain.substitute_id).delete()

    def test_property_with_spent_xp_cannot_be_deleted(self):
        Xpspent.objects.create(character_id=1, property_id=48, xpcost=3)
        with self.assertRaises(ProtectedError):
            Property.objects.get(pk=48).delete()

    def test_event_with_earned_xp_cannot_be_deleted(self):
        event = Event.objects.filter(domain_id=1).first() or Event.objects.create(
            name='Game', description='', domain_id=1, start_date=date(2026, 1, 1), end_date=date(2026, 1, 2))
        Xpearned.objects.create(value=2, event=event).characters.add(1)
        with self.assertRaises(ProtectedError):
            event.delete()
