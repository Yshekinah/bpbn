from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.db.models import Q

from .models import *

admin.site.register(Country)


# Define an inline admin descriptor for Employee model
# which acts a bit like a singleton


class PersonInline(admin.StackedInline):
    model = Person
    can_delete = False
    verbose_name_plural = 'person'


# Define a new User admin


class UserAdmin(BaseUserAdmin):
    inlines = (PersonInline,)


# Re-register UserAdmin
admin.site.unregister(User)
admin.site.register(User, UserAdmin)


class OwnDomainAdmin(admin.ModelAdmin):
    """Staff users who are not superusers see and choose only what belongs to their own domain.
    domain_lookup: path from the model to its domain. domain_choices: form field -> path from the chosen model to its
    domain. staff_choices: form fields that offer only staff persons."""
    domain_lookup = 'domain'
    domain_choices = {'domain': 'pk'}
    staff_choices = ()

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return self.filter_domain(qs, request.user.person.domain_id)

    def filter_domain(self, qs, domain_id):
        return qs.filter(**{self.domain_lookup: domain_id})

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        # the form class is created per request, so changing its fields is safe
        if not request.user.is_superuser:
            fields = form.base_fields
            for name, lookup in self.domain_choices.items():
                fields[name].queryset = fields[name].queryset.filter(**{lookup: request.user.person.domain_id})
            for name in self.staff_choices:
                fields[name].queryset = fields[name].queryset.filter(user__is_staff=True)
        return form


