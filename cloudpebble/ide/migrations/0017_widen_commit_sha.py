from django.db import migrations, models


class Migration(migrations.Migration):
    """Repos using git's SHA-256 object format have 64-character commit ids.
    Plain varchar widens: Postgres changes only the catalog, no table rewrite."""

    dependencies = [
        ("ide", "0016_migrate_manifest_v2"),
    ]

    operations = [
        migrations.AlterField(
            model_name="project",
            name="github_last_commit",
            field=models.CharField(blank=True, max_length=64, null=True),
        ),
        migrations.AlterField(
            model_name="buildresult",
            name="commit_sha",
            field=models.CharField(blank=True, max_length=70, null=True),
        ),
    ]
