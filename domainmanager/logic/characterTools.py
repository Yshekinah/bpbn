import secrets
import string

from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404

from domainmanager.models import *


# Create initial character properties
# property types are:
# 1 ... Abilities
# 2 ... Attributes
# 3 ... Backgrounds
def createInitialProperties(character):
    # initialze all initalizecharactercreation==True properties
    properties = Property.objects.filter(domain__exact=character.domain).filter(initalizeatcharactercreation__exact=Property.STATUS.yes)

    for property in properties:

        value = 0

        # set value = 1 when they are attributes, as all other properties have to be bought with XP
        if property.type.stattype == PropertyType.STATUS.physical or \
                        property.type.stattype == PropertyType.STATUS.social or \
                        property.type.stattype == PropertyType.STATUS.mental:
            value = 1

        cp = CharacterProperty(character=character, property=property, value=value)
        cp.save()

    for discipline in character.clan.disciplines.all():
        cp = CharacterProperty(character=character, property=discipline, value=0)
        cp.save()


def createInitialSecrets(character):
    secrets = Secret.objects.filter(clan=character.clan).filter(rank__lte=character.age_category.startingsecrets)


# Creation points per stat type: (age category field with the points, CharacterCreation field counting the used ones,
# lowest value). Other types cannot be changed with creation points.
CREATION_POINTS = {
    PropertyType.STATUS.physical: ('startingabilities', 'abilities', 1),
    PropertyType.STATUS.social: ('startingabilities', 'abilities', 1),
    PropertyType.STATUS.mental: ('startingabilities', 'abilities', 1),
    PropertyType.STATUS.talents: ('startingskills', 'skills', 0),
    PropertyType.STATUS.skills: ('startingskills', 'skills', 0),
    PropertyType.STATUS.knowledges: ('startingskills', 'skills', 0),
    PropertyType.STATUS.disciplines: ('startingdisciplines', 'disciplines', 0),
    PropertyType.STATUS.influences: ('startinginfluences', 'influences', 0),
    PropertyType.STATUS.backgrounds: ('startingbackgrounds', 'backgrounds', 0),
    PropertyType.STATUS.secrets: ('startingsecrets', 'secrets', 0),
}


# (CharacterCreation field, can raise, can lower) with creation points; None for types without them.
# Used by the advancedlvlup view and its buttons, so both follow the same rules.
def creationSteps(characterProperty, characterCreation):
    rule = CREATION_POINTS.get(characterProperty.property.type.stattype)
    if rule is None:
        return None
    points, counter, lowest = rule
    age = characterProperty.character.age_category
    used = getattr(characterCreation, counter)
    canRaise = used < getattr(age, points) and characterProperty.value < age.advancedlvluplimit
    canLower = used > 0 and characterProperty.value > lowest
    return counter, canRaise, canLower


# Used in charactersheet.html to display the values for each property type
def getCharacterProportiesOfType(character, type):
    # select_related: the sheet's buttons read these for every property
    return CharacterProperty.objects.filter(character=character).filter(
        property__type__stattype__exact=type).order_by('property__initalizeatcharactercreation').select_related(
        'property__type', 'character__age_category', 'character__charactercreation')


# immer das nächste Level
# Skills * 3
# Backgrounds * 4
# Attribute * 5
# disci clan * 6 (without Mentor)
# disci clan * 5 (with Mentor)
# disci off clan * 7 (with Mentor)
def checkXP(character, characterProperties):
    # Get the current XPs for a character
    characterXP = getXPforCharacter(character)

    # Atomic because we can rollback if a player spent more xp than are available
    try:
        with transaction.atomic():
            for property in characterProperties:
                oldValue = property.value
                xPCost = 0

                xPCost = xPCost + ((oldValue + 1) * property.property.type.xpmultiplier)

                if characterXP < xPCost:
                    raise ValueError()

                xpSpentEntry = Xpspent(character=character, oldvalue=oldValue, newvalue=(oldValue + 1),
                                       xpcost=xPCost, property=property.property)
                xpSpentEntry.save()

            return True

    except ValueError:

        return False


# Returns the current spendable XP of a character
def getXPforCharacter(character):
    list = [character]

    xpearned = Xpearned.objects.filter(characters__in=[character]).aggregate(Sum('value'))['value__sum']
    xpspent = Xpspent.objects.filter(character=character).aggregate(Sum('xpcost'))['xpcost__sum']

    if xpearned == None:
        xpearned = 0

    if xpspent == None:
        xpspent = 0

    return xpearned - xpspent


# Gives a random String with length
# used in creating a boon for security reasons
def random_string(length=20):
    # secrets, not random: these strings guard boon/shopping approvals and must not be guessable
    pool = string.ascii_letters + string.digits
    return ''.join(secrets.choice(pool) for i in range(length))


# give initial XP
def createInitialXP(character):
    xpearned = Xpearned(value=character.age_category.startingxp, note=str(character.age_category.startingxp) + " given at character creation")
    xpearned.save()
    xpearned.characters.add(character)


# XP a purchase costs; a flaw costs nothing (it gives its XP prize instead)
def purchaseCost(item):
    if item.property.type.stattype == PropertyType.STATUS.flaws:
        return 0
    if item.property.type.stattype == PropertyType.STATUS.merits:
        return item.property.xpprize
    if item.mentor:
        return item.property.type.xpinitialprize - item.property.domain.mentorbonus
    return item.property.type.xpinitialprize


# A character bought a property:
# It was already approved by the gm and now it has to be added to charactersheet and spend his XP
def addPropertytoCharacter(property, character):
    characterProperty = CharacterProperty(character=character, property=property.property, value=1)
    characterProperty.save()

    if property.property.type.stattype == PropertyType.STATUS.flaws:
        xpearned = Xpearned(value=property.property.xpprize, note=str(property.property))
        xpearned.save()
        xpearned.characters.add(character)
        xpearned.save()
    else:
        xpSpent = Xpspent(oldvalue=0, newvalue=1, character=character, xpcost=purchaseCost(property), property=property.property)
        xpSpent.save()


# Change the value in characterCreation table corresponding to the raised or lowered value
def changeCharacterCreationValue(character_id, characterProperty, value):
    pass
