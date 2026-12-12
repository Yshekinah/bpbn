"""Characterization tests: they pin down what character creation, XP, boons and shopping do today,
so refactoring can't change it unnoticed. Where today's behaviour looks wrong, the test says so;
change such a test together with the fix."""
from django.contrib.auth.models import User
from django.test import TestCase

from domainmanager.logic import characterTools
from domainmanager.models import (AgeCategory, Boon, Character, CharacterCreation, CharacterProperty, CharacterShopping,
                                  Clan, ClanProperty, Domain, Property, PropertyType, Xpearned, Xpspent)

STAT = PropertyType.STATUS


class GameTestCase(TestCase):
    """Uses the fixture only for users, persons and domains (user 1 plays in Budapest, staff user 3 is its GM).
    Property types, properties and the clan are made here, so the XP numbers don't depend on the fixture."""
    fixtures = ['dump.json']

    def setUp(self):
        self.domain = Domain.objects.get(pk=1)
        self.types = {stattype: PropertyType.objects.create(name=str(stattype), domain=self.domain, stattype=stattype,
                                                            xpmultiplier=2, xpinitialprize=3)
                      for stattype in (STAT.physical, STAT.talents, STAT.disciplines, STAT.merits, STAT.flaws)}
        self.strength = self.prop('Strength', STAT.physical, initial=True)
        self.athletics = self.prop('Athletics', STAT.talents, initial=True)
        self.dominate = self.prop('Dominate', STAT.disciplines)
        self.merit = self.prop('Merit', STAT.merits, xpprize=4)
        self.flaw = self.prop('Flaw', STAT.flaws, xpprize=2)
        # fixture properties must not be initialized on new characters, so only the ones above are
        Property.objects.exclude(pk__in=[p.pk for p in (self.strength, self.athletics)]).update(
            initalizeatcharactercreation=Property.STATUS.no)
        self.clan = Clan.objects.create(name='Testclan', domain=self.domain)
        ClanProperty.objects.create(clan=self.clan, property=self.dominate, domain=self.domain)
        self.age = AgeCategory.objects.create(name='Test age', domain=self.domain, startingxp=20, startingabilities=2,
                                              startingskills=1)

    def prop(self, name, stattype, initial=False, xpprize=0):
        return Property.objects.create(name=name, type=self.types[stattype], domain=self.domain, xpprize=xpprize,
                                       initalizeatcharactercreation=Property.STATUS.yes if initial else Property.STATUS.no)

    def login(self, user_id, staff=False):
        user = User.objects.get(pk=user_id)
        user.is_staff = staff
        user.save()
        self.client.force_login(user)

    def character(self, xp=0, player_id=1, creation=True):
        character = Character.objects.create(firstname='Test', lastname='Char', player_id=player_id, clan=self.clan,
                                             domain=self.domain, age_category=self.age)
        if xp:
            Xpearned.objects.create(value=xp).characters.add(character)
        if creation:
            CharacterCreation.objects.create(character=character)
        return character

    def value(self, character, prop):
        return CharacterProperty.objects.get(character=character, property=prop).value


