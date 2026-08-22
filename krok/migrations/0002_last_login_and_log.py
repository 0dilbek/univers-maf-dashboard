import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('krok', '0001_initial'),
    ]
    operations = [
        migrations.AddField(
            model_name='krokadminuser',
            name='last_login',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name='KrokAdminLog',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action', models.CharField(choices=[
                    ('login', 'Kirish'),
                    ('logout', 'Chiqish'),
                    ('create_category', "Kategoriya qo'shdi"),
                    ('edit_category', 'Kategoriya tahrirladi'),
                    ('delete_category', "Kategoriya o'chirdi"),
                    ('create_word', "So'z qo'shdi"),
                    ('edit_word', "So'zni tahrirladi"),
                    ('delete_word', "So'z o'chirdi"),
                ], max_length=64)),
                ('detail', models.TextField(blank=True, default='')),
                ('ip', models.GenericIPAddressField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('admin', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='logs',
                    to='krok.krokadminuser',
                )),
            ],
            options={
                'db_table': 'krok_admin_logs',
                'ordering': ['-created_at'],
            },
        ),
    ]
