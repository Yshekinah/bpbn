import csv

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from domainmanager.models import *


class Command(BaseCommand):
    help = "Import (from a CSV file) or delete the genealogy. Imported entries have no character, so they are NPCs shown in all domains."
    COMMAND_IMPORT = "import"
    COMMAND_DELETE = "delete"

    # e.g. python manage.py importGenealogy import --file genealogy.csv

    def add_arguments(self, parser):
        parser.add_argument('command', nargs='+', choices=[self.COMMAND_IMPORT, self.COMMAND_DELETE])
        parser.add_argument('--file', help='CSV file for import')
        parser.add_argument('--domain', type=int, default=1, help='Domain whose clans the CSV names (default: 1)')

    def handle(self, *args, **options):

        for command in options['command']:
            if command == self.COMMAND_IMPORT:

                filename = options['file']
                if not filename:
                    raise CommandError('import needs --file')
                domain_id = options['domain']
                if not Domain.objects.filter(pk=domain_id).exists():
                    raise CommandError(f'There is no domain {domain_id}')

                # All lines or none: a bad line stops the import without leaving half of the file behind.
                with open(filename, encoding='utf-8') as f, transaction.atomic():
                    reader = csv.reader(f, dialect=csv.excel, delimiter=';')
                    for lineNumber, row in enumerate(reader, start=1):
                        if row:  # blank lines are skipped
                            self.importRow(row, domain_id, lineNumber)

            elif command == self.COMMAND_DELETE:
                Genealogy.objects.all().delete()

    # structure: 0 ID; 1 NAME; 2 Sire; 3 Generation at embrace; 4 Current Generation; 5 Clan
    # A generation of "bloodline" takes the sire's.
    def importRow(self, row, domain_id, lineNumber):
        if len(row) < 6:
            raise CommandError(f'Line {lineNumber}: expected 6 columns, got {len(row)}: {row}')

        sire = Genealogy.objects.filter(name=row[2]).first()
        vampire = Genealogy(name=row[1], sire=sire, clan=Clan.objects.filter(name=row[5], domain_id=domain_id).first(),
                            domain_id=domain_id)

        for field, value in (('initial_generation', row[3]), ('current_generation', row[4])):
            if 'bloodline' in value:
                if sire is None:
                    raise CommandError(f'Line {lineNumber}: "{value}" needs the sire "{row[2]}" in an earlier line')
                value = getattr(sire, field)
            setattr(vampire, field, value)

        try:
            vampire.save()
        except ValueError as e:
            raise CommandError(f'Line {lineNumber}: {e}') from e
