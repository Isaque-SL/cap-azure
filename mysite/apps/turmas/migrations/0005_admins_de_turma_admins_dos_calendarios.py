from django.db import migrations


def garantir_admins_de_turma_nos_calendarios(apps, schema_editor):
    """Todo admin de turma passa a ser membro e admin de todos os calendários da turma."""
    Calendario = apps.get_model('calendarios', 'Calendario')
    MembroDeCalendario = apps.get_model('calendarios', 'MembroDeCalendario')
    MembroDeTurma = apps.get_model('turmas', 'MembroDeTurma')
    database = schema_editor.connection.alias

    administradores = MembroDeTurma.objects.using(database).filter(eh_admin=True)

    for admin in administradores.iterator():
        calendarios = Calendario.objects.using(database).filter(turma_id=admin.turma_id)

        for calendario in calendarios:
            membro, criado = MembroDeCalendario.objects.using(database).get_or_create(
                usuario_id=admin.usuario_id,
                calendario_id=calendario.id,
                defaults={
                    'eh_admin': True,
                    'numero_paleta': admin.numero_paleta,
                },
            )
            if not criado and not membro.eh_admin:
                membro.eh_admin = True
                membro.save(update_fields=['eh_admin'])


class Migration(migrations.Migration):

    dependencies = [
        ('calendarios', '0003_initial'),
        ('turmas', '0004_promover_admins_dos_calendarios'),
    ]

    operations = [
        migrations.RunPython(
            garantir_admins_de_turma_nos_calendarios,
            migrations.RunPython.noop,
        ),
    ]
