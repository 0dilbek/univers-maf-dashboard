from django.core.management.base import BaseCommand

from bot.utils.time import cleanup_old_crocodile_guesses


class Command(BaseCommand):
    help = "Shu haftadan oldingi Krokodil bot javoblarini o'chiradi."

    def handle(self, *args, **options):
        count, week_start = cleanup_old_crocodile_guesses()
        if count:
            self.stdout.write(self.style.SUCCESS(
                f'{count} ta javob o\'chirildi '
                f'({week_start.strftime("%d.%m.%Y")} dan oldin).'
            ))
        else:
            self.stdout.write('O\'chiriladigan eski javob topilmadi.')
