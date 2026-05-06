"""Add 'cancelled' choice to Job.status (REQ-0061)."""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("quoting", "0004_quote"),
    ]

    operations = [
        migrations.AlterField(
            model_name="job",
            name="status",
            field=models.CharField(
                choices=[
                    ("pending", "pending"),
                    ("processing", "processing"),
                    ("done", "done"),
                    ("failed", "failed"),
                    ("cancelled", "cancelled"),
                ],
                default="pending",
                max_length=16,
            ),
        ),
    ]
