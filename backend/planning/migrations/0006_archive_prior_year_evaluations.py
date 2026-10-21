from django.db import migrations


def archive_prior_year_evaluations(apps, schema_editor):
    Plan = apps.get_model('planning', 'AnnualPlan')
    for plan in Plan.objects.all().iterator():
        if plan.legacy_prior_year_evaluation:
            continue
        if not (plan.evaluation_achievements or plan.evaluation_causes or plan.next_year_decisions):
            continue
        plan.legacy_prior_year_evaluation = {
            'evaluation_year': plan.year - 1,
            'achievements': plan.evaluation_achievements,
            'causes': plan.evaluation_causes,
            'next_year_decisions': plan.next_year_decisions,
        }
        plan.evaluation_achievements = []
        plan.evaluation_causes = ''
        plan.next_year_decisions = ''
        plan.save(update_fields=[
            'legacy_prior_year_evaluation', 'evaluation_achievements',
            'evaluation_causes', 'next_year_decisions',
        ])


class Migration(migrations.Migration):
    dependencies = [('planning', '0005_annualplan_legacy_prior_year_evaluation')]

    operations = [migrations.RunPython(archive_prior_year_evaluations, migrations.RunPython.noop)]
