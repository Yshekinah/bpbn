"""Player and GM views that the other test files don't reach."""
from domainmanager.models import Boon, Character, CharacterSecret, Clan, Secret

from .test_security import FixtureTestCase


class SireSearchTest(FixtureTestCase):
    """The sire search on character creation finds characters of the player's own domain only."""

    def setUp(self):
        self.login(1)  # Budapest

    def search(self, text):
        return self.client.post('/domainmanager/charactersheet/siresearch/', {'search_text': text})

    def test_finds_characters_of_the_own_domain(self):
        response = self.search('Sarah')
        self.assertEqual(list(response.context['sires']), [Character.objects.get(pk=48)])  # 55 is in Warsaw

    def test_get_and_missing_text_are_rejected_without_an_error(self):
        self.assertEqual(self.client.get('/domainmanager/charactersheet/siresearch/').status_code, 405)
        self.assertEqual(self.client.post('/domainmanager/charactersheet/siresearch/').status_code, 200)


class CharacterInformationTest(FixtureTestCase):

    def test_player_changes_the_name(self):
        self.login(1)
        response = self.client.post('/domainmanager/characterinformation/1/edit/', {'firstname': 'Hans', 'lastname': 'Muster'})
        self.assertRedirects(response, '/domainmanager/charactersheet/1', fetch_redirect_response=False)
        self.assertEqual(Character.objects.get(pk=1).firstname, 'Hans')


class CharacterSwitchesTest(FixtureTestCase):

    def test_level_up_and_quick_edit_switch_on_and_off(self):
        self.login(1)
        for url, field in (('setlevelup', 'levelup'), ('setquickedit', 'quickedit')):
            self.client.post(f'/domainmanager/{url}/1/yes')
            self.assertTrue(getattr(Character.objects.get(pk=1), field))
            self.client.post(f'/domainmanager/{url}/1/no')
            self.assertFalse(getattr(Character.objects.get(pk=1), field))


class SecretsPageTest(FixtureTestCase):

    def test_secrets_are_grouped_by_clan(self):
        self.login(1)
        clan = Clan.objects.first()
        secret = Secret.objects.create(clan=clan, domain_id=1, description='The prince is a Nosferatu')
        CharacterSecret.objects.create(character_id=1, secret=secret)
        response = self.client.get('/domainmanager/charactersecrets/1')
        self.assertEqual(response.context['secrets'], {clan.name: [secret]})


class AdminBoonValidationTest(FixtureTestCase):

    def setUp(self):
        self.login(3, staff=True)  # GM of Budapest
        self.boon = Boon.objects.create(master_id=48, slave_id=1, category_id=1, hash_gm='g' * 20)

    def validate(self, hash, answer):
        return self.client.post(f'/domainmanager/adminboon_validation/{self.boon.pk}/{hash}/{answer}')

    def test_gm_accepts_a_boon(self):
        self.assertRedirects(self.validate('g' * 20, Boon.STATUS.accepted), '/domainmanager/adminboons')
        self.boon.refresh_from_db()
        self.assertEqual(self.boon.approvedbygm, Boon.STATUS.accepted)

    def test_wrong_hash_or_answer_changes_nothing(self):
        self.assertEqual(self.validate('x' * 20, Boon.STATUS.accepted).status_code, 404)
        self.assertEqual(self.validate('g' * 20, Boon.STATUS.resolved).status_code, 404)
        self.boon.refresh_from_db()
        self.assertEqual(self.boon.approvedbygm, Boon.STATUS.waiting)


class LogoutTest(FixtureTestCase):

    def test_logout_needs_post_and_ends_the_session(self):
        self.login(1)
        self.assertEqual(self.client.get('/domainmanager/logout').status_code, 405)
        self.client.post('/domainmanager/logout')
        self.assertNotIn('_auth_user_id', self.client.session)
