"""Regression tests for bugs found in the December 2026 audit."""
import os
import tempfile
from datetime import date, timedelta

from django.contrib.auth.models import Permission, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.urls import Resolver404, get_resolver, resolve, reverse

from domainmanager.logic import adminTools
from domainmanager.models import Action, Boon, BoonCategory, Character, Clan, Downtime, Genealogy, Xpearned
from domainmanager.templatetags import customTags

from .test_characterization import GameTestCase


class PlayersPageTest(GameTestCase):

    def test_player_sees_the_players_of_the_own_domain(self):
        self.login(1)  # Budapest, not staff
        response = self.client.get('/domainmanager/players')
        self.assertEqual(response.status_code, 200)
        users = set(response.context['users'])
        self.assertIn(User.objects.get(pk=2), users)  # Budapest
        self.assertNotIn(User.objects.get(pk=5), users)  # Warsaw


class XpAdminTest(GameTestCase):

    def test_gm_sees_xp_without_an_event(self):
        character = self.character(xp=20)  # like the starting XP: no event
        gm = User.objects.get(pk=3)  # Budapest GM, staff but not superuser
        gm.user_permissions.add(Permission.objects.get(codename='view_xpearned'))
        self.login(3, staff=True)
        listed = self.client.get('/admin/domainmanager/xpearned/').context['cl'].queryset
        self.assertIn(Xpearned.objects.get(characters=character), listed)
        self.assertEqual(listed.count(), len(set(listed)))  # no duplicates from the join


class DowntimeTest(GameTestCase):

    def downtime(self, end):
        return Downtime.objects.create(name='Q1', domain=self.domain, start=date.today() - timedelta(days=30), end=end)

    def test_upload_after_the_deadline_is_refused(self):
        downtime = self.downtime(end=date.today() - timedelta(days=1))
        action = Action.objects.create(character=self.character(), downtime=downtime)
        self.login(1)
        response = self.client.post(f'/domainmanager/characteraction_edit/{action.pk}',
                                    {'action': SimpleUploadedFile('late.pdf', b'%PDF')})
        self.assertEqual(response.status_code, 403)
        action.refresh_from_db()
        self.assertFalse(action.action)

    def test_new_character_gets_actions_for_open_downtimes(self):
        open_downtime = self.downtime(end=date.today())
        self.downtime(end=date.today() - timedelta(days=1))  # closed
        character = self.character()
        self.assertEqual(list(Action.objects.filter(character=character).values_list('downtime', flat=True)), [open_downtime.pk])


class NewsDomainsTest(GameTestCase):

    def test_domains_of_the_characters_in_one_query(self):
        Character.objects.filter(pk=48).update(domain_id=2)
        with self.assertNumQueries(1):
            self.assertEqual(sorted(adminTools.getDomainsFromUserId(1)), [1, 2])

    def test_without_characters_the_domain_of_the_person(self):
        self.assertEqual(list(adminTools.getDomainsFromUserId(3)), [1])


