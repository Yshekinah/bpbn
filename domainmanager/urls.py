from django.urls import path

from . import views

app_name = 'domainmanager'
urlpatterns = [
    path('', views.index, name='index'),
    path('characters', views.characters, name='characters'),
    path('charactersheet/<int:character_id>', views.charactersheet, name='charactersheet'),
    path('charactersheet/siresearch/', views.siresearch, name='siresearch'),
    path('characterxps/<int:character_id>', views.characterxps, name='characterxps'),
    path('characterboons/<int:character_id>', views.characterboons, name='characterboons'),
    path('characterboon_create/<int:character_id>/create', views.characterboon_create, name='characterboon_create'),
    path('characterboon_validation/<int:boon_id>/<str:hash>/<int:answer>', views.characterboon_validation,
         name='characterboon_validation'),
    path('character_create/', views.character_create, name='character_create'),
    path('characterinformation/<int:character_id>/edit/', views.characterinformation_edit, name='characterinformation_edit'),
    path('charactershopping/<int:character_id>/buy', views.charactershopping, name='charactershopping'),
    path('charactershopping/<int:character_id>/<int:item_id>/cancel', views.charactershopping_cancel, name='charactershopping_cancel'),
    path('characterbasket/<int:character_id>', views.characterbasket, name='characterbasket'),
    path('characteractions/<int:character_id>', views.characteractions, name='characteractions'),
    path('characteraction_edit/<int:action_id>', views.characteraction_edit, name='characteraction_edit'),
    path('charactersecrets/<int:character_id>', views.charactersecrets, name='charactersecrets'),
    path('charactervisions/<int:character_id>', views.charactervisions, name='charactervisions'),
    path('characterschrecknet/<int:character_id>', views.characterschrecknet, name='characterschrecknet'),
    path('players', views.players, name='players'),
    path('lvlup/<int:characterproperty_id>', views.lvlup, name='lvlup'),
    path('advancedlvlup/<int:characterproperty_id>/<str:action>', views.advancedlvlup, name='advancedlvlup'),
    path('setfinish/<int:character_id>', views.setfinish, name='setfinish'),
    path('setlevelup/<int:character_id>/<str:action>', views.setlevelup, name='setlevelup'),
    path('setquickedit/<int:character_id>/<str:action>', views.setquickedit, name='setquickedit'),
    path('genealogy', views.genealogy, name='genealogy'),
    path('adminboons', views.adminboons, name='adminboons'),
    path('adminbasket', views.adminbasket, name='adminbasket'),
    path('adminshopping_validation/<int:property_id>/<str:hash>/<int:answer>', views.adminshopping_validation,
         name='adminshopping_validation'),
    path('adminboon_validation/<int:boon_id>/<str:hash>/<int:answer>', views.adminboon_validation, name='adminboon_validation'),
    path('logout', views.logout, name='logout'),
]
