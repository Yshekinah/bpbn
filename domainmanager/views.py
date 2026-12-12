from collections import defaultdict
from functools import wraps

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.db.models import Sum
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.shortcuts import redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import *
from .logic import adminTools, characterTools
from .models import *


# , Boon, Character, CharacterShopping, Clan, Domain, Person, Property, PropertyType, Vampire, Xpearned, Xpspent


def checkOwnsCharacter(user, character_id):
    """Raise 404 unless the user owns the character (superusers may access every character)."""
    if not (user.is_superuser or Character.objects.filter(pk=character_id, player__pk=user.pk).exists()):
        raise Http404


# handy decorator so only superusers and users who own the correspondng character
# are allowed to manipulate or view content regarding the character
def hasCharacter(func):
    @wraps(func)
    def func_wrapper(request, character_id, *args, **kwargs):
        checkOwnsCharacter(request.user, character_id)
        return func(request, character_id, *args, **kwargs)

    return func_wrapper


@login_required()
def index(request):
    return render(request, 'domainmanager/base.html')


@login_required()
def characters(request):
    # Just get the main clans
    clans = Clan.objects.all().exclude(parent__isnull=False).order_by('name')

    # Just get the bloodlines
    bloodlines = Clan.objects.all().filter(parent__gte=1).order_by('name')

    if request.user.is_staff:
        characters = Character.objects.all().order_by('clan')
    else:
        characters = Character.objects.all().filter(domain=adminTools.getDomainFromPerson(request.user.id)).order_by('clan')

    context = {'clans': clans, 'bloodlines': bloodlines, 'characters': characters, }

    return render(request, 'domainmanager/characters.html', context)


@login_required()
def players(request):
    if request.user.is_staff:
        users = User.objects.all()
        characters = Character.objects.all().order_by('clan')
    else:
        users = User.objects.filter(person__domain=adminTools.getDomainFromPerson(request.user.id))
        characters = Character.objects.all().filter(domain=adminTools.getDomainFromPerson(request.user.id)).order_by('clan')

    context = {'users': users, 'characters': characters, }

    return render(request, 'domainmanager/players.html', context)


@login_required()
@hasCharacter
def charactersheet(request, character_id):
    character = get_object_or_404(Character, pk=character_id)

    physical = characterTools.getCharacterProportiesOfType(character, PropertyType.STATUS.physical)
    social = characterTools.getCharacterProportiesOfType(character, PropertyType.STATUS.social)
    mental = characterTools.getCharacterProportiesOfType(character, PropertyType.STATUS.mental)

    talents = characterTools.getCharacterProportiesOfType(character, PropertyType.STATUS.talents)
    skills = characterTools.getCharacterProportiesOfType(character, PropertyType.STATUS.skills)
    knowledges = characterTools.getCharacterProportiesOfType(character, PropertyType.STATUS.knowledges)
    backgrounds = characterTools.getCharacterProportiesOfType(character, PropertyType.STATUS.backgrounds)
    merits = characterTools.getCharacterProportiesOfType(character, PropertyType.STATUS.merits)
    flaws = characterTools.getCharacterProportiesOfType(character, PropertyType.STATUS.flaws)
    disciplines = characterTools.getCharacterProportiesOfType(character, PropertyType.STATUS.disciplines)
    rituals = characterTools.getCharacterProportiesOfType(character, PropertyType.STATUS.rituals)
    thaumaturgicpaths = characterTools.getCharacterProportiesOfType(character, PropertyType.STATUS.thaumaturgicpaths)
    necromanticpaths = characterTools.getCharacterProportiesOfType(character, PropertyType.STATUS.necromanticpaths)
    influences = characterTools.getCharacterProportiesOfType(character, PropertyType.STATUS.influences)
    xpleft = characterTools.getXPforCharacter(character)
    xpearned = Xpearned.objects.filter(characters__in=[character]).aggregate(Sum('value'))['value__sum']
    characterCreation = get_object_or_404(CharacterCreation, character=character)

    if xpearned == None:
        xpearned = 0

    context = {'character': character, 'disciplines': disciplines, 'rituals': rituals,
               'thaumaturgicpaths': thaumaturgicpaths, 'necromanticpaths': necromanticpaths, 'xpleft': xpleft, 'xpearned': xpearned,
               'skills': skills, 'talents': talents, 'knowledges': knowledges, 'merits': merits, 'flaws': flaws, 'physical': physical,
               'social': social, 'mental': mental, 'influences': influences, 'backgrounds': backgrounds, 'characterCreation': characterCreation}

    request.session['active_character_id'] = character.pk
    request.session['active_character_name'] = character.firstname + " " + character.lastname
    request.session.modified = True

    return render(request, 'domainmanager/charactersheet.html', context)