class CharacterCreationTest(GameTestCase):

    def create(self):
        self.login(1)
        post = {'player': 1, 'salutation': 1, 'firstname': 'New', 'lastname': 'Char', 'generation': 12, 'clan': self.clan.pk,
                'sect': 1, 'date_of_birth': '2000-01-01', 'date_of_death': '2010-01-01', 'gender': 1, 'rank': 1,
                'function': 6, 'age_category': self.age.pk, 'domain': 1}
        response = self.client.post('/domainmanager/character_create/', post)
        return response, Character.objects.get(firstname='New')

    def test_create_with_advanced_creation(self):
        response, character = self.create()
        self.assertRedirects(response, f'/domainmanager/charactersheet/{character.pk}')
        self.assertFalse(character.finished)
        self.assertTrue(CharacterCreation.objects.filter(character=character, abilities=0, skills=0).exists())
        # attributes start at 1, other initial properties and the clan disciplines at 0
        self.assertEqual({cp.property: cp.value for cp in CharacterProperty.objects.filter(character=character)},
                         {self.strength: 1, self.athletics: 0, self.dominate: 0})
        self.assertEqual(characterTools.getXPforCharacter(character), 20)  # age category's starting XP

    def test_create_without_advanced_creation(self):
        Domain.objects.filter(pk=1).update(advancedcharactercreation=False)
        response, character = self.create()
        self.assertFalse(CharacterCreation.objects.filter(character=character).exists())
        # current behaviour, looks like a bug: the view sets finished=True after its last save()
        self.assertFalse(character.finished)

    def test_advanced_level_up_of_attributes(self):
        character = self.character()
        strength = CharacterProperty.objects.create(character=character, property=self.strength, value=1)
        url = f'/domainmanager/advancedlvlup/{strength.pk}/'
        self.login(1)
        self.client.post(url + 'lower')  # attributes never go below 1
        self.assertEqual(self.value(character, self.strength), 1)
        for _ in range(3):  # startingabilities is 2: the third raise is refused
            self.client.post(url + 'raise')
        self.assertEqual(self.value(character, self.strength), 3)
        self.client.post(url + 'lower')
        self.assertEqual(self.value(character, self.strength), 2)
        self.assertEqual(CharacterCreation.objects.get(character=character).abilities, 1)

    def test_advanced_level_up_of_skills(self):
        character = self.character()
        athletics = CharacterProperty.objects.create(character=character, property=self.athletics, value=0)
        url = f'/domainmanager/advancedlvlup/{athletics.pk}/'
        self.login(1)
        self.client.post(url + 'lower')  # not below 0
        self.client.post(url + 'raise')
        self.client.post(url + 'raise')  # startingskills is 1
        self.assertEqual(self.value(character, self.athletics), 1)
        self.assertEqual(CharacterCreation.objects.get(character=character).skills, 1)
        self.assertEqual(Xpspent.objects.filter(character=character).count(), 0)  # creation points cost no XP

    def test_set_finish(self):
        character = self.character()
        self.login(1)
        self.client.post(f'/domainmanager/setfinish/{character.pk}')
        self.client.post(f'/domainmanager/setlevelup/{character.pk}/yes')
        character.refresh_from_db()
        self.assertTrue(character.finished)
        self.assertTrue(character.levelup)


class XpTest(GameTestCase):

    def test_xp_is_earned_minus_spent(self):
        character = self.character(xp=10)
        Xpearned.objects.create(value=5).characters.add(character, self.character())  # shared entry counts for each
        Xpspent.objects.create(character=character, property=self.strength, xpcost=4)
        self.assertEqual(characterTools.getXPforCharacter(character), 11)
        self.assertEqual(characterTools.getXPforCharacter(self.character()), 0)

    def test_level_up_costs_next_level_times_multiplier(self):
        character = self.character(xp=10)
        strength = CharacterProperty.objects.create(character=character, property=self.strength, value=2)
        self.login(1)
        self.client.post(f'/domainmanager/lvlup/{strength.pk}')  # (2 + 1) * 2 = 6
        self.assertEqual(self.value(character, self.strength), 3)
        spent = Xpspent.objects.get(character=character)
        self.assertEqual((spent.oldvalue, spent.newvalue, spent.xpcost), (2, 3, 6))
        self.client.post(f'/domainmanager/lvlup/{strength.pk}')  # 8 needed, 4 left: refused, nothing charged
        self.assertEqual(self.value(character, self.strength), 3)
        self.assertEqual(characterTools.getXPforCharacter(character), 4)

    def test_xp_page(self):
        character = self.character(xp=10)
        Xpspent.objects.create(character=character, property=self.strength, xpcost=4)
        self.login(1)
        response = self.client.get(f'/domainmanager/characterxps/{character.pk}')
        self.assertEqual((response.context['valueXpEarned'], response.context['valueXpSpent']), (10, 4))


