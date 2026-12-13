from django.test import TestCase

from domainmanager.models import *


# models test
class DomainTest(TestCase):
    fixtures = ['dump.json']

    def setUp(self):
        pass
        # Test definitions as before call_setup_methods()

    def test_domain(self):
        # A test that uses the fixtures.
        domain = Domain.objects.get(name="Budapest")
        self.assertEqual(str(domain), 'Budapest')


class ChoicesTest(TestCase):
    """The stored integers, their names in code and their labels stay as they were with model_utils.Choices."""
    EXPECTED = {
        'Property.STATUS': [(1, 'yes', 'Yes'), (2, 'no', 'No')],
        'Clan.STATUS': [(1, 'standard', 'Standard clan'), (2, 'restricted', 'Restricted clan')],
        'Character.STATUS_active': [(1, 'active', 'Active'), (2, 'passive', 'Passive')],
        'PropertyType.STATUS': [
            (1, 'physical', 'Physical'), (2, 'social', 'Social'), (3, 'mental', 'Mental'), (4, 'talents', 'Talents'),
            (5, 'skills', 'Skills'), (6, 'knowledges', 'Knowledges'), (7, 'backgrounds', 'Backgrounds'),
            (8, 'disciplines', 'Disciplines'), (9, 'merits', 'Merits'), (10, 'flaws', 'Flaws'), (11, 'rituals', 'Rituals'),
            (12, 'thaumaturgicpaths', 'Thaumaturgic Paths'), (13, 'necromanticpaths', 'Necromantic Paths'),
            (14, 'influences', 'Influences'), (15, 'secrets', 'Secrets')],
        'CharacterShopping.STATUS': [(1, 'waiting', 'Waiting'), (2, 'accepted', 'Accepted'), (3, 'declined', 'Declined'),
                                     (4, 'resolved', 'Resolved'), (5, 'canceled', 'Canceled')],
        'Boon.STATUS': [(1, 'waiting', 'Waiting for approval'), (2, 'accepted', 'Accepted'), (3, 'declined', 'Declined'),
                        (4, 'resolved', 'Resolved')],
    }

    def test_values_names_and_labels(self):
        for path, triples in self.EXPECTED.items():
            model, attr = path.split('.')
            choices = getattr(globals()[model], attr)
            for value, name, label in triples:
                self.assertEqual(getattr(choices, name), value, path)
            pairs = choices.choices if hasattr(choices, 'choices') else choices  # IntegerChoices or model_utils
            self.assertEqual([(v, str(l)) for v, l in pairs], [(v, l) for v, n, l in triples], path)

    def test_status_text_on_the_boons_page(self):
        boon = Boon(approvedbygm=Boon.STATUS.accepted)
        self.assertEqual(boon.get_approvedbygm_display(), 'Accepted')