class ImportGenealogyTest(GameTestCase):

    def run_import(self, lines):
        with tempfile.NamedTemporaryFile('w', suffix='.csv', delete=False, encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')
        self.addCleanup(os.remove, f.name)
        call_command('importGenealogy', 'import', '--file', f.name)

    def test_imports_sires_bloodlines_and_skips_blank_lines(self):
        Genealogy.objects.all().delete()
        self.run_import(['1;Caine;;3;3;Testclan', '', '2;Childe;Caine;bloodline;bloodline;Testclan'])
        childe = Genealogy.objects.get(name='Childe')
        self.assertEqual((childe.sire.name, childe.initial_generation, childe.clan), ('Caine', 3, self.clan))

    def test_bad_line_names_its_number_and_imports_nothing(self):
        before = Genealogy.objects.count()
        for lines in (['1;Orphan;Nobody;bloodline;5;Testclan'], ['1;Fine;;5;5;Testclan', '2;Short']):
            with self.subTest(lines=lines), self.assertRaisesMessage(CommandError, f'Line {len(lines)}'):
                self.run_import(lines)
        self.assertEqual(Genealogy.objects.count(), before)


class BoonTextTest(GameTestCase):

    def test_boon_without_master_has_a_text(self):
        boon = Boon(slave=self.character(), category=BoonCategory.objects.get(pk=1))
        self.assertIn('owes a', str(boon))


class CalendarColourTest(GameTestCase):

    def test_every_domain_gets_a_colour(self):
        colours = [customTags.renderCalenderClassByDomain(domain_id) for domain_id in range(1, 8)]
        self.assertEqual(colours[:4], ['event-success', 'event-info', 'event-important', 'event-special'])  # as before
        self.assertNotIn(None, colours)


class RoutesTest(GameTestCase):
    """Every route keeps its URL, and a URL with extra text before or after a route no longer matches it."""
    ROUTES = [
        ('index', {}, '/domainmanager/'),
        ('characters', {}, '/domainmanager/characters'),
        ('charactersheet', {'character_id': 1}, '/domainmanager/charactersheet/1'),
        ('siresearch', {}, '/domainmanager/charactersheet/siresearch/'),
        ('characterxps', {'character_id': 1}, '/domainmanager/characterxps/1'),
        ('characterboons', {'character_id': 1}, '/domainmanager/characterboons/1'),
        ('characterboon_create', {'character_id': 1}, '/domainmanager/characterboon_create/1/create'),
        ('characterboon_validation', {'boon_id': 2, 'hash': 'abc', 'answer': 1}, '/domainmanager/characterboon_validation/2/abc/1'),
        ('character_create', {}, '/domainmanager/character_create/'),
        ('characterinformation_edit', {'character_id': 1}, '/domainmanager/characterinformation/1/edit/'),
        ('charactershopping', {'character_id': 1}, '/domainmanager/charactershopping/1/buy'),
        ('charactershopping_cancel', {'character_id': 1, 'item_id': 3}, '/domainmanager/charactershopping/1/3/cancel'),
        ('characterbasket', {'character_id': 1}, '/domainmanager/characterbasket/1'),
        ('characteractions', {'character_id': 1}, '/domainmanager/characteractions/1'),
        ('characteraction_edit', {'action_id': 4}, '/domainmanager/characteraction_edit/4'),
        ('charactersecrets', {'character_id': 1}, '/domainmanager/charactersecrets/1'),
        ('charactervisions', {'character_id': 1}, '/domainmanager/charactervisions/1'),
        ('characterschrecknet', {'character_id': 1}, '/domainmanager/characterschrecknet/1'),
        ('players', {}, '/domainmanager/players'),
        ('lvlup', {'characterproperty_id': 5}, '/domainmanager/lvlup/5'),
        ('advancedlvlup', {'characterproperty_id': 5, 'action': 'raise'}, '/domainmanager/advancedlvlup/5/raise'),
        ('setfinish', {'character_id': 1}, '/domainmanager/setfinish/1'),
        ('setlevelup', {'character_id': 1, 'action': 'yes'}, '/domainmanager/setlevelup/1/yes'),
        ('setquickedit', {'character_id': 1, 'action': 'yes'}, '/domainmanager/setquickedit/1/yes'),
        ('genealogy', {}, '/domainmanager/genealogy'),
        ('adminboons', {}, '/domainmanager/adminboons'),
        ('adminbasket', {}, '/domainmanager/adminbasket'),
        ('adminshopping_validation', {'property_id': 6, 'hash': 'abc', 'answer': 1}, '/domainmanager/adminshopping_validation/6/abc/1'),
        ('adminboon_validation', {'boon_id': 2, 'hash': 'abc', 'answer': 1}, '/domainmanager/adminboon_validation/2/abc/1'),
        ('logout', {}, '/domainmanager/logout'),
    ]

    def test_every_route_keeps_its_url(self):
        for name, kwargs, url in self.ROUTES:
            self.assertEqual(reverse('domainmanager:' + name, kwargs=kwargs), url)
            self.assertEqual(resolve(url).url_name, name)
        self.assertEqual(len(get_resolver('domainmanager.urls').url_patterns), len(self.ROUTES))

    def test_extra_text_around_a_route_does_not_match(self):
        for url in ('/domainmanager/xcharacterbasket/1', '/domainmanager/charactersecrets/1x',
                    '/domainmanager/charactershopping/1/buyx', '/domainmanager/character_create/x',
                    '/domainmanager/characterinformation/1/edit/x', '/domainmanager/logoutx'):
            with self.assertRaises(Resolver404, msg=url):
                resolve(url)
