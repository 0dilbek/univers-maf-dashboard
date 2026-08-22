from django.db import models


class KrokCategory(models.Model):
    # name crocodile_words.category qiymati bilan mos keladigan slug ustunidir.
    name = models.CharField(max_length=64, unique=True, db_column='slug')
    display_name = models.CharField(max_length=128)
    emoji = models.CharField(max_length=8, default='📝')
    order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    is_special = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "crocodile_categories"
        managed = False
        ordering = ['order', 'name']

    def __str__(self):
        return self.display_name

    def delete(self, *args, **kwargs):
        from bot.models import CrocodileWord
        CrocodileWord.objects.filter(category=self.name).delete()
        super().delete(*args, **kwargs)