class ShoppingTest(GameTestCase):

    def buy(self, character, prop, mentor=False):
        self.login(1)
        self.client.post(f'/domainmanager/charactershopping/{character.pk}/buy', {'property': prop.pk, 'mentor': mentor})
        return CharacterShopping.objects.get(character=character, property=prop)

    def decide(self, item, answer):
        self.login(3, staff=True)  # Budapest GM
        return self.client.post(f'/domainmanager/adminshopping_validation/{item.pk}/{item.hash_gm}/{answer}')

    def test_purchase_waits_in_basket_for_the_gm(self):
        character = self.character(xp=10)
        item = self.buy(character, self.dominate)
        self.assertEqual(item.approvedbygm, CharacterShopping.STATUS.waiting)
        self.assertRegex(item.hash_gm, r'^[A-Za-z0-9]{20}$')
        self.assertEqual(list(self.client.get(f'/domainmanager/characterbasket/{character.pk}').context['basket']), [item])
        self.login(3, staff=True)
        self.assertIn(item, self.client.get('/domainmanager/adminbasket').context['currentBasket'])
        self.assertEqual(characterTools.getXPforCharacter(character), 10)  # nothing charged yet

    def test_accepted_purchase_adds_property_and_charges_initial_price(self):
        character = self.character(xp=10)
        item = self.buy(character, self.dominate)
        self.assertRedirects(self.decide(item, CharacterShopping.STATUS.accepted), '/domainmanager/adminbasket')
        self.assertEqual(self.value(character, self.dominate), 1)
        self.assertEqual(characterTools.getXPforCharacter(character), 7)  # xpinitialprize 3

    def test_mentor_lowers_the_price_by_the_domain_bonus(self):
        Domain.objects.filter(pk=1).update(mentorbonus=2)
        character = self.character(xp=10)
        self.decide(self.buy(character, self.dominate, mentor=True), CharacterShopping.STATUS.accepted)
        self.assertEqual(characterTools.getXPforCharacter(character), 9)

    def test_merit_costs_and_flaw_gives_its_xp_prize(self):
        character = self.character(xp=10)
        self.decide(self.buy(character, self.merit), CharacterShopping.STATUS.accepted)
        self.assertEqual(characterTools.getXPforCharacter(character), 6)
        self.decide(self.buy(character, self.flaw), CharacterShopping.STATUS.accepted)
        self.assertEqual(characterTools.getXPforCharacter(character), 8)

    def test_declined_purchase_changes_nothing(self):
        character = self.character(xp=10)
        item = self.buy(character, self.dominate)
        self.decide(item, CharacterShopping.STATUS.declined)
        item.refresh_from_db()
        self.assertEqual(item.approvedbygm, CharacterShopping.STATUS.declined)
        self.assertFalse(CharacterProperty.objects.filter(character=character, property=self.dominate).exists())
        self.assertEqual(characterTools.getXPforCharacter(character), 10)

    def test_decided_purchase_cannot_be_canceled(self):
        character = self.character(xp=10)
        item = self.buy(character, self.dominate)
        self.decide(item, CharacterShopping.STATUS.declined)
        self.login(1)
        self.client.post(f'/domainmanager/charactershopping/{character.pk}/{item.pk}/cancel')
        self.assertTrue(CharacterShopping.objects.filter(pk=item.pk).exists())

    def test_shop_offers_only_affordable_properties_not_owned(self):
        character = self.character(xp=3)
        CharacterProperty.objects.create(character=character, property=self.strength)
        self.types[STAT.disciplines].xpinitialprize = 4
        self.types[STAT.disciplines].save()
        self.login(1)
        offered = self.client.get(f'/domainmanager/charactershopping/{character.pk}/buy').context['form'].fields['property'].queryset
        self.assertIn(self.athletics, offered)
        self.assertNotIn(self.strength, offered)  # owned
        self.assertNotIn(self.dominate, offered)  # costs 4