@login_required()
def siresearch(request):
    context = {}

    if request.method == 'POST':

        searchparam = request.POST['search_text']
        # Search for characters with searchterm inside firstname, lastname or nickname
        # who are from the players domain
        # limit the results to 5
        characters = Character.objects.filter(
            Q(firstname__contains=searchparam) | Q(lastname__contains=searchparam) | Q(nickname__contains=searchparam)).filter(
            domain=adminTools.getDomainFromPerson(request.user.id))[:5]

        return render(request, 'domainmanager/customTags/sireResults.html', {'sires': characters})


# Create the character
@login_required()
def character_create(request):
    form = CharacterFormCreate(request.POST or None)

    # Superusers may create characters for anyone. Everyone else is limited to their own Person and
    # domain; the limits must also apply to POST, or a crafted request could bypass them.
    if not request.user.is_superuser:
        person = get_object_or_404(Person, pk=request.user.id)
        form.fields['player'].queryset = Person.objects.filter(pk=request.user.id)
        form.fields['salutation'].queryset = Salutation.objects.filter(domain=person.domain)
        form.fields['sect'].queryset = Sect.objects.filter(domain=person.domain)
        form.fields['rank'].queryset = Rank.objects.filter(domain=person.domain)
        form.fields['gender'].queryset = Gender.objects.filter(domain=person.domain)
        form.fields['function'].queryset = PoliticalFuntion.objects.filter(domain=person.domain)

        if not request.user.is_staff:
            form.fields['clan'].queryset = Clan.objects.filter(domain=person.domain).exclude(standardclan__exact=Clan.STATUS.restricted)

        form.fields['age_category'].queryset = AgeCategory.objects.filter(domain=person.domain)
        form.fields['domain'].queryset = Domain.objects.filter(pk=person.domain.id)
        form.fields['sire'].queryset = Character.objects.filter(domain=person.domain)

    if request.method == "POST":
        if form.is_valid():
            character = form.save()
            character.finished = False
            character.save()

            if character.domain.advancedcharactercreation == True:
                characterCreation = CharacterCreation()
                characterCreation.character = character
                characterCreation.abilities = 0
                characterCreation.skills = 0
                characterCreation.disciplines = 0
                characterCreation.backgrounds = 0
                characterCreation.influences = 0
                characterCreation.secrets = 0
                characterCreation.save()
            else:
                # If not advanced character creation rules, set finished True
                character.finished = True

            characterTools.createInitialProperties(character)
            characterTools.createInitialXP(character)

            return redirect('domainmanager:charactersheet', character.pk)

    return render(request, 'domainmanager/forms/character_create.html', {'form': form})


# Edit the character
@login_required()
@hasCharacter
def characterinformation_edit(request, character_id):
    character = get_object_or_404(Character, pk=character_id)

    #    action = form.save(commit=False)
    #    action.character = actionObject.character
    #    action.downtime = actionObject.downtime
    #    action.save()

    if request.method == "POST":
        form = CharacterFormEdit(request.POST, request.FILES, instance=character)

        if form.is_valid():
            character = form.save()
            character.save()
            return redirect('domainmanager:charactersheet', character_id)

    else:
        form = CharacterFormEdit(instance=character)

    context = {'form': form, 'character': character}

    return render(request, 'domainmanager/forms/characterinformation_edit.html', context)


@login_required()
@hasCharacter
def characterxps(request, character_id):
    character = get_object_or_404(Character, pk=character_id)

    xpEarned = Xpearned.objects.filter(characters__in=[character]).order_by('-timestamp')
    xpSpent = Xpspent.objects.filter(character=character).order_by('-timestamp')

    valueXpEarned = Xpearned.objects.filter(characters__in=[character]).aggregate(Sum('value'))['value__sum']
    valueXpSpent = Xpspent.objects.filter(character=character).aggregate(Sum('xpcost'))['xpcost__sum']

    context = {'character': character, 'xpSpent': xpSpent, 'xpEarned': xpEarned, 'valueXpEarned': valueXpEarned, 'valueXpSpent': valueXpSpent}
    return render(request, 'domainmanager/characterxps.html', context)


