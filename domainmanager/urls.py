from django.conf import settings
from django.urls import re_path
from django.conf.urls.static import static

from . import views

app_name = 'domainmanager'

urlpatterns = [
    # ex: /domainmanager/
    re_path(r'^$', views.index, name='index'),

    # List of all characters
    #  ex: /domainmanager/characters
    re_path(r'^characters$', views.characters, name='characters'),

    # View one charactersheet
    #  ex: /domainmanager/charactersheet/1
    re_path(r'^charactersheet/(?P<character_id>[0-9]+)$', views.charactersheet, name='charactersheet'),

    # Search for a Sire
    #  ex: /domainmanager/charactersheet/siresearch
    re_path(r'^charactersheet/siresearch/$', views.siresearch, name='siresearch'),

    # View xp for one character
    #  ex: /domainmanager/characterxps/1
    re_path(r'^characterxps/(?P<character_id>[0-9]+)$', views.characterxps, name='characterxps'),

    # View boons for one character
    #  ex: /domainmanager/characterboons/1
    re_path(r'^characterboons/(?P<character_id>[0-9]+)$', views.characterboons, name='characterboons'),

    # View boons for one character
    #  ex: /domainmanager/characterboon_create/1
    re_path(r'^characterboon_create/(?P<character_id>[0-9]+)/create$', views.characterboon_create, name='characterboon_create'),

    # Validate boons for one character
    #  ex: /domainmanager/characterboon_validation/1/1bfkdjbf/2
    re_path(r'^characterboon_validation/(?P<boon_id>[0-9]+)/(?P<hash>[A-Za-z0-9]+)/(?P<answer>[0-9]+)$',
        views.characterboon_validation, name='characterboon_validation'),

    # Create / Create one charactersheet
    #  ex: /domainmanager/character_create
    re_path(r'^character_create/', views.character_create, name='character_create'),
    # Create / Edit one charactersheet

    #  ex: /domainmanager/characterinformation/1/edit
    re_path(r'^characterinformation/(?P<character_id>[0-9]+)/edit/', views.characterinformation_edit, name='characterinformation_edit'),

    # Buy new character stuff e.g. disciplines, rituals, etc...
    #  ex: /domainmanager/charactershopping/1/buy
    re_path(r'^charactershopping/(?P<character_id>[0-9]+)/buy', views.charactershopping, name='charactershopping'),

    # Cancel a previously ordered character stuff e.g. disciplines, rituals, etc...
    #  ex: /domainmanager/charactershopping/1/cancel
    re_path(r'^charactershopping/(?P<character_id>[0-9]+)/(?P<item_id>[0-9]+)/cancel', views.charactershopping_cancel, name='charactershopping_cancel'),

    # View character stuff in your basket e.g. disciplines, rituals, etc...
    #  ex: /domainmanager/characterbasket/1
    re_path(r'characterbasket/(?P<character_id>[0-9]+)', views.characterbasket, name='characterbasket'),

    # View your character downtime actions
    #  ex: /domainmanager/characteractions/1
    re_path(r'characteractions/(?P<character_id>[0-9]+)', views.characteractions, name='characteractions'),

    # Edit your character downtime actions
    #  ex: /domainmanager/characteractions_edit/1
    re_path(r'characteraction_edit/(?P<action_id>[0-9]+)', views.characteraction_edit, name='characteraction_edit'),

    # View the secrets your character knows about
    #  ex: /domainmanager/charactersecrets/1
    re_path(r'charactersecrets/(?P<character_id>[0-9]+)', views.charactersecrets, name='charactersecrets'),

    # View the visions your character knows about
    #  ex: /domainmanager/charactervisions/1
    re_path(r'charactervisions/(?P<character_id>[0-9]+)', views.charactervisions, name='charactervisions'),

    # View the SchreckNet messages your character knows about
    #  ex: /domainmanager/characterschrecknet/1
    re_path(r'characterschrecknet/(?P<character_id>[0-9]+)', views.characterschrecknet, name='characterschrecknet'),

    # List of all players
    #  ex: /domainmanager/players
    re_path(r'^players$', views.players, name='players'),

    # LvlUp one CharacterProperty in charactersheet
    # ex: /domainmanager/lvlup/1
    re_path(r'^lvlup/(?P<characterproperty_id>[0-9]+)$', views.lvlup, name='lvlup'),

    # Raise or lower one unfinished CharacterProperty in charactersheet
    # ex: /domainmanager/playersummary/1
    re_path(r'^advancedlvlup/(?P<characterproperty_id>[0-9]+)/(?P<action>[A-Za-z]+)$', views.advancedlvlup, name='advancedlvlup'),

    # Set the charcter to finish
    # ex: /domainmanager/setfinish/55
    re_path(r'^setfinish/(?P<character_id>[0-9]+)$', views.setfinish, name='setfinish'),

    # Toggle the levelup mode for a character
    # ex: /domainmanager/setfinish/55/yes
    re_path(r'^setlevelup/(?P<character_id>[0-9]+)/(?P<action>[A-Za-z]+)$', views.setlevelup, name='setlevelup'),

    # Toggle the quickedit mode for a character
    # ex: /domainmanager/setquickedit/55/yes
    re_path(r'^setquickedit/(?P<character_id>[0-9]+)/(?P<action>[A-Za-z]+)$', views.setquickedit, name='setquickedit'),

    # View of the genealogy
    #  ex: /domainmanager/genealogy
    re_path(r'^genealogy$', views.genealogy, name='genealogy'),


    # View of the genealogy2
    #  ex: /domainmanager/genealogy
    re_path(r'^genealogy2$', views.genealogy2, name='genealogy2'),

    #############################################################ADMINAREA#############################################################

    # Admin view for all boons
    #  ex: /domainmanager/adminboons
    re_path(r'^adminboons$', views.adminboons, name='adminboons'),

    # Admin view for all baskets (stuff players want to buy)
    #  ex: /domainmanager/adminbasket
    re_path(r'^adminbasket$', views.adminbasket, name='adminbasket'),

    # Admin edit form for all baskets (stuff players want to buy)
    #  ex: /domainmanager/adminshopping_validation
    re_path(r'^adminshopping_validation/(?P<property_id>[0-9]+)/(?P<hash>[A-Za-z0-9]+)/(?P<answer>[0-9]+)$',
        views.adminshopping_validation, name='adminshopping_validation'),

    # Validate boons as a GM
    #  ex: /domainmanager/adminboon_validation/1/1bfkdjbf/2
    re_path(r'^adminboon_validation/(?P<boon_id>[0-9]+)/(?P<hash>[A-Za-z0-9]+)/(?P<answer>[0-9]+)$',
        views.adminboon_validation, name='adminboon_validation'),

    #############################################################SYSTEM#############################################################
    # Logout
    #  ex: /domainmanager/logout
    re_path(r'^logout', views.logout, name='logout'),

]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
