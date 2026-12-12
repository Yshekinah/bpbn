from django.shortcuts import get_object_or_404

from domainmanager.models import Character, Person


# ids of the domains where the player has characters; without characters the player's own domain
def getDomainsFromUserId(user_id):
    domains = list(Character.objects.filter(player=user_id).values_list('domain', flat=True).distinct())
    return domains or [Person.objects.get(pk=user_id).domain_id]


# returns the domain the player (request.user.id) is bound to
def getDomainFromPerson(user_id):
    person = get_object_or_404(Person, pk=user_id)
    return person.domain

