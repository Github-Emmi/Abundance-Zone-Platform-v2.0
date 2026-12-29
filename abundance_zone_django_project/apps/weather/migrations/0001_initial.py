from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="WeatherApiUsage",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("month", models.DateField(unique=True)),
                ("request_count", models.PositiveSmallIntegerField(default=0)),
            ],
            options={
                "ordering": ["-month"],
                "verbose_name": "Weather API usage",
                "verbose_name_plural": "Weather API usage",
            },
        ),
        migrations.CreateModel(
            name="WeatherSnapshot",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("cache_key", models.CharField(max_length=64, unique=True)),
                ("payload", models.JSONField(blank=True, default=dict)),
                ("fetched_at", models.DateTimeField(blank=True, null=True)),
                ("last_attempt_at", models.DateTimeField(blank=True, null=True)),
                ("retry_after", models.DateTimeField(blank=True, null=True)),
                ("refresh_lock_until", models.DateTimeField(blank=True, null=True)),
            ],
            options={"ordering": ["-fetched_at"]},
        ),
    ]