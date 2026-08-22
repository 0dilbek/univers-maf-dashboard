from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name='KrokCategory',
                    fields=[
                        ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('name', models.CharField(db_column='slug', max_length=64, unique=True)),
                        ('display_name', models.CharField(max_length=128)),
                        ('emoji', models.CharField(default='📝', max_length=8)),
                        ('order', models.IntegerField(default=0)),
                        ('is_active', models.BooleanField(default=True)),
                        ('is_special', models.BooleanField(default=False)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                    ],
                    options={
                        'db_table': 'crocodile_categories',
                        'managed': False,
                        'ordering': ['order', 'name'],
                    },
                ),
            ],
            database_operations=[],
        ),
    ]