@login_required()
@hasCharacter
def characterboons(request, character_id):
    character = get_object_or_404(Character, pk=character_id)

    masterBoons = Boon.objects.filter(master=character).order_by('-timestamp')
    slaveBoons = Boon.objects.filter(slave=character).order_by('-timestamp')

    context = {'character': character, 'masterBoons': masterBoons, 'slaveBoons': slaveBoons}
    return render(request, 'domainmanager/characterboons.html', context)


@login_required()
@hasCharacter
def characterboon_create(request, character_id):
    character = get_object_or_404(Character, pk=character_id)

    if request.method == 'POST':
        form = BoonForm(request.POST)

        if form.is_valid():
            boon = form.save(commit=False)
            boon.master = character
            boon.hash_gm = characterTools.random_string(20)
            boon.hash_slave = characterTools.random_string(20)
            boon.hash_master = characterTools.random_string(20)
            boon.save()

            return redirect('domainmanager:characterboons', character_id)

    else:
        data = {'master': character}
        form = BoonForm(initial=data)
        form.fields['slave'].queryset = Character.objects.exclude(pk=character.pk).order_by('lastname')

    context = {'character': character, 'form': form}
    return render(request, 'domainmanager/forms/characterboon_create.html', context)


@login_required()
@require_POST
def characterboon_validation(request, boon_id, hash, answer):
    boon = get_object_or_404(Boon, pk=boon_id)
    answer = int(answer)

    # The slave accepts or declines the boon, the master marks it as resolved.
    # The hash says which side answers; that side's character must belong to the user.
    if hash == boon.hash_slave and answer in (Boon.STATUS.accepted, Boon.STATUS.declined):
        character = boon.slave
        boon.approvedbyslave = answer
    elif boon.master and hash == boon.hash_master and answer == Boon.STATUS.resolved:
        character = boon.master
        boon.approvedbymaster = answer
    else:
        raise Http404

    checkOwnsCharacter(request.user, character.pk)
    boon.save()

    return redirect('domainmanager:characterboons', character.pk)


@login_required()
@hasCharacter
def charactershopping(request, character_id):
    character = get_object_or_404(Character, pk=character_id)
    xpLeft = characterTools.getXPforCharacter(character)

    # Only properties of the character's domain that it does not own and can afford. Set for POST as well,
    # or a crafted request could buy anything.
    properties = Property.objects.filter(domain=character.domain).exclude(
        pk__in=CharacterProperty.objects.filter(character=character).values('property')).filter(
        type__xpinitialprize__lte=xpLeft).order_by('type')

    if request.method == 'POST':
        form = CharacterShoppingForm(request.POST)
        form.fields['property'].queryset = properties

        # As this form was not automatically created by a model
        # we also have to fill out the values manually.
        # Without a property (e.g. the type has nothing left to buy) nothing is saved:
        # the GM could not accept such a purchase.
        if form.is_valid() and form.cleaned_data['property']:
            purchasedProperty = CharacterShopping()
            purchasedProperty.property = form.cleaned_data['property']
            purchasedProperty.mentor = form.cleaned_data['mentor']
            purchasedProperty.character = character
            purchasedProperty.hash_gm = characterTools.random_string(20)
            purchasedProperty.save()

        return redirect('domainmanager:characterbasket', character_id)

    else:

        form = CharacterShoppingForm()
        form.fields['property'].queryset = properties

        propertytypes = PropertyType.objects.all()

        form.fields['character'] = character

    context = {'character': character, 'form': form, 'properties': properties, 'propertytypes': propertytypes}
    return render(request, 'domainmanager/forms/charactershopping.html', context)


@login_required()
@require_POST
@hasCharacter
def charactershopping_cancel(request, character_id, item_id):
    item = get_object_or_404(CharacterShopping, pk=item_id, character_id=character_id)

    if item.approvedbygm == item.STATUS.waiting:
        item.delete()

    return redirect('domainmanager:characterbasket', character_id)


