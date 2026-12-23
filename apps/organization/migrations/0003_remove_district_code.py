from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("organization", "0002_remove_policestation_code"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="district",
            name="code",
        ),
    ]
