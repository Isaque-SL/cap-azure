from django.test import TestCase

from apps.core.management.commands.populate import popular_turmas
from apps.turmas.models import MembroDeTurma
from apps.usuarios.models import Usuario


class PopularTurmasTests(TestCase):
    def test_promove_apenas_administradores_dos_calendarios_da_turma(self):
        administrador = Usuario.objects.create_user(
            email='admin-populate@teste.com',
            password='Senha@123',
            nome_completo='Líder Populado',
        )
        membro_comum = Usuario.objects.create_user(
            email='membro-populate@teste.com',
            password='Senha@123',
            nome_completo='André Participante',
        )

        popular_turmas([
            {
                'nome': 'Turma populada',
                'calendarios': [{'nome': 'Calendário populado'}],
            },
        ])

        turma = administrador.turmas.get(nome='Turma populada')
        membro_admin = MembroDeTurma.objects.get(
            usuario=administrador,
            turma=turma,
        )
        membro_comum_turma = MembroDeTurma.objects.get(
            usuario=membro_comum,
            turma=turma,
        )

        self.assertTrue(membro_admin.eh_admin)
        self.assertFalse(membro_comum_turma.eh_admin)