@login_required()
@hasCharacter
def characterbasket(request, character_id):
    character = get_object_or_404(Character, pk=character_id)

    basket = CharacterShopping.objects.filter(character=character).filter(approvedbygm=CharacterShopping.STATUS.waiting).order_by('-timestamp')

    context = {'character': character, 'basket': basket}
    return render(request, 'domainmanager/characterbasket.html', context)


@login_required()
@require_POST
def lvlup(request, characterproperty_id):
    characterProperty = get_object_or_404(CharacterProperty, pk=characterproperty_id)
    character = characterProperty.character
    checkOwnsCharacter(request.user, character.pk)

    oldValue = characterProperty.value
    if oldValue < character.age_category.lvluplimit:
        with transaction.atomic():
            # Raise only from the value read above: of two requests at once (a double-click) only one raises and pays.
            raised = CharacterProperty.objects.filter(pk=characterProperty.pk, value=oldValue).update(
                value=oldValue + 1, timestamp=timezone.now())
            if raised and not characterTools.checkXP(character, [characterProperty]):
                transaction.set_rollback(True)

    return redirect('domainmanager:charactersheet', character.pk)


@login_required()
@require_POST
def advancedlvlup(request, characterproperty_id, action):
    if action not in ('raise', 'lower'):
        raise Http404
    characterProperty = get_object_or_404(CharacterProperty, pk=characterproperty_id)
    character_id = characterProperty.character.pk
    checkOwnsCharacter(request.user, character_id)
    characterCreation = get_object_or_404(CharacterCreation, character_id=character_id)
    if characterProperty.character.finished:
        raise Http404
    if action == 'raise' and characterProperty.value >= characterProperty.character.age_category.advancedlvluplimit:
        return redirect('domainmanager:charactersheet', character_id)

    if action == 'raise':
        value = 1
    else:
        value = -1

    if characterProperty.property.type.stattype in (PropertyType.STATUS.physical, PropertyType.STATUS.social, PropertyType.STATUS.mental):
        if characterProperty.character.age_category.startingabilities >= characterCreation.abilities + value:

            if action == 'lower' and not characterProperty.value == 1:
                characterProperty.value += value
                characterCreation.abilities += value
            elif action == 'raise':
                characterProperty.value += value
                characterCreation.abilities += value

    elif characterProperty.property.type.stattype in (PropertyType.STATUS.skills, PropertyType.STATUS.talents, PropertyType.STATUS.knowledges):
        if characterProperty.character.age_category.startingskills >= characterCreation.skills + value:

            if action == 'lower' and not characterProperty.value == 0 and not characterCreation.skills == 0:
                characterProperty.value += value
                characterCreation.skills += value
            elif action == 'raise':
                characterProperty.value += value
                characterCreation.skills += value

    elif characterProperty.property.type.stattype == PropertyType.STATUS.disciplines:
        if characterProperty.character.age_category.startingdisciplines >= characterCreation.disciplines + value:

            if action == 'lower' and not characterProperty.value == 0 and not characterCreation.disciplines == 0:
                characterProperty.value += value
                characterCreation.disciplines += value
            elif action == 'raise':
                characterProperty.value += value
                characterCreation.disciplines += value

    elif characterProperty.property.type.stattype == PropertyType.STATUS.influences:
        if characterProperty.character.age_category.startinginfluences >= characterCreation.influences + value:

            if action == 'lower' and not characterProperty.value == 0 and not characterCreation.influences == 0:
                characterProperty.value += value
                characterCreation.influences += value
            elif action == 'raise':
                characterProperty.value += value
                characterCreation.influences += value

    elif characterProperty.property.type.stattype == PropertyType.STATUS.backgrounds:
        if characterProperty.character.age_category.startingbackgrounds >= characterCreation.backgrounds + value:

            if action == 'lower' and not characterProperty.value == 0 and not characterCreation.backgrounds == 0:
                characterProperty.value += value
                characterCreation.backgrounds += value
            elif action == 'raise':
                characterProperty.value += value
                characterCreation.backgrounds += value

    elif characterProperty.property.type.stattype == PropertyType.STATUS.secrets:
        if characterProperty.character.age_category.startingsecrets >= characterCreation.secrets + value:

            if action == 'lower' and not characterProperty.value == 0 and not characterCreation.secrets == 0:
                characterProperty.value += value
                characterCreation.secrets += value
            elif action == 'raise':
                characterProperty.value += value
                characterCreation.secrets += value

    characterCreation.save()
    characterProperty.save()

    return redirect('domainmanager:charactersheet', character_id)


