from django.contrib.auth.models import Permission, User
from django.test import TestCase

from domainmanager.models import Character, Genealogy


def names(tree):
    return {tree['name']} | set().union(*(names(child) for child in tree['children']))


class GenealogyTest(TestCase):
    """NPCs (no character) show in every domain, player characters only in their own.
    Fixture: user 1 plays in Budapest (character 1), user 5 in Warsaw (character 54)."""
    fixtures = ['dump.json']

    def setUp(self):
        self.caine = Genealogy.objects.create(name='Caine')
        self.npc = Genealogy.objects.create(name='Enoch', sire=self.caine)
        self.budapest = Genealogy.objects.create(name='Budapest PC', sire=self.npc, character_id=1)
        self.warsaw = Genealogy.objects.create(name='Warsaw PC', sire=self.npc, character_id=54)

    def tree(self, user_id):
        self.client.force_login(User.objects.get(pk=user_id))
        return self.client.get('/domainmanager/genealogy').context['tree']

    def test_each_domain_sees_npcs_and_only_its_own_characters(self):
        tree = self.tree(1)
        self.assertEqual(tree['name'], 'Caine')
        self.assertEqual(names(tree), {'Caine', 'Enoch', 'Budapest PC'})
        self.assertEqual(names(self.tree(5)), {'Caine', 'Enoch', 'Warsaw PC'})

    def test_page_carries_the_tree_as_json_not_html(self):
        self.npc.name = '<script>alert(1)</script>'
        self.npc.save()
        self.client.force_login(User.objects.get(pk=1))
        html = self.client.get('/domainmanager/genealogy').content.decode()
        self.assertIn('<script id="genealogy-data" type="application/json">', html)
        self.assertNotIn('<script>alert(1)', html)

    def test_vampire_with_hidden_sire_is_still_shown(self):
        Genealogy.objects.create(name='Childe of Warsaw PC', sire=self.warsaw)  # an NPC
        tree = self.tree(1)
        self.assertEqual(tree['name'], 'Genealogy')  # two roots get a common root
        self.assertEqual({child['name'] for child in tree['children']}, {'Caine', 'Childe of Warsaw PC'})

    def test_sire_loop_does_not_break_the_page(self):
        a = Genealogy.objects.create(name='A')
        b = Genealogy.objects.create(name='B', sire=a)
        a.sire = b
        a.save()
        self.assertNotIn('A', names(self.tree(1)))


class GenealogyAdminTest(TestCase):
    fixtures = ['dump.json']

    def test_gm_sees_npcs_and_own_domain_only(self):
        npc = Genealogy.objects.create(name='NPC')
        own = Genealogy.objects.create(name='Own', character_id=1)
        other = Genealogy.objects.create(name='Other', character_id=54)
        gm = User.objects.get(pk=3)  # Budapest
        gm.is_staff = True
        gm.save()
        gm.user_permissions.add(*Permission.objects.filter(codename__endswith='_genealogy'))
        self.client.force_login(gm)
        listed = set(self.client.get('/admin/domainmanager/genealogy/').context['cl'].queryset)
        self.assertEqual(listed, {npc, own})
        self.assertNotIn(other, listed)
        choices = self.client.get('/admin/domainmanager/genealogy/add/').context['adminform'].form.fields['character'].queryset
        self.assertFalse(choices.exclude(domain_id=1).exists())
        self.assertTrue(Character.objects.filter(domain_id=1).exists())
