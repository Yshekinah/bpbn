from django.shortcuts import get_object_or_404

from domainmanager.models import Character, Person


# return a list with ids of all the players domains where he has characters
def getDomainsFromUserId(user_id):
    characters = Character.objects.filter(player=user_id)

    list = []
    for character in characters:
        if character.domain.id not in list:
            list.append(character.domain.id)

    if len(list) == 0:
        list.append(Person.objects.get(pk=user_id).domain.id)

    # domains = Domain.objects.filter(character_domain__player=user_id)
    # list = []
    # for domain in domains:
    #    list.append(domain.pk)

    return list


# returns the domain the player (request.user.id) is bound to
def getDomainFromPerson(user_id):
    person = get_object_or_404(Person, pk=user_id)
    return person.domain