class BoonTest(GameTestCase):
    """Character of user 1 asks a boon from a character of user 2 (both Budapest)."""

    def setUp(self):
        super().setUp()
        self.master = self.character()
        self.slave = self.character(player_id=2)
        self.login(1)
        response = self.client.post(f'/domainmanager/characterboon_create/{self.master.pk}/create',
                                    {'slave': self.slave.pk, 'category': 1, 'note': 'a favour'})
        self.assertRedirects(response, f'/domainmanager/characterboons/{self.master.pk}')
        self.boon = Boon.objects.get(master=self.master)

    def answer(self, user_id, hash, answer):
        self.login(user_id, staff=user_id == 3)
        prefix = 'admin' if user_id == 3 else 'character'
        self.client.post(f'/domainmanager/{prefix}boon_validation/{self.boon.pk}/{hash}/{answer}')
        self.boon.refresh_from_db()

    def test_new_boon_waits_for_everyone(self):
        self.assertEqual(self.boon.slave, self.slave)
        self.assertEqual((self.boon.approvedbyslave, self.boon.approvedbymaster, self.boon.approvedbygm), (Boon.STATUS.waiting,) * 3)
        hashes = {self.boon.hash_gm, self.boon.hash_slave, self.boon.hash_master}
        self.assertEqual(len(hashes), 3)
        for value in hashes:
            self.assertRegex(value, r'^[A-Za-z0-9]{20}$')
        self.assertIn(self.boon, self.client.get(f'/domainmanager/characterboons/{self.master.pk}').context['masterBoons'])

    def test_accept_approve_resolve(self):
        self.answer(2, self.boon.hash_slave, Boon.STATUS.accepted)
        self.login(3, staff=True)
        self.assertIn(self.boon, self.client.get('/domainmanager/adminboons').context['currentBoons'])
        self.answer(3, self.boon.hash_gm, Boon.STATUS.accepted)
        self.answer(1, self.boon.hash_master, Boon.STATUS.resolved)
        self.assertEqual((self.boon.approvedbyslave, self.boon.approvedbygm, self.boon.approvedbymaster),
                         (Boon.STATUS.accepted, Boon.STATUS.accepted, Boon.STATUS.resolved))

    def test_declined_boon_leaves_the_gm_queue(self):
        self.answer(2, self.boon.hash_slave, Boon.STATUS.declined)
        self.login(3, staff=True)
        context = self.client.get('/domainmanager/adminboons').context
        self.assertNotIn(self.boon, context['currentBoons'])
        self.assertIn(self.boon, context['oldBoons'])

    def test_master_can_resolve_before_anyone_accepted(self):
        # current behaviour: resolving does not check the slave's or the GM's answer
        self.answer(1, self.boon.hash_master, Boon.STATUS.resolved)
        self.assertEqual(self.boon.approvedbymaster, Boon.STATUS.resolved)


class CreationPointsTest(GameTestCase):
    """Each stat type with creation points: raise while the age category has points left, lower down to its lowest value."""

    def setUp(self):
        super().setUp()
        for field in ('startingabilities', 'startingskills', 'startingdisciplines', 'startinginfluences', 'startingbackgrounds',
                      'startingsecrets'):
            setattr(self.age, field, 1)
        self.age.save()
        self.creation = self.character()
        self.login(1)

    def cp(self, stattype, value):
        ptype = self.types.get(stattype) or PropertyType.objects.create(name=str(stattype), domain=self.domain, stattype=stattype)
        prop = Property.objects.create(name=f'Prop {stattype}', type=ptype, domain=self.domain)
        return CharacterProperty.objects.create(character=self.creation, property=prop, value=value)

    def post(self, cp, action, times=2):
        for _ in range(times):
            self.client.post(f'/domainmanager/advancedlvlup/{cp.pk}/{action}')
        cp.refresh_from_db()
        return cp.value

    def test_each_type_uses_its_own_points(self):
        for stattype, counter, lowest in ((STAT.physical, 'abilities', 1), (STAT.talents, 'skills', 0),
                                          (STAT.disciplines, 'disciplines', 0), (STAT.influences, 'influences', 0),
                                          (STAT.backgrounds, 'backgrounds', 0), (STAT.secrets, 'secrets', 0)):
            with self.subTest(stattype=stattype):
                cp = self.cp(stattype, lowest)
                self.assertEqual(self.post(cp, 'raise'), lowest + 1)  # only 1 point
                self.assertEqual(getattr(CharacterCreation.objects.get(character=self.creation), counter), 1)
                self.assertEqual(self.post(cp, 'lower'), lowest)
                self.assertEqual(getattr(CharacterCreation.objects.get(character=self.creation), counter), 0)

    def test_other_types_have_no_creation_points(self):
        self.assertEqual(self.post(self.cp(STAT.merits, 0), 'raise'), 0)

    def test_buttons_follow_the_same_rules(self):
        from domainmanager.templatetags.customTags import renderCharacterCreationButton

        def buttons(cp):
            cp = CharacterProperty.objects.get(pk=cp.pk)  # fresh, with the current creation points
            flags = renderCharacterCreationButton(cp, None)
            return flags['raiseButton'], flags['lowerButton']

        for stattype, lowest in ((STAT.physical, 1), (STAT.talents, 0), (STAT.disciplines, 0), (STAT.influences, 0)):
            with self.subTest(stattype=stattype):
                cp = self.cp(stattype, lowest)
                self.assertEqual(buttons(cp), (True, False))
                self.post(cp, 'raise', times=1)
                self.assertEqual(buttons(cp), (False, True))  # the one point is used
