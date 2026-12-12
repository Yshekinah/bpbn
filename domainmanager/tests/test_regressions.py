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