class DowntimeAdmin(OwnDomainAdmin):
    search_fields = ('name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('name', 'get_event', 'start', 'end')
    list_filter = (('event', admin.RelatedOnlyFieldListFilter), 'start', 'end')

    def get_event(self, obj):
        if obj.event:
            return obj.event.name

    get_event.short_description = 'Event'
    get_event.admin_order_field = 'event__name'


class ActionAdmin(OwnDomainAdmin):
    domain_lookup = 'character__domain'
    domain_choices = {'character': 'domain', 'downtime': 'domain'}
    search_fields = ('name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('get_character', 'get_downtime', 'action', 'result')
    list_filter = (('downtime', admin.RelatedOnlyFieldListFilter), ('character', admin.RelatedOnlyFieldListFilter))

    def get_character(self, obj):
        if obj.character:
            return obj.character.firstname + " " + obj.character.lastname

    get_character.short_description = 'Character'
    get_character.admin_order_field = 'character__lastname'

    def get_downtime(self, obj):
        if obj.downtime:
            return obj.downtime.name

    get_downtime.short_description = 'Downtime'
    get_downtime.admin_order_field = 'downtime__name'


class GenealogyAdmin(admin.ModelAdmin):
    search_fields = ('name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('name', 'current_generation', 'initial_generation', 'get_sire', 'get_clan')
    list_filter = (('clan', admin.RelatedOnlyFieldListFilter), ('character', admin.EmptyFieldListFilter), 'current_generation',
                   'initial_generation')
    # Entries without a character are NPCs shared by all domains; a player character's entry belongs to the character's domain.
    exclude = ('domain',)
    raw_id_fields = ('sire',)

    # Staff users see the NPCs and the player characters of their own domain
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(Q(character__isnull=True) | Q(character__domain=request.user.person.domain))

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'character' and not request.user.is_superuser:
            kwargs['queryset'] = Character.objects.filter(domain=request.user.person.domain)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def get_clan(self, obj):
        if obj.clan:
            return obj.clan.name

    get_clan.short_description = 'Clan'
    get_clan.admin_order_field = 'clan__name'

    def get_sire(self, obj):
        if obj.sire:
            return obj.sire.name

    get_sire.short_description = 'Sire'
    get_sire.admin_order_field = 'sire__name'


class CharacterAdmin(OwnDomainAdmin):
    search_fields = ('firstname', 'lastname')
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('firstname', 'lastname', 'get_clan', 'generation', 'get_player')
    list_filter = (
        ('clan', admin.RelatedOnlyFieldListFilter), 'generation', ('function', admin.RelatedOnlyFieldListFilter), 'humanity', 'visionlevel',
        'schrecknetlevel', 'levelup', 'finished')

    def get_player(self, obj):
        return obj.player.user.first_name + " " + obj.player.user.last_name

    get_player.short_description = 'Player'


    def get_clan(self, obj):
        return obj.clan.name

    get_clan.short_description = 'Clan'
    get_clan.admin_order_field = 'clan__name'

    def get_domain(self, obj):
        return obj.domain.name

    get_domain.short_description = 'Domain'
    get_domain.admin_order_field = 'domain__name'


class CharacterCreationAdmin(OwnDomainAdmin):
    domain_lookup = 'character__domain'
    domain_choices = {'character': 'domain'}
    search_fields = ('character__firstname', 'character__lastname')
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('get_character', 'abilities', 'skills', 'disciplines', 'backgrounds', 'influences', 'secrets')
    list_filter = (('character', admin.RelatedOnlyFieldListFilter), 'abilities', 'skills', 'disciplines', 'backgrounds', 'influences', 'secrets')

    def get_character(self, obj):
        return obj.character.firstname + " " + obj.character.lastname

    get_character.short_description = 'Character'


class CharacterPropertyAdmin(OwnDomainAdmin):
    domain_lookup = 'character__domain'
    domain_choices = {}
    search_fields = ('property__name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('get_property', 'value', 'get_character')
    list_filter = (('property', admin.RelatedOnlyFieldListFilter), 'value', ('character', admin.RelatedOnlyFieldListFilter))

    def get_character(self, obj):
        return obj.character.firstname + " " + obj.character.lastname

    get_character.short_description = 'Character'


    def get_property(self, obj):
        return obj.property.name

    get_property.short_description = 'Property'
    get_property.admin_order_field = 'property__name'


class CharacterSecretAdmin(OwnDomainAdmin):
    domain_lookup = 'secret__domain'
    domain_choices = {'character': 'domain', 'secret': 'domain'}
    search_fields = ('description',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('get_character', 'get_secret')
    list_filter = (('character', admin.RelatedOnlyFieldListFilter), ('secret', admin.RelatedOnlyFieldListFilter))

    def get_character(self, obj):
        return obj.character.firstname + " " + obj.character.lastname

    get_character.short_description = 'Character'
    get_character.admin_order_field = 'character__lastname'

    def get_secret(self, obj):
        return obj.secret.description

    get_secret.short_description = 'Secret'
    get_secret.admin_order_field = 'secret__description'


class SecretAdmin(OwnDomainAdmin):
    search_fields = ('description',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('rank', 'get_clan', 'description')
    list_filter = ('rank', ('clan', admin.RelatedOnlyFieldListFilter))

    def get_clan(self, obj):
        return obj.clan.name

    get_clan.short_description = 'Clan'
    get_clan.admin_order_field = 'clan__name'


class PropertyAdmin(OwnDomainAdmin):
    search_fields = ('name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('name', 'get_type', 'initalizeatcharactercreation', 'xpprize')
    list_filter = (('type', admin.RelatedOnlyFieldListFilter), ('domain', admin.RelatedOnlyFieldListFilter), 'initalizeatcharactercreation')

    def get_type(self, obj):
        return obj.type.name

    get_type.short_description = 'Property Type'
    get_type.admin_order_field = 'type__name'


class PropertyTypeAdmin(OwnDomainAdmin):
    search_fields = ('name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('name', 'stattype', 'get_domain', 'xpmultiplier', 'xpinitialprize')
    list_filter = ('stattype', ('domain', admin.RelatedOnlyFieldListFilter), 'xpmultiplier', 'xpinitialprize')

    def get_domain(self, obj):
        return obj.domain.name

    get_domain.short_description = 'Domain'
    get_domain.admin_order_field = 'domain__name'


class NewsAdmin(OwnDomainAdmin):
    domain_lookup = 'author__domain'
    domain_choices = {'author': 'domain'}
    staff_choices = ('author',)
    search_fields = ('content',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('caption', 'content', 'displayDomains', 'validfrom', 'validuntil')
    list_filter = (
        ('domains', admin.RelatedOnlyFieldListFilter), ('author', admin.RelatedOnlyFieldListFilter), 'validfrom',
        'validuntil')

    fieldsets = (
        (None, {
            'fields': ('caption', 'preface', 'content', 'link', 'author', 'domains', 'validfrom', 'validuntil',)
        }),
        ('Advanced options', {
            'classes': ('collapse',),
            'fields': ('image', 'thumb', 'attachment'),
        }),
    )


class XpearnedAdmin(OwnDomainAdmin):
    domain_choices = {'characters': 'domain'}
    search_fields = ('event__name', 'event__description', 'note',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('get_event', 'displayCharacters', 'note', 'value', 'created')
    list_filter = (('characters', admin.RelatedOnlyFieldListFilter), ('event', admin.RelatedOnlyFieldListFilter), 'value')

    # by the characters too: XP from character creation and flaws has no event
    def filter_domain(self, qs, domain_id):
        return qs.filter(Q(event__domain=domain_id) | Q(characters__domain=domain_id)).distinct()

    def get_event(self, obj):
        if obj.event != None:
            return obj.event.name

    get_event.short_description = 'Event'
    get_event.admin_order_field = 'event__name'


class XpspentAdmin(OwnDomainAdmin):
    domain_lookup = 'character__domain'
    domain_choices = {'character': 'domain', 'property': 'domain'}
    search_fields = ('character__firstname', 'character__lastname', 'property__name', 'property__type__name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('get_character', 'get_property', 'oldvalue', 'newvalue', 'xpcost', 'created')
    list_filter = (('character', admin.RelatedOnlyFieldListFilter), ('property', admin.RelatedOnlyFieldListFilter), 'xpcost')

    def get_character(self, obj):
        return obj.character.firstname + " " + obj.character.lastname

    get_character.short_description = 'Character'
    get_character.admin_order_field = 'character__lastname'

    def get_property(self, obj):
        return obj.property.name

    get_property.short_description = 'Property'
    get_property.admin_order_field = 'property__name'


class EventAdmin(OwnDomainAdmin):
    search_fields = ('name', 'description', 'domain__name')
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('name', 'description', 'get_domain', 'start_date', 'end_date')
    list_filter = (('domain', admin.RelatedOnlyFieldListFilter),)

    def get_domain(self, obj):
        return obj.domain.name

    get_domain.short_description = 'Domain'
    get_domain.admin_order_field = 'domain__name'


class ClanAdmin(OwnDomainAdmin):
    search_fields = ('name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('name', 'standardclan')
    list_filter = ('standardclan',)

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if not request.user.is_superuser:
            form.base_fields['parent'].queryset = form.base_fields['parent'].queryset.filter(parent=None)
        return form


class DomainAdmin(OwnDomainAdmin):
    domain_lookup = 'pk'
    domain_choices = {'gm': 'domain', 'substitute': 'domain'}
    staff_choices = ('gm', 'substitute')
    search_fields = ('name', 'street', 'postcode')
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = (
        'name', 'get_gm', 'get_substitute', 'street', 'postcode', 'boons', 'secrets', 'downtimes', 'influences', 'advancedcharactercreation', 'schrecknetmessages', 'visions')
    list_filter = (('gm', admin.RelatedOnlyFieldListFilter), ('substitute', admin.RelatedOnlyFieldListFilter))

    def get_gm(self, obj):
        return obj.gm.user.first_name + " " + obj.gm.user.last_name

    get_gm.short_description = 'GM'

    def get_substitute(self, obj):
        return obj.substitute.user.first_name + " " + obj.substitute.user.last_name

    get_substitute.short_description = 'Substitute'


class AgeCategoryAdmin(OwnDomainAdmin):
    search_fields = ('name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('name', 'startingxp', 'startingabilities', 'startingskills', 'startingdisciplines', 'startinginfluences', 'startingbackgrounds',
                    'startingsecrets')


class PoliticalFuntionAdmin(OwnDomainAdmin):
    search_fields = ('name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('name', 'image')


class RankAdmin(OwnDomainAdmin):
    search_fields = ('name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('name', 'image')


class SectAdmin(OwnDomainAdmin):
    search_fields = ('name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('name', 'image')


class GenderAdmin(OwnDomainAdmin):
    search_fields = ('name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('name',)


class ClanPropertyAdmin(OwnDomainAdmin):
    domain_lookup = 'property__domain'
    search_fields = ('property__name', 'clan__name')
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('get_property', 'get_clan')
    list_filter = (('property', admin.RelatedOnlyFieldListFilter), ('clan', admin.RelatedOnlyFieldListFilter))

    def get_property(self, obj):
        return obj.property.name

    get_property.short_description = 'Disciplines'
    get_property.admin_order_field = 'property__name'

    def get_clan(self, obj):
        return obj.clan.name

    get_clan.short_description = 'Clan'
    get_clan.admin_order_field = 'clan__name'


class CountryAdmin(OwnDomainAdmin):
    search_fields = ('name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('name',)
    list_filter = (('name', admin.RelatedOnlyFieldListFilter),)


class SalutationAdmin(OwnDomainAdmin):
    search_fields = ('name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('name',)


class BoonAdmin(OwnDomainAdmin):
    domain_lookup = 'category__domain'
    domain_choices = {'master': 'domain', 'category': 'domain', 'slave': 'domain'}
    search_fields = ('master', 'slave', 'category')
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('get_master', 'get_slave', 'get_category', 'note')
    list_filter = (
        ('master', admin.RelatedOnlyFieldListFilter), ('slave', admin.RelatedOnlyFieldListFilter), ('category', admin.RelatedOnlyFieldListFilter),
        'approvedbygm', 'approvedbyslave', 'approvedbymaster')

    def get_master(self, obj):
        if obj.master != None:
            return obj.master.firstname + " " + obj.master.lastname

    get_master.short_description = 'Master'
    get_master.admin_order_field = 'master__lastname'

    def get_slave(self, obj):
        return obj.slave.firstname + " " + obj.slave.lastname

    get_slave.short_description = 'Slave'
    get_slave.admin_order_field = 'slave__lastname'

    def get_category(self, obj):
        return obj.category.name

    get_category.short_description = 'Boon category'
    get_category.admin_order_field = 'category__name'


class BoonCategoryAdmin(OwnDomainAdmin):
    search_fields = ('name',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('name', 'weight')


class CharacterShoppingAdmin(OwnDomainAdmin):
    domain_lookup = 'character__domain'
    domain_choices = {'character': 'domain', 'property': 'domain'}
    # search_fields = ('character', 'property')
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('get_character', 'get_property', 'approvedbygm')
    list_filter = (('character', admin.RelatedOnlyFieldListFilter), ('property', admin.RelatedOnlyFieldListFilter),
                   'approvedbygm')

    def get_character(self, obj):
        return obj.character.firstname + " " + obj.character.lastname

    get_character.short_description = 'Character'
    get_character.admin_order_field = 'character__lastname'

    def get_property(self, obj):
        if obj.property:
            return obj.property.name

    get_property.short_description = 'Property'
    get_property.admin_order_field = 'property__name'

    def get_newpropertytype(self, obj):
        if obj.newpropertytype:
            return obj.newpropertytype.name

    get_newpropertytype.short_description = 'Property type'
    get_newpropertytype.admin_order_field = 'newpropertytype__name'


class PersonAdmin(OwnDomainAdmin):
    domain_choices = {'domain': 'pk', 'user': 'person__domain', 'salutation': 'person__salutation__domain'}
    search_fields = ('user__first_name', 'user__last_name', 'nickname')
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('get_firstname', 'get_lastname', 'nickname',)

    def get_firstname(self, obj):
        return obj.user.first_name

    get_firstname.short_description = 'Firstname'
    get_firstname.admin_order_field = 'user__first_name'

    def get_lastname(self, obj):
        return obj.user.last_name

    get_lastname.short_description = 'Lastname'
    get_lastname.admin_order_field = 'user__last_name'


class VisionAdmin(OwnDomainAdmin):
    domain_lookup = 'author__domain'
    domain_choices = {'author': 'domain'}
    staff_choices = ('author',)
    search_fields = ('caption', 'preface', 'content',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('caption', 'preface', 'content', 'get_domain')
    list_filter = (
        ('domain', admin.RelatedOnlyFieldListFilter), ('author', admin.RelatedOnlyFieldListFilter))

    fieldsets = (
        (None, {
            'fields': ('caption', 'preface', 'content', 'author', 'domain')
        }),
    )

    def get_domain(self, obj):
        return obj.domain.name

    get_domain.short_description = 'Domain'
    get_domain.admin_order_field = 'domain__name'


class SchreckNetAdmin(OwnDomainAdmin):
    domain_lookup = 'author__domain'
    domain_choices = {'author': 'domain'}
    staff_choices = ('author',)
    search_fields = ('caption', 'preface', 'content',)
    actions_selection_counter = True
    date_hierarchy = 'created'
    empty_value_display = '-empty-'
    list_display = ('caption', 'preface', 'content', 'get_domain')
    list_filter = (
        ('domain', admin.RelatedOnlyFieldListFilter), ('author', admin.RelatedOnlyFieldListFilter))

    fieldsets = (
        (None, {
            'fields': ('caption', 'preface', 'content', 'author', 'domain')
        }),
    )

    def get_domain(self, obj):
        return obj.domain.name

    get_domain.short_description = 'Domain'
    get_domain.admin_order_field = 'domain__name'


admin.site.register(Action, ActionAdmin)
admin.site.register(AgeCategory, AgeCategoryAdmin)
admin.site.register(Boon, BoonAdmin)
admin.site.register(BoonCategory, BoonCategoryAdmin)
admin.site.register(Character, CharacterAdmin)
admin.site.register(CharacterCreation, CharacterCreationAdmin)
admin.site.register(CharacterProperty, CharacterPropertyAdmin)
admin.site.register(CharacterSecret, CharacterSecretAdmin)
admin.site.register(CharacterShopping, CharacterShoppingAdmin)
admin.site.register(Clan, ClanAdmin)
admin.site.register(ClanProperty, ClanPropertyAdmin)
admin.site.register(Domain, DomainAdmin)
admin.site.register(Downtime, DowntimeAdmin)
admin.site.register(Event, EventAdmin)
admin.site.register(Gender, GenderAdmin)
admin.site.register(Genealogy, GenealogyAdmin)
admin.site.register(News, NewsAdmin)
admin.site.register(Person, PersonAdmin)
admin.site.register(PoliticalFuntion, PoliticalFuntionAdmin)
admin.site.register(Property, PropertyAdmin)
admin.site.register(PropertyType, PropertyTypeAdmin)
admin.site.register(Rank, RankAdmin)
admin.site.register(Salutation, SalutationAdmin)
admin.site.register(SchreckNet, SchreckNetAdmin)
admin.site.register(Secret, SecretAdmin)
admin.site.register(Sect, SectAdmin)
admin.site.register(Xpearned, XpearnedAdmin)
admin.site.register(Xpspent, XpspentAdmin)
admin.site.register(Vision, VisionAdmin)
