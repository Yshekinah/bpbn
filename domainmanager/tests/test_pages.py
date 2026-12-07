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
