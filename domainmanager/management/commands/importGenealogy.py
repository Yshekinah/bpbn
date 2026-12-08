import csv

from django.core.management.base import BaseCommand, CommandError

from domainmanager.models import *


class Command(BaseCommand):
    help = "Import (from a CSV file) or delete the genealogy. Imported entries have no character, so they are NPCs shown in all domains."
    COMMAND_IMPORT = "import"
    COMMAND_DELETE = "delete"

    # e.g. python manage.py importGenealogy import --file genealogy.csv

    def add_arguments(self, parser):
        parser.add_argument('command', nargs='+', choices=[self.COMMAND_IMPORT, self.COMMAND_DELETE])
        parser.add_argument('--file', help='CSV file for import')

    def handle(self, *args, **options):

        for command in options['command']:
            if command == self.COMMAND_IMPORT:

                filename = options['file']
                if not filename:
                    raise CommandError('import needs --file')
                # structure
                # 0 ID; 1 NAME; 2 Sire; 3 Generation at embrace; 4 Current Generation; 5 Clan

                vampires = []
                lineNumber = 0

                with open(filename, encoding='utf-8') as f:
                    reader = csv.reader(f, dialect=csv.excel, delimiter=';')
                    for row in reader:

                        if len(row):
                            vampire = Genealogy(name=row[1])

                            sire = Genealogy.objects.filter(name=row[2])

                            initial_generation = row[3]

                            current_generation = row[4]

                            clan = Clan.objects.filter(name=row[5], domain_id=1)

                            domain = Domain.objects.filter(pk=1)

                            if clan.exists():
                                vampire.clan = clan[0]

                            if sire.exists():
                                vampire.sire = sire[0]

                            if domain.exists():
                                vampire.domain = domain[0]

                            if 'bloodline' not in initial_generation:
                                vampire.initial_generation = initial_generation
                            else:
                                vampire.initial_generation = sire[0].initial_generation

                            if 'bloodline' not in current_generation:
                                vampire.current_generation = current_generation
                            else:
                                vampire.current_generation = sire[0].current_generation

                            vampire.save()

                            # print(vampire)

                        else:
                            print("WRONG: " + row)

            elif command == self.COMMAND_DELETE:
                Genealogy.objects.all().delete()
