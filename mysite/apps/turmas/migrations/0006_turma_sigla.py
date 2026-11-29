from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('turmas', '0005_admins_de_turma_admins_dos_calendarios'),
    ]

    operations = [
        migrations.AddField(
            model_name='turma',
            name='sigla',
            field=models.CharField(blank=True, max_length=3),
        ),
    ]