@login_required()
@require_POST
@hasCharacter
def setfinish(request, character_id):
    character = get_object_or_404(Character, pk=character_id)
    character.finished = True
    character.save()
    return redirect('domainmanager:charactersheet', character_id)


@login_required()
@require_POST
@hasCharacter
def setlevelup(request, character_id, action):
    character = get_object_or_404(Character, pk=character_id)
    if action == 'yes':
        character.levelup = True
    else:
        character.levelup = False
    character.save()
    return redirect('domainmanager:charactersheet', character_id)


@login_required()
@require_POST
@hasCharacter
def setquickedit(request, character_id, action):
    character = get_object_or_404(Character, pk=character_id)
    if action == 'yes':
        character.quickedit = True
    else:
        character.quickedit = False
    character.save()
    return redirect('domainmanager:charactersheet', character_id)


@login_required()
@hasCharacter
def characteractions(request, character_id):
    character = get_object_or_404(Character, pk=character_id)

    downtimes = Downtime.objects.all()

    actions = Action.objects.filter(character=character)

    context = {'downtimes': downtimes, 'actions': actions, 'character': character}
    return render(request, 'domainmanager/characteractions.html', context)


@login_required()
def characteraction_edit(request, action_id):
    actionObject = get_object_or_404(Action, pk=action_id)
    checkOwnsCharacter(request.user, actionObject.character_id)
    if actionObject.is_past_due:
        raise PermissionDenied('The deadline of this downtime has passed.')

    if request.method == "POST":
        form = ActionForm(request.POST, request.FILES, instance=actionObject)

        if form.is_valid():
            form.save()
            return redirect('domainmanager:characteractions', actionObject.character_id)

    else:
        form = ActionForm(instance=actionObject)

    context = {'form': form, 'action': actionObject}

    return render(request, 'domainmanager/forms/characteraction_edit.html', context)


@login_required()
@hasCharacter
def charactersecrets(request, character_id):
    character = get_object_or_404(Character, pk=character_id)

    characterSecrets = CharacterSecret.objects.filter(character=character).order_by('secret__rank')

    container = {}

    for characterSecret in characterSecrets:
        clan = characterSecret.secret.clan

        container.setdefault(clan.name, [])
        container[clan.name].append(characterSecret.secret)

    context = {'character': character, 'secrets': container}

    return render(request, 'domainmanager/charactersecrets.html', context)


@login_required()
@hasCharacter
def charactervisions(request, character_id):
    character = get_object_or_404(Character, pk=character_id)

    visions = Vision.objects.filter(visionlevel__lte=character.visionlevel).filter(domain=character.domain).order_by('visionlevel')

    context = {'character': character, 'visions': visions}

    return render(request, 'domainmanager/charactervisions.html', context)


@login_required()
@hasCharacter
def characterschrecknet(request, character_id):
    character = get_object_or_404(Character, pk=character_id)

    messages = SchreckNet.objects.filter(schrecknetlevel__lte=character.schrecknetlevel).filter(domain=character.domain).order_by('schrecknetlevel')

    context = {'character': character, 'messages': messages}

    return render(request, 'domainmanager/characterschrecknet.html', context)


def genealogyTree(domain):
    """The sire tree as nested dicts for the JIT spacetree: NPCs (no character) are shared by all domains,
    player characters show only in their own domain."""
    vampires = list(Genealogy.objects.filter(Q(character__isnull=True) | Q(character__domain=domain)).values('id', 'name', 'sire_id'))
    ids = {v['id'] for v in vampires}
    children = defaultdict(list)
    for v in vampires:
        # a hidden sire (player character of another domain) makes the vampire a root
        children[v['sire_id'] if v['sire_id'] in ids else None].append(v)

    # Built from the roots down, so vampires in a sire loop (possible via the admin) are left out instead of looping.
    def node(v):
        return {'id': str(v['id']), 'name': v['name'], 'children': [node(c) for c in children[v['id']]]}

    roots = [node(v) for v in children[None]]
    return roots[0] if len(roots) == 1 else {'id': 'root', 'name': 'Genealogy', 'children': roots}


