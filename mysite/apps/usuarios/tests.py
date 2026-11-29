from django.test import TestCase

from django.urls import reverse

from apps.turmas.models import MembroDeTurma, Turma
from apps.usuarios.models import Usuario


class PerfilTurmasTests(TestCase):
    def test_perfil_exibe_papel_do_usuario_em_cada_turma(self):
        usuario = Usuario.objects.create_user(
            email='estudante@teste.com',
            password='Senha@123',
            nome_completo='Estudante',
        )
        turma_admin = Turma.objects.create(nome='Turma administrada')
        turma_membro = Turma.objects.create(nome='Turma como membro')
        MembroDeTurma.objects.create(
            usuario=usuario,
            turma=turma_admin,
            eh_admin=True,
            numero_paleta=1,
        )
        MembroDeTurma.objects.create(
            usuario=usuario,
            turma=turma_membro,
            eh_admin=False,
            numero_paleta=2,
        )
        self.client.force_login(usuario)

        response = self.client.get(reverse('perfil'))

        self.assertContains(response, 'Turma administrada')
        self.assertContains(response, 'Turma como membro')
        self.assertContains(response, 'Administrador da turma')
        self.assertContains(response, 'Membro (não administrador)')
        self.assertContains(response, reverse('turma', args=[turma_admin.id]))
        self.assertContains(response, reverse('turma', args=[turma_membro.id]))
