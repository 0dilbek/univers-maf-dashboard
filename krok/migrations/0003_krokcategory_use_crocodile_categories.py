from django.db import migrations, models


CREATE_AND_SEED = """
CREATE TABLE IF NOT EXISTS crocodile_categories (
    id           BIGSERIAL PRIMARY KEY,
    slug         VARCHAR(64)  UNIQUE NOT NULL,
    display_name VARCHAR(128) NOT NULL,
    emoji        VARCHAR(8)   NOT NULL DEFAULT '📝',
    "order"      INTEGER      NOT NULL DEFAULT 0,
    is_active    BOOLEAN      NOT NULL DEFAULT TRUE,
    is_special   BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

INSERT INTO crocodile_categories (
    slug, display_name, emoji, "order", is_active, is_special, created_at
) VALUES
    ('oddiy',   'Oddiy so''zlar',    '📝', 1,  TRUE, FALSE, NOW()),
    ('kino',    'Kino va multfilm', '🎬', 2,  TRUE, FALSE, NOW()),
    ('tarixiy', 'Tarixiy shaxslar','🏛️', 3,  TRUE, FALSE, NOW()),
    ('musiqa',  'Musiqa',           '🎵', 4,  TRUE, FALSE, NOW()),
    ('aralash', 'Aralash (barcha)', '🎲', 99, TRUE, TRUE, NOW())
ON CONFLICT (slug) DO NOTHING;
"""


class Migration(migrations.Migration):

    dependencies = [
        ('krok', '0002_last_login_and_log'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.DeleteModel(name='KrokCategory'),
                migrations.CreateModel(
                    name='KrokCategory',
                    fields=[
                        ('id', models.BigAutoField(primary_key=True, serialize=False)),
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
            database_operations=[
                migrations.RunSQL(
                    sql=CREATE_AND_SEED,
                    reverse_sql=migrations.RunSQL.noop,
                ),
            ],
        ),
    ]
