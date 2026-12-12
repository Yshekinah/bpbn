from django.contrib.auth.models import User
from django.test import TestCase

from domainmanager.models import CharacterCreation


# Smoke test: every main page renders without a server error. Catches broken templates,
# template tag libraries and URL routes after upgrades (e.g. the removed {% load staticfiles %}).
class PageSmokeTest(TestCase):
    fixtures = ['dump.json']

    def test_main_pages_render(self):
        user = User.objects.get(pk=1)  # owns character 1 in domain Budapest
        user.is_staff = True  # needed for the GM pages
        user.save()
        # The 2016 fixture predates CharacterCreation; character_create normally adds it.
        CharacterCreation.objects.create(character_id=1)
        self.client.force_login(user)

        character_pages = ['charactersheet', 'characterxps', 'characterboons', 'characterbasket',
                           'characteractions', 'charactersecrets', 'charactervisions', 'characterschrecknet']
        urls = ['/domainmanager/', '/domainmanager/characters', '/domainmanager/players',
                '/domainmanager/genealogy', '/domainmanager/adminboons', '/domainmanager/adminbasket',
                '/domainmanager/character_create/',
                '/domainmanager/characterinformation/1/edit/',
                '/domainmanager/charactershopping/1/buy',
                '/domainmanager/characterboon_create/1/create',
                ] + ['/domainmanager/%s/1' % page for page in character_pages]

        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url, SERVER_NAME='localhost').status_code, 200)


class CharacterSheetQueriesTest(TestCase):
    """The sheet's queries must not grow with the number of properties (it used to run several per property)."""
    fixtures = ['dump.json']

    def queries(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as ctx:
            self.assertEqual(self.client.get('/domainmanager/charactersheet/1').status_code, 200)
        return len(ctx)

    def test_queries_do_not_grow_with_properties(self):
        from domainmanager.models import Character, CharacterProperty, Property, PropertyType
        self.client.force_login(User.objects.get(pk=1))
        CharacterCreation.objects.create(character_id=1)
        character = Character.objects.get(pk=1)
        for finished in (True, False):  # level-up buttons, creation buttons
            with self.subTest(finished=finished):
                Character.objects.filter(pk=1).update(finished=finished)
                before = self.queries()
                owned = CharacterProperty.objects.filter(character=character).values('property')
                for prop in Property.objects.filter(type__stattype=PropertyType.STATUS.talents).exclude(pk__in=owned)[:5]:
                    CharacterProperty.objects.create(character=character, property=prop, value=1)
                self.assertEqual(self.queries(), before)
