from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("dmd", "0020_remove_opprescribingmonthly_uq_opm_bnf_org_month_and_more"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.RemoveConstraint(
                    model_name="opprescribingmonthly",
                    name="uq_opm_bnf_org_month",
                ),
                migrations.RemoveIndex(
                    model_name="opprescribingmonthly",
                    name="idx_opm_month",
                ),
                migrations.RemoveIndex(
                    model_name="opprescribingmonthly",
                    name="idx_opm_org_month_desc",
                ),
            ],
        ),
    ]