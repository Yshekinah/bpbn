"""The admin for a GM who is staff but not superuser: every page opens, and lists and choices stay in the GM's domain."""
from django.contrib import admin
from django.contrib.auth.models import Permission, User

from domainmanager.models import Character, Domain, Person

from .test_characterization import GameTestCase


class GmAdminTest(GameTestCase):

    def setUp(self):
        super().setUp()
        User.objects.get(pk=3).user_permissions.add(*Permission.objects.filter(content_type__app_label='domainmanager'))
        self.login(3, staff=True)  # Budapest GM

    def form(self, url):
        return self.client.get(url).context['adminform'].form

    def test_every_page_opens(self):
        for model in admin.site._registry:
            if model._meta.app_label == 'domainmanager':
                for page in ('', 'add/'):
                    url = f'/admin/domainmanager/{model._meta.model_name}/{page}'
                    with self.subTest(url=url):
                        self.assertEqual(self.client.get(url).status_code, 200)

    def test_lists_show_only_the_own_domain(self):
        for model, url in ((Character, 'character'), (Person, 'person'), (Domain, 'domain')):
            with self.subTest(url=url):
                listed = self.client.get(f'/admin/domainmanager/{url}/').context['cl'].queryset
                self.assertTrue(listed.exists())
                domains = {obj.pk if model is Domain else obj.domain_id for obj in listed}
                self.assertEqual(domains, {1})

    def test_choices_show_only_the_own_domain(self):
        action = self.form('/admin/domainmanager/action/add/')
        self.assertEqual({c.domain_id for c in action.fields['character'].queryset}, {1})
        xpspent = self.form('/admin/domainmanager/xpspent/add/')
        self.assertEqual({c.domain_id for c in xpspent.fields['character'].queryset}, {1})
        self.assertEqual({p.domain_id for p in xpspent.fields['property'].queryset}, {1})
        self.assertEqual(list(self.form('/admin/domainmanager/character/add/').fields['domain'].queryset), [self.domain])
        for url, field in (('domain/1/change/', 'gm'), ('news/add/', 'author')):
            with self.subTest(url=url):
                persons = self.form(f'/admin/domainmanager/{url}').fields[field].queryset
                self.assertTrue(persons.exists())
                self.assertTrue(all(p.domain_id == 1 and p.user.is_staff for p in persons))
