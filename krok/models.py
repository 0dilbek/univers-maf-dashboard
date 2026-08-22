from django.contrib.auth.hashers import check_password as _check_password
from django.contrib.auth.hashers import make_password
from django.db import models


class KrokAdminUser(models.Model):
    username = models.CharField(max_length=150, unique=True)
    password = models.CharField(max_length=256)
    is_active = models.BooleanField(default=True)
    last_login = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "krok_admin_users"

    def set_password(self, raw_password):
        self.password = make_password(raw_password)

    def check_password(self, raw_password):
        return _check_password(raw_password, self.password)

    def __str__(self):
        return self.username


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


class KrokAdminLog(models.Model):
    ACTION_CHOICES = [
        ('login', 'Kirish'),
        ('logout', 'Chiqish'),
        ('create_category', 'Kategoriya qo\'shdi'),
        ('edit_category', 'Kategoriya tahrirladi'),
        ('delete_category', 'Kategoriya o\'chirdi'),
        ('create_word', 'So\'z qo\'shdi'),
        ('edit_word', 'So\'zni tahrirladi'),
        ('delete_word', 'So\'z o\'chirdi'),
    ]
    admin = models.ForeignKey(KrokAdminUser, related_name='logs', on_delete=models.CASCADE)
    action = models.CharField(max_length=64, choices=ACTION_CHOICES)
    detail = models.TextField(blank=True, default='')
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'krok_admin_logs'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.admin.username} — {self.action} ({self.created_at})'