@login_required()
def genealogy(request):
    tree = genealogyTree(adminTools.getDomainFromPerson(request.user.id))
    return render(request, 'domainmanager/genealogy.html', {'tree': tree})


#############################################################ADMINAREA#############################################################

def getObjectInGmDomain(user, model, pk, domain_lookup):
    """Fetch an object for a GM action, but only from the GM's own domain (superusers: any domain)."""
    filters = {'pk': pk}
    if not user.is_superuser:
        filters[domain_lookup] = adminTools.getDomainFromPerson(user.id)
    return get_object_or_404(model, **filters)


@login_required()
@staff_member_required
def adminboons(request):
    # get only GM-WAITING & SLAVE-ACCEPTED boons - those the GM has to validate within his own dommain
    currentBoons = Boon.objects.filter(~Q(approvedbyslave__exact=Boon.STATUS.declined), Q(approvedbygm__exact=Boon.STATUS.waiting)) \
        .filter(slave__domain=adminTools.getDomainFromPerson(request.user.id)) \
        .order_by('-timestamp')

    # get the already validated boons for a log view
    oldBoons = Boon.objects.filter(Q(approvedbygm__exact=Boon.STATUS.accepted) | Q(approvedbygm__exact=Boon.STATUS.declined) | Q(
        approvedbyslave__exact=Boon.STATUS.declined)).filter(slave__domain=adminTools.getDomainFromPerson(request.user.id)).order_by('-timestamp')

    context = {'currentBoons': currentBoons, 'oldBoons': oldBoons}
    return render(request, 'domainmanager/adminboons.html', context)


@login_required()
@staff_member_required
def adminbasket(request):
    currentBasket = CharacterShopping.objects.filter(approvedbygm__exact=CharacterShopping.STATUS.waiting).filter(
        character__domain=adminTools.getDomainFromPerson(request.user.id)).order_by('-timestamp')
    oldBasket = CharacterShopping.objects.exclude(approvedbygm__exact=CharacterShopping.STATUS.waiting).filter(
        character__domain=adminTools.getDomainFromPerson(request.user.id)).order_by('-timestamp')

    context = {'currentBasket': currentBasket, 'oldBasket': oldBasket}
    return render(request, 'domainmanager/adminbasket.html', context)


@login_required()
@require_POST
@staff_member_required
def adminshopping_validation(request, property_id, hash, answer):
    property = getObjectInGmDomain(request.user, CharacterShopping, property_id, 'character__domain')
    answer = int(answer)

    if hash != property.hash_gm or answer not in (property.STATUS.accepted, property.STATUS.declined):
        raise Http404

    # The shop checked price and ownership when the player asked; other purchases may have been accepted since.
    if answer == property.STATUS.accepted and property.approvedbygm == property.STATUS.waiting:
        if CharacterProperty.objects.filter(character=property.character, property=property.property).exists():
            messages.error(request, f'Not accepted: {property.character} already has {property.property}.')
            return redirect('domainmanager:adminbasket')
        if characterTools.purchaseCost(property) > characterTools.getXPforCharacter(property.character):
            messages.error(request, f'Not accepted: {property.character} has not enough XP for {property.property}.')
            return redirect('domainmanager:adminbasket')

    # Decide only once, also when two requests come at once (a double-click):
    # accepting again would add the property and charge the XP a second time.
    with transaction.atomic():
        decided = CharacterShopping.objects.filter(pk=property.pk, approvedbygm=property.STATUS.waiting).update(
            approvedbygm=answer, timestamp=timezone.now())
        if decided and answer == property.STATUS.accepted:
            # create a characterproperty and XP payment
            characterTools.addPropertytoCharacter(property, property.character)

    return redirect('domainmanager:adminbasket')


@login_required()
@require_POST
@staff_member_required
def adminboon_validation(request, boon_id, hash, answer):
    boon = getObjectInGmDomain(request.user, Boon, boon_id, 'slave__domain')
    answer = int(answer)

    if hash != boon.hash_gm or answer not in (boon.STATUS.accepted, boon.STATUS.declined):
        raise Http404

    boon.approvedbygm = answer
    boon.save()

    return redirect('domainmanager:adminboons')


@require_POST
def logout(request):
    auth_logout(request)
    return redirect('domainmanager:index')
