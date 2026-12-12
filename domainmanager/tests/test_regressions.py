"""Regression tests for bugs found in the December 2026 audit."""
from datetime import date, timedelta

from django.contrib.auth.models import Permission, User
from django.core.files.uploadedfile import SimpleUploadedFile

from domainmanager.models import Action, Downtime, Xpearned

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
