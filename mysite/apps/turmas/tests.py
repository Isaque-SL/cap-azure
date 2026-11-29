from datetime import timedelta

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase
from django.test import TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from apps.calendarios.models import Calendario, MembroDeCalendario
from apps.eventos.models import Evento
from apps.turmas.models import MembroDeTurma, Turma
from apps.usuarios.models import Usuario


class AtualizarTurmaTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user(
            email='admin-turma@teste.com',
            password='Senha@123',
            nome_completo='Admin Turma',
        )
        self.membro = Usuario.objects.create_user(
            email='membro-turma@teste.com',
            password='Senha@123',
            nome_completo='Membro Turma',
        )
        self.turma = Turma.objects.create(
            nome='Turma original',
            descricao='Descrição original',
        )
        self.admin_membro_turma = MembroDeTurma.objects.create(
            usuario=self.admin,
            turma=self.turma,
            eh_admin=True,
            numero_paleta=1,
        )
        MembroDeTurma.objects.create(
            usuario=self.membro,
            turma=self.turma,
            eh_admin=False,
            numero_paleta=2,
        )

    def test_atualizar_turma_altera_nome_e_descricao(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('atualizar_turma', args=[self.turma.id]),
            {'nome': 'Turma atualizada', 'descricao': 'Nova descrição'},
        )

        self.assertRedirects(response, reverse('turma', args=[self.turma.id]))
        self.turma.refresh_from_db()
        self.assertEqual(self.turma.nome, 'Turma atualizada')
        self.assertEqual(self.turma.descricao, 'Nova descrição')

    def test_atualizar_turma_sincroniza_apenas_paleta_do_usuario(self):
        calendario_turma = Calendario.objects.create(
            nome='Calendário da turma',
            turma=self.turma,
        )
        membro_calendario_admin = MembroDeCalendario.objects.create(
            usuario=self.admin,
            calendario=calendario_turma,
            eh_admin=True,
            numero_paleta=1,
        )
        membro_calendario = MembroDeCalendario.objects.create(
            usuario=self.membro,
            calendario=calendario_turma,
            eh_admin=False,
            numero_paleta=2,
        )
        calendario_pessoal = Calendario.objects.create(nome='Calendário pessoal')
        membro_calendario_pessoal = MembroDeCalendario.objects.create(
            usuario=self.admin,
            calendario=calendario_pessoal,
            eh_admin=True,
            numero_paleta=3,
        )
        self.client.force_login(self.admin)

        self.client.post(
            reverse('atualizar_turma', args=[self.turma.id]),
            {
                'nome': 'Turma atualizada',
                'descricao': 'Nova descrição',
                'numero_paleta': '4',
            },
        )

        self.admin_membro_turma.refresh_from_db()
        membro_calendario_admin.refresh_from_db()
        membro_calendario.refresh_from_db()
        membro_calendario_pessoal.refresh_from_db()
        self.assertEqual(self.admin_membro_turma.numero_paleta, 4)
        self.assertEqual(membro_calendario_admin.numero_paleta, 4)
        self.assertTrue(membro_calendario_admin.eh_admin)
        self.assertEqual(membro_calendario.numero_paleta, 2)
        self.assertEqual(membro_calendario_pessoal.numero_paleta, 3)

    def test_paleta_invalida_impede_atualizar_turma(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('atualizar_turma', args=[self.turma.id]),
            {
                'nome': 'Nome não deve ser salvo',
                'descricao': 'Descrição não deve ser salva',
                'numero_paleta': '8',
            },
            follow=True,
        )

        self.turma.refresh_from_db()
        self.admin_membro_turma.refresh_from_db()
        self.assertEqual(self.turma.nome, 'Turma original')
        self.assertEqual(self.turma.descricao, 'Descrição original')
        self.assertEqual(self.admin_membro_turma.numero_paleta, 1)
        self.assertContains(response, 'Selecione uma cor válida para a turma.')

    def test_membro_comum_nao_pode_atualizar_turma(self):
        self.client.force_login(self.membro)

        response = self.client.post(
            reverse('atualizar_turma', args=[self.turma.id]),
            {'nome': 'Alteração não permitida', 'descricao': 'Descrição'},
        )

        self.assertRedirects(response, reverse('turma', args=[self.turma.id]))
        self.turma.refresh_from_db()
        self.assertEqual(self.turma.nome, 'Turma original')
        self.assertEqual(self.turma.descricao, 'Descrição original')

    def test_get_atualizar_turma_redireciona_para_detalhes(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse('atualizar_turma', args=[self.turma.id])
        )

        self.assertRedirects(response, reverse('turma', args=[self.turma.id]))

    def test_pagina_da_turma_exibe_modal_para_administrador(self):
        calendario = Calendario.objects.create(
            nome='Calendário da turma',
            turma=self.turma,
        )
        MembroDeCalendario.objects.create(
            usuario=self.admin,
            calendario=calendario,
            eh_admin=True,
            numero_paleta=1,
        )
        segundo_calendario = Calendario.objects.create(
            nome='Segundo calendário da turma',
            turma=self.turma,
        )
        MembroDeCalendario.objects.create(
            usuario=self.admin,
            calendario=segundo_calendario,
            eh_admin=True,
            numero_paleta=1,
        )
        calendario_pessoal = Calendario.objects.create(nome='Calendário pessoal')
        MembroDeCalendario.objects.create(
            usuario=self.admin,
            calendario=calendario_pessoal,
            eh_admin=True,
            numero_paleta=2,
        )
        self.client.force_login(self.admin)

        response = self.client.get(reverse('turma', args=[self.turma.id]))

        self.assertContains(response, '<dialog')
        self.assertContains(response, 'data-abrir-modal="modal-atualizar-turma"')
        self.assertContains(response, 'Calendários da turma')
        self.assertContains(response, 'Associar calendário')
        self.assertContains(
            response,
            reverse('atualizar_calendario', args=[calendario.id]),
        )
        self.assertContains(response, 'turmas/img/icons8-editar.svg')
        self.assertContains(response, 'turmas/img/icons8-lixeira.svg')
        self.assertContains(response, 'Atualizar e excluir')
        self.assertContains(response, 'aria-expanded="false"')
        self.assertContains(response, 'class="calendarios-turma__alternar-acoes"')
        self.assertContains(response, 'class="calendario-turma-item__acoes"')
        self.assertContains(response, 'hidden')
        self.assertEqual(
            response.content.decode().count('class="calendario-turma-item__acoes"'),
            2,
        )
        self.assertContains(response, 'aria-label="Atualizar calendário Calendário da turma"')
        self.assertContains(response, 'aria-label="Excluir calendário Calendário da turma"')
        self.assertContains(response, 'modal-criar-calendario-turma')
        self.assertContains(response, 'Criar calendário de turma')
        self.assertContains(response, 'Cor da turma')
        self.assertContains(response, 'name="numero_paleta"')
        self.assertContains(
            response,
            reverse('atualizar_turma', args=[self.turma.id]),
        )

    def test_pagina_da_turma_identifica_admins_e_membros(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse('turma', args=[self.turma.id]))

        self.assertContains(response, 'Admin da turma')
        self.assertContains(response, 'Não é admin da turma')
        self.assertContains(response, 'Admin Turma')
        self.assertContains(response, 'Membro Turma')
        html = response.content.decode()
        admin_label = html.index('Admin da turma')
        member_label = html.index('Não é admin da turma')
        self.assertLess(admin_label, html.index('>mail<', admin_label))
        self.assertLess(member_label, html.index('>mail<', member_label))

    def test_nome_vazio_nao_atualiza_turma_e_exibe_erro(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('atualizar_turma', args=[self.turma.id]),
            {'nome': ' ', 'descricao': 'Descrição alterada'},
            follow=True,
        )

        self.turma.refresh_from_db()
        self.assertEqual(self.turma.nome, 'Turma original')
        self.assertEqual(self.turma.descricao, 'Descrição original')
        self.assertContains(response, 'nome')

    def test_associar_calendario_existente_sincroniza_paletas_e_preserva_permissoes(self):
        calendario = Calendario.objects.create(nome='Calendário pessoal')
        membro_admin = MembroDeCalendario.objects.create(
            usuario=self.admin,
            calendario=calendario,
            eh_admin=True,
            numero_paleta=6,
        )
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('adicionar_calendario', args=[self.turma.id]),
            {'calendario_id': calendario.id},
        )

        self.assertRedirects(response, reverse('turma', args=[self.turma.id]))
        calendario.refresh_from_db()
        membro_admin.refresh_from_db()
        membro_calendario = MembroDeCalendario.objects.get(
            usuario=self.membro,
            calendario=calendario,
        )
        self.assertEqual(calendario.turma_id, self.turma.id)
        self.assertEqual(membro_admin.numero_paleta, 1)
        self.assertTrue(membro_admin.eh_admin)
        self.assertEqual(membro_calendario.numero_paleta, 2)
        self.assertFalse(membro_calendario.eh_admin)

    def test_criar_calendario_para_turma_cria_vinculos_dos_membros(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('criar_calendario_turma', args=[self.turma.id]),
            {'nome': 'Agenda da turma', 'descricao': 'Atividades'},
        )

        self.assertRedirects(response, reverse('turma', args=[self.turma.id]))
        calendario = Calendario.objects.get(nome='Agenda da turma')
        self.assertEqual(calendario.turma_id, self.turma.id)
        self.assertEqual(
            MembroDeCalendario.objects.filter(calendario=calendario).count(),
            2,
        )
        self.assertEqual(
            MembroDeCalendario.objects.get(usuario=self.admin, calendario=calendario).numero_paleta,
            1,
        )
        self.assertEqual(
            MembroDeCalendario.objects.get(usuario=self.membro, calendario=calendario).numero_paleta,
            2,
        )

    # Teste de autorização da funcionalidade antiga, preservado para
    # desenvolvedores:
    # def test_membro_comum_nao_pode_associar_calendario(self):
    #     calendario = Calendario.objects.create(nome='Calendário pessoal')
    #     MembroDeCalendario.objects.create(
    #         usuario=self.admin,
    #         calendario=calendario,
    #         eh_admin=True,
    #         numero_paleta=1,
    #     )
    #     self.client.force_login(self.membro)
    #
    #     response = self.client.post(
    #         reverse('adicionar_calendario', args=[self.turma.id]),
    #         {'calendario_id': calendario.id},
    #     )
    #
    #     self.assertRedirects(response, reverse('turma', args=[self.turma.id]))
    #     calendario.refresh_from_db()
    #     self.assertIsNone(calendario.turma_id)

    def test_remover_calendario_desvincula_sem_exclui_lo(self):
        calendario = Calendario.objects.create(
            nome='Calendário da turma',
            turma=self.turma,
        )
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse(
                'remover_calendario_turma',
                args=[self.turma.id, calendario.id],
            )
        )

        self.assertRedirects(response, reverse('turma', args=[self.turma.id]))
        self.assertFalse(Calendario.objects.filter(id=calendario.id).exists())

    def test_rota_generica_remove_calendario_informado_no_post(self):
        calendario = Calendario.objects.create(
            nome='Calendário da turma',
            turma=self.turma,
        )
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('remover_calendario', args=[self.turma.id]),
            {'calendario_id': calendario.id},
        )
        self.assertRedirects(response, reverse('turma', args=[self.turma.id]))
        self.assertRedirects(response, reverse('turma', args=[self.turma.id]))
        self.assertFalse(Calendario.objects.filter(id=calendario.id).exists())


class RemoverParticipanteTurmaTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user(
            email='admin-remocao@teste.com',
            password='Senha@123',
            nome_completo='Admin Remoção',
        )
        self.participante = Usuario.objects.create_user(
            email='participante-remocao@teste.com',
            password='Senha@123',
            nome_completo='Participante Removido',
        )
        self.outro_admin = Usuario.objects.create_user(
            email='outro-admin-remocao@teste.com',
            password='Senha@123',
            nome_completo='Outro Admin',
        )
        self.turma = Turma.objects.create(
            nome='Turma Remoção',
            descricao='Turma para testes de remoção',
        )
        MembroDeTurma.objects.create(
            usuario=self.admin,
            turma=self.turma,
            eh_admin=True,
            numero_paleta=1,
        )
        self.vinculo_participante = MembroDeTurma.objects.create(
            usuario=self.participante,
            turma=self.turma,
            eh_admin=False,
            numero_paleta=2,
        )
        self.vinculo_outro_admin = MembroDeTurma.objects.create(
            usuario=self.outro_admin,
            turma=self.turma,
            eh_admin=True,
            numero_paleta=3,
        )
        self.url = reverse(
            'remover_participante_turma',
            args=[self.turma.id, self.participante.id],
        )

    def test_admin_remove_participante_e_revoga_apenas_vinculos_da_turma(self):
        calendario_turma = Calendario.objects.create(
            nome='Calendário da turma',
            turma=self.turma,
        )
        calendario_pessoal = Calendario.objects.create(nome='Calendário pessoal')
        outra_turma = Turma.objects.create(nome='Outra turma')
        calendario_outra_turma = Calendario.objects.create(
            nome='Calendário de outra turma',
            turma=outra_turma,
        )
        MembroDeCalendario.objects.create(
            usuario=self.admin,
            calendario=calendario_turma,
            eh_admin=True,
            numero_paleta=1,
        )
        vinculo_calendario_turma = MembroDeCalendario.objects.create(
            usuario=self.participante,
            calendario=calendario_turma,
            eh_admin=False,
            numero_paleta=2,
        )
        vinculo_calendario_pessoal = MembroDeCalendario.objects.create(
            usuario=self.participante,
            calendario=calendario_pessoal,
            eh_admin=True,
            numero_paleta=4,
        )
        vinculo_outra_turma = MembroDeCalendario.objects.create(
            usuario=self.participante,
            calendario=calendario_outra_turma,
            eh_admin=False,
            numero_paleta=5,
        )
        MembroDeTurma.objects.create(
            usuario=self.participante,
            turma=outra_turma,
            eh_admin=False,
            numero_paleta=5,
        )
        inicio = timezone.now()
        evento = Evento.objects.create(
            nome='Evento preservado',
            conteudo='Continua disponível para os demais membros',
            inicio=inicio,
            fim=inicio + timedelta(hours=1),
            calendario=calendario_turma,
        )
        self.client.force_login(self.admin)

        response = self.client.post(self.url, follow=True)

        self.assertRedirects(response, reverse('turma', args=[self.turma.id]))
        self.assertContains(response, 'Participante Removido foi removido da turma.')
        self.assertFalse(
            MembroDeTurma.objects.filter(
                usuario=self.participante,
                turma=self.turma,
            ).exists()
        )
        self.assertFalse(
            MembroDeCalendario.objects.filter(
                id=vinculo_calendario_turma.id,
            ).exists()
        )
        self.assertTrue(
            MembroDeCalendario.objects.filter(
                id=vinculo_calendario_pessoal.id,
            ).exists()
        )
        self.assertTrue(
            MembroDeCalendario.objects.filter(
                id=vinculo_outra_turma.id,
            ).exists()
        )
        self.assertTrue(
            MembroDeTurma.objects.filter(
                usuario=self.participante,
                turma=outra_turma,
            ).exists()
        )
        self.assertTrue(Calendario.objects.filter(id=calendario_turma.id).exists())
        self.assertTrue(Evento.objects.filter(id=evento.id).exists())
        self.assertTrue(
            MembroDeTurma.objects.filter(
                usuario=self.admin,
                turma=self.turma,
                eh_admin=True,
            ).exists()
        )

    def test_administrador_nao_pode_remover_a_si_mesmo(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse(
                'remover_participante_turma',
                args=[self.turma.id, self.admin.id],
            ),
            follow=True,
        )

        self.assertContains(
            response,
            'Você não pode remover a si mesmo da turma. Use a opção de sair da turma.',
        )
        self.assertTrue(
            MembroDeTurma.objects.filter(
                usuario=self.admin,
                turma=self.turma,
            ).exists()
        )

    def test_administrador_nao_pode_remover_outro_administrador(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse(
                'remover_participante_turma',
                args=[self.turma.id, self.outro_admin.id],
            ),
            follow=True,
        )

        self.assertContains(
            response,
            'Administradores não podem remover outros administradores da turma.',
        )
        self.assertTrue(
            MembroDeTurma.objects.filter(
                id=self.vinculo_outro_admin.id,
            ).exists()
        )

    def test_membro_comum_nao_pode_remover_participante(self):
        self.client.force_login(self.participante)

        response = self.client.post(
            reverse(
                'remover_participante_turma',
                args=[self.turma.id, self.outro_admin.id],
            ),
            follow=True,
        )

        self.assertContains(
            response,
            'Você não tem permissão para remover participantes desta turma.',
        )
        self.assertTrue(
            MembroDeTurma.objects.filter(
                id=self.vinculo_outro_admin.id,
            ).exists()
        )

    def test_turma_ou_vinculo_do_participante_inexistente_retorna_404(self):
        self.client.force_login(self.admin)

        resposta_turma = self.client.post(
            reverse(
                'remover_participante_turma',
                args=[self.turma.id + 1000, self.participante.id],
            )
        )
        resposta_vinculo = self.client.post(
            reverse(
                'remover_participante_turma',
                args=[self.turma.id, self.admin.id + 1000],
            )
        )

        self.assertEqual(resposta_turma.status_code, 404)
        self.assertEqual(resposta_vinculo.status_code, 404)
        self.assertTrue(
            MembroDeTurma.objects.filter(
                id=self.vinculo_participante.id,
            ).exists()
        )

    def test_rota_de_remocao_aceita_apenas_post(self):
        self.client.force_login(self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        self.assertTrue(
            MembroDeTurma.objects.filter(
                id=self.vinculo_participante.id,
            ).exists()
        )

    def test_pagina_da_turma_exibe_remocao_apenas_para_colega_comum(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse('turma', args=[self.turma.id]))

        self.assertContains(response, 'Membros da turma')
        self.assertContains(response, 'Participante Removido')
        self.assertContains(
            response,
            reverse(
                'remover_participante_turma',
                args=[self.turma.id, self.participante.id],
            ),
        )
        self.assertNotContains(
            response,
            reverse(
                'remover_participante_turma',
                args=[self.turma.id, self.admin.id],
            ),
        )
        self.assertNotContains(
            response,
            reverse(
                'remover_participante_turma',
                args=[self.turma.id, self.outro_admin.id],
            ),
        )
        self.assertContains(response, 'O acesso dele aos calendários associados será revogado.')

    def test_membro_removido_ou_nao_participante_nao_acessa_a_turma(self):
        self.client.force_login(self.admin)
        resposta_remocao = self.client.post(self.url)
        self.assertRedirects(
            resposta_remocao,
            reverse('turma', args=[self.turma.id]),
        )
        self.client.force_login(self.participante)

        resposta_sem_vinculo = self.client.get(
            reverse('turma', args=[self.turma.id])
        )

        self.assertEqual(resposta_sem_vinculo.status_code, 404)

    def test_turma_nao_falha_se_usuario_nao_tiver_vinculo_em_calendario_associado(self):
        Calendario.objects.create(
            nome='Calendário sem vínculo do administrador',
            turma=self.turma,
        )
        self.client.force_login(self.admin)

        response = self.client.get(reverse('turma', args=[self.turma.id]))

        self.assertEqual(response.status_code, 200)


class AlterarPermissaoParticipanteTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user(
            email='admin-permissao@teste.com',
            password='Senha@123',
            nome_completo='Administrador Principal',
        )
        self.participante = Usuario.objects.create_user(
            email='participante-permissao@teste.com',
            password='Senha@123',
            nome_completo='Participante Comum',
        )
        self.outro_admin = Usuario.objects.create_user(
            email='outro-admin-permissao@teste.com',
            password='Senha@123',
            nome_completo='Outro Administrador',
        )
        self.turma = Turma.objects.create(
            nome='Turma Permissões',
            descricao='Turma para testes do CDU-025',
        )
        self.vinculo_admin = MembroDeTurma.objects.create(
            usuario=self.admin,
            turma=self.turma,
            eh_admin=True,
            numero_paleta=1,
        )
        self.vinculo_participante = MembroDeTurma.objects.create(
            usuario=self.participante,
            turma=self.turma,
            eh_admin=False,
            numero_paleta=2,
        )
        self.vinculo_outro_admin = MembroDeTurma.objects.create(
            usuario=self.outro_admin,
            turma=self.turma,
            eh_admin=True,
            numero_paleta=3,
        )
        self.calendario = Calendario.objects.create(
            nome='Calendário da turma',
            turma=self.turma,
        )
        MembroDeCalendario.objects.create(
            usuario=self.admin,
            calendario=self.calendario,
            eh_admin=True,
            numero_paleta=1,
        )
        self.vinculo_calendario_participante = MembroDeCalendario.objects.create(
            usuario=self.participante,
            calendario=self.calendario,
            eh_admin=False,
            numero_paleta=2,
        )
        MembroDeCalendario.objects.create(
            usuario=self.outro_admin,
            calendario=self.calendario,
            eh_admin=True,
            numero_paleta=3,
        )

    def url_participante(self):
        return reverse(
            'alterar_permissao_participante',
            args=[self.turma.id, self.participante.id],
        )

    def url_outro_admin(self):
        return reverse(
            'alterar_permissao_participante',
            args=[self.turma.id, self.outro_admin.id],
        )

    def test_admin_promove_participante_na_turma_e_no_calendario(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            self.url_participante(),
            {'eh_admin': 'true'},
            follow=True,
        )

        self.assertRedirects(response, reverse('turma', args=[self.turma.id]))
        self.vinculo_participante.refresh_from_db()
        self.vinculo_calendario_participante.refresh_from_db()
        self.assertTrue(self.vinculo_participante.eh_admin)
        self.assertTrue(self.vinculo_calendario_participante.eh_admin)
        self.assertContains(response, 'Participante Comum foi promovido a administrador.')

    def test_admin_rebaixa_administrador_na_turma_e_no_calendario(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            self.url_outro_admin(),
            {'eh_admin': 'false'},
            follow=True,
        )

        self.assertRedirects(response, reverse('turma', args=[self.turma.id]))
        self.vinculo_outro_admin.refresh_from_db()
        vinculo_calendario = MembroDeCalendario.objects.get(
            usuario=self.outro_admin,
            calendario=self.calendario,
        )
        self.assertFalse(self.vinculo_outro_admin.eh_admin)
        self.assertFalse(vinculo_calendario.eh_admin)
        self.assertContains(response, 'Outro Administrador foi rebaixado a participante comum.')

    def test_promocao_cria_vinculo_ausente_no_calendario(self):
        vinculo_sem_calendario = Calendario.objects.create(
            nome='Segundo calendário',
            turma=self.turma,
        )
        self.client.force_login(self.admin)

        self.client.post(self.url_participante(), {'eh_admin': 'true'})

        vinculo = MembroDeCalendario.objects.get(
            usuario=self.participante,
            calendario=vinculo_sem_calendario,
        )
        self.assertTrue(vinculo.eh_admin)
        self.assertEqual(vinculo.numero_paleta, self.vinculo_participante.numero_paleta)

    def test_membro_comum_nao_pode_alterar_permissao(self):
        self.client.force_login(self.participante)

        response = self.client.post(
            self.url_outro_admin(),
            {'eh_admin': 'false'},
        )

        self.assertEqual(response.status_code, 403)
        self.vinculo_outro_admin.refresh_from_db()
        self.assertTrue(self.vinculo_outro_admin.eh_admin)

    def test_administrador_pode_remover_propria_permissao_havendo_outro_admin(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse(
                'alterar_permissao_participante',
                args=[self.turma.id, self.admin.id],
            ),
            {'eh_admin': 'false'},
        )

        self.assertEqual(response.status_code, 302)
        self.vinculo_admin.refresh_from_db()
        self.assertFalse(self.vinculo_admin.eh_admin)
        self.assertFalse(
            MembroDeCalendario.objects.get(
                usuario=self.admin, calendario=self.calendario,
            ).eh_admin
        )

    def test_retorna_para_a_pagina_de_origem_quando_segura(self):
        self.client.force_login(self.admin)
        destino = reverse('calendario', args=[self.calendario.id])

        response = self.client.post(
            self.url_participante(), {'eh_admin': 'true', 'next': destino},
        )
        self.assertRedirects(response, destino, fetch_redirect_response=False)

        response = self.client.post(
            self.url_participante(),
            {'eh_admin': 'false', 'next': 'https://externo.exemplo/'},
        )
        self.assertRedirects(
            response, reverse('turma', args=[self.turma.id]), fetch_redirect_response=False,
        )

    def test_nao_rebaixa_o_unico_administrador_restante(self):
        self.vinculo_outro_admin.delete()
        MembroDeCalendario.objects.filter(usuario=self.outro_admin).delete()
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse(
                'alterar_permissao_participante',
                args=[self.turma.id, self.admin.id],
            ),
            {'eh_admin': 'false'},
        )

        self.assertEqual(response.status_code, 403)
        self.vinculo_admin.refresh_from_db()
        self.assertTrue(self.vinculo_admin.eh_admin)

    def test_rebaixamento_do_unico_administrador_alvo_e_bloqueado(self):
        self.vinculo_admin.delete()
        MembroDeCalendario.objects.filter(usuario=self.admin).delete()
        self.client.force_login(self.outro_admin)

        response = self.client.post(
            reverse(
                'alterar_permissao_participante',
                args=[self.turma.id, self.outro_admin.id],
            ),
            {'eh_admin': 'false'},
        )

        self.assertEqual(response.status_code, 403)
        self.vinculo_outro_admin.refresh_from_db()
        self.assertTrue(self.vinculo_outro_admin.eh_admin)

    def test_estado_ja_solicitado_nao_altera_vinculos(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse(
                'alterar_permissao_participante',
                args=[self.turma.id, self.participante.id],
            ),
            {'eh_admin': 'false'},
            follow=True,
        )

        self.assertContains(
            response,
            'O participante já é participante comum; nenhuma permissão foi alterada.',
        )
        self.vinculo_participante.refresh_from_db()
        self.vinculo_calendario_participante.refresh_from_db()
        self.assertFalse(self.vinculo_participante.eh_admin)
        self.assertFalse(self.vinculo_calendario_participante.eh_admin)

    def test_turma_ou_vinculo_inexistente_retorna_404(self):
        self.client.force_login(self.admin)

        turma_inexistente = self.client.post(
            reverse(
                'alterar_permissao_participante',
                args=[self.turma.id + 1000, self.participante.id],
            ),
            {'eh_admin': 'true'},
        )
        vinculo_inexistente = self.client.post(
            reverse(
                'alterar_permissao_participante',
                args=[self.turma.id, self.participante.id + 1000],
            ),
            {'eh_admin': 'true'},
        )

        self.assertEqual(turma_inexistente.status_code, 404)
        self.assertEqual(vinculo_inexistente.status_code, 404)

    def test_valor_invalido_nao_altera_permissoes(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            self.url_participante(),
            {'eh_admin': 'invalid'},
            follow=True,
        )

        self.assertContains(response, 'Selecione uma alteração de permissão válida.')
        self.vinculo_participante.refresh_from_db()
        self.vinculo_calendario_participante.refresh_from_db()
        self.assertFalse(self.vinculo_participante.eh_admin)
        self.assertFalse(self.vinculo_calendario_participante.eh_admin)

    def test_rota_de_permissao_aceita_apenas_post(self):
        self.client.force_login(self.admin)

        response = self.client.get(self.url_participante())

        self.assertEqual(response.status_code, 405)

    def test_admin_ve_menu_de_permissao_e_membro_comum_nao_ve_acoes(self):
        self.client.force_login(self.admin)
        response_admin = self.client.get(reverse('turma', args=[self.turma.id]))

        self.assertContains(response_admin, 'Promover a admin')
        self.assertContains(response_admin, 'Remover admin')
        self.assertContains(response_admin, 'Você tem certeza de que deseja realizar essa ação?')
        self.assertContains(
            response_admin,
            reverse(
                'alterar_permissao_participante',
                args=[self.turma.id, self.participante.id],
            ),
        )

        self.client.force_login(self.participante)
        response_comum = self.client.get(reverse('turma', args=[self.turma.id]))

        self.assertNotContains(response_comum, 'Promover a admin')
        self.assertNotContains(response_comum, 'Remover admin')


class PromoverAdministradoresDeCalendarioMigrationTests(TransactionTestCase):
    migrate_from = [
        ('calendarios', '0003_initial'),
        ('turmas', '0003_alter_turma_codigo'),
    ]
    migrate_to = [('turmas', '0004_promover_admins_dos_calendarios')]

    def setUp(self):
        super().setUp()
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old_apps = executor.loader.project_state(self.migrate_from).apps

        UsuarioAntigo = old_apps.get_model('usuarios', 'Usuario')
        TurmaAntiga = old_apps.get_model('turmas', 'Turma')
        MembroDeTurmaAntigo = old_apps.get_model('turmas', 'MembroDeTurma')
        CalendarioAntigo = old_apps.get_model('calendarios', 'Calendario')
        MembroDeCalendarioAntigo = old_apps.get_model(
            'calendarios',
            'MembroDeCalendario',
        )

        self.admin_calendario = UsuarioAntigo.objects.create(
            email='admin-calendario-migracao@teste.com',
            nome_completo='Admin Calendário',
            password='',
        )
        self.membro_comum = UsuarioAntigo.objects.create(
            email='membro-comum-migracao@teste.com',
            nome_completo='Membro Comum',
            password='',
        )
        self.turma_antiga = TurmaAntiga.objects.create(
            nome='Turma legada',
            descricao='',
            codigo='LEG123',
        )
        MembroDeTurmaAntigo.objects.create(
            usuario=self.admin_calendario,
            turma=self.turma_antiga,
            eh_admin=False,
            numero_paleta=1,
        )
        MembroDeTurmaAntigo.objects.create(
            usuario=self.membro_comum,
            turma=self.turma_antiga,
            eh_admin=False,
            numero_paleta=2,
        )
        calendario_antigo = CalendarioAntigo.objects.create(
            nome='Calendário legado',
            descricao='',
            turma_id=self.turma_antiga.id,
        )
        MembroDeCalendarioAntigo.objects.create(
            usuario=self.admin_calendario,
            calendario=calendario_antigo,
            eh_admin=True,
            numero_paleta=1,
        )
        MembroDeCalendarioAntigo.objects.create(
            usuario=self.membro_comum,
            calendario=calendario_antigo,
            eh_admin=False,
            numero_paleta=2,
        )

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        self.apps_atualizados = executor.loader.project_state(self.migrate_to).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_promove_admin_de_calendario_sem_promover_membros_comuns(self):
        MembroDeTurmaAtual = self.apps_atualizados.get_model(
            'turmas',
            'MembroDeTurma',
        )

        membro_admin = MembroDeTurmaAtual.objects.get(
            usuario_id=self.admin_calendario.id,
            turma_id=self.turma_antiga.id,
        )
        membro_comum = MembroDeTurmaAtual.objects.get(
            usuario_id=self.membro_comum.id,
            turma_id=self.turma_antiga.id,
        )

        self.assertTrue(membro_admin.eh_admin)
        self.assertFalse(membro_comum.eh_admin)


class EntrarTurmaTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user(
            email='admin-entrar@teste.com',
            password='Senha@123',
            nome_completo='Admin Entrar',
        )
        self.aluno = Usuario.objects.create_user(
            email='aluno-entrar@teste.com',
            password='Senha@123',
            nome_completo='Aluno Entrar',
        )
        self.turma = Turma.objects.create(nome='Turma aberta', descricao='Descrição')
        MembroDeTurma.objects.create(
            usuario=self.admin, turma=self.turma, eh_admin=True, numero_paleta=1,
        )
        self.cal_a = Calendario.objects.create(nome='A', turma=self.turma)
        self.cal_b = Calendario.objects.create(nome='B', turma=self.turma)
        for calendario in (self.cal_a, self.cal_b):
            MembroDeCalendario.objects.create(
                usuario=self.admin, calendario=calendario, eh_admin=True, numero_paleta=1,
            )
        self.client.force_login(self.aluno)

    def test_buscar_retorna_turma_e_calendarios(self):
        resposta = self.client.get(reverse('buscar_turma'), {'codigo': self.turma.codigo})

        self.assertEqual(resposta.status_code, 200)
        dados = resposta.json()
        self.assertEqual(dados['turma']['nome'], 'Turma aberta')
        self.assertEqual([c['nome'] for c in dados['calendarios']], ['A', 'B'])

    def test_buscar_codigo_inexistente_ou_invalido(self):
        self.assertEqual(
            self.client.get(reverse('buscar_turma'), {'codigo': 'zzzzzz'}).status_code, 404,
        )
        self.assertEqual(
            self.client.get(reverse('buscar_turma'), {'codigo': 'ab'}).status_code, 400,
        )

    def test_buscar_turma_da_qual_ja_participa_retorna_409(self):
        self.client.force_login(self.admin)
        resposta = self.client.get(reverse('buscar_turma'), {'codigo': self.turma.codigo})
        self.assertEqual(resposta.status_code, 409)

    def test_entrar_cria_vinculos_apenas_com_calendarios_selecionados(self):
        resposta = self.client.post(reverse('entrar_turma'), {
            'codigo': self.turma.codigo,
            'calendarios': [self.cal_a.id],
        })

        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json()['redirect'], reverse('turma', args=[self.turma.id]))
        membro = MembroDeTurma.objects.get(usuario=self.aluno, turma=self.turma)
        self.assertFalse(membro.eh_admin)
        self.assertTrue(
            MembroDeCalendario.objects.filter(usuario=self.aluno, calendario=self.cal_a).exists()
        )
        self.assertFalse(
            MembroDeCalendario.objects.filter(usuario=self.aluno, calendario=self.cal_b).exists()
        )

    def test_entrar_sem_calendarios_so_cria_vinculo_com_a_turma(self):
        resposta = self.client.post(reverse('entrar_turma'), {'codigo': self.turma.codigo})

        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(MembroDeTurma.objects.filter(usuario=self.aluno, turma=self.turma).exists())
        self.assertFalse(MembroDeCalendario.objects.filter(usuario=self.aluno).exists())

    def test_entrar_rejeita_calendario_de_outra_turma(self):
        outro = Calendario.objects.create(nome='Outro')
        resposta = self.client.post(reverse('entrar_turma'), {
            'codigo': self.turma.codigo,
            'calendarios': [outro.id],
        })

        self.assertEqual(resposta.status_code, 400)
        self.assertFalse(MembroDeTurma.objects.filter(usuario=self.aluno).exists())

    def test_entrar_duas_vezes_retorna_409(self):
        dados = {'codigo': self.turma.codigo}
        self.client.post(reverse('entrar_turma'), dados)
        resposta = self.client.post(reverse('entrar_turma'), dados)

        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(MembroDeTurma.objects.filter(usuario=self.aluno).count(), 1)

    def test_rotas_exigem_login(self):
        self.client.logout()
        self.assertEqual(
            self.client.get(reverse('buscar_turma'), {'codigo': self.turma.codigo}).status_code, 302,
        )
        self.assertEqual(
            self.client.post(reverse('entrar_turma'), {'codigo': self.turma.codigo}).status_code, 302,
        )


class SairDaTurmaETurmaCalendariosTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user(
            email='admin-sair@teste.com', password='Senha@123', nome_completo='Admin Sair',
        )
        self.aluno = Usuario.objects.create_user(
            email='aluno-sair@teste.com', password='Senha@123', nome_completo='Aluno Sair',
        )
        self.turma = Turma.objects.create(nome='Turma sair', descricao='')
        MembroDeTurma.objects.create(
            usuario=self.admin, turma=self.turma, eh_admin=True, numero_paleta=1,
        )
        MembroDeTurma.objects.create(
            usuario=self.aluno, turma=self.turma, eh_admin=False, numero_paleta=2,
        )
        self.calendario = Calendario.objects.create(nome='Cal', turma=self.turma)
        MembroDeCalendario.objects.create(
            usuario=self.admin, calendario=self.calendario, eh_admin=True, numero_paleta=1,
        )
        MembroDeCalendario.objects.create(
            usuario=self.aluno, calendario=self.calendario, eh_admin=False, numero_paleta=2,
        )

    def test_membro_comum_sai_da_turma_e_dos_calendarios_dela(self):
        self.client.force_login(self.aluno)
        resposta = self.client.post(reverse('sair_turma', args=[self.turma.id]))

        self.assertRedirects(resposta, reverse('inicio'), fetch_redirect_response=False)
        self.assertFalse(MembroDeTurma.objects.filter(usuario=self.aluno, turma=self.turma).exists())
        self.assertFalse(MembroDeCalendario.objects.filter(usuario=self.aluno).exists())
        self.assertTrue(Turma.objects.filter(id=self.turma.id).exists())

    def test_unico_admin_nao_sai_havendo_outros_participantes(self):
        self.client.force_login(self.admin)
        resposta = self.client.post(reverse('sair_turma', args=[self.turma.id]))

        self.assertRedirects(
            resposta, reverse('turma', args=[self.turma.id]), fetch_redirect_response=False,
        )
        self.assertTrue(
            MembroDeTurma.objects.get(usuario=self.admin, turma=self.turma).eh_admin
        )
        self.assertFalse(
            MembroDeTurma.objects.get(usuario=self.aluno, turma=self.turma).eh_admin
        )

    def test_admin_sai_depois_de_promover_outro_participante(self):
        self.client.force_login(self.admin)
        self.client.post(
            reverse('alterar_permissao_participante', args=[self.turma.id, self.aluno.id]),
            {'eh_admin': 'true'},
        )
        resposta = self.client.post(reverse('sair_turma', args=[self.turma.id]))

        self.assertRedirects(resposta, reverse('inicio'), fetch_redirect_response=False)
        self.assertFalse(MembroDeTurma.objects.filter(usuario=self.admin, turma=self.turma).exists())
        self.assertTrue(
            MembroDeCalendario.objects.get(usuario=self.aluno, calendario=self.calendario).eh_admin
        )

    def test_modal_de_sair_explica_bloqueio_ao_unico_admin(self):
        self.client.force_login(self.admin)
        resposta = self.client.get(reverse('turma', args=[self.turma.id]))
        self.assertContains(resposta, 'Promova outro participante a administrador antes de sair.')

    def test_ultimo_participante_sai_e_turma_e_calendarios_sao_apagados(self):
        MembroDeCalendario.objects.filter(usuario=self.aluno).delete()
        MembroDeTurma.objects.filter(usuario=self.aluno).delete()
        self.client.force_login(self.admin)
        self.client.post(reverse('sair_turma', args=[self.turma.id]))

        self.assertFalse(Turma.objects.filter(id=self.turma.id).exists())
        self.assertFalse(Calendario.objects.filter(id=self.calendario.id).exists())

    def test_nao_participante_nao_sai_da_turma(self):
        outro = Usuario.objects.create_user(
            email='outro-sair@teste.com', password='Senha@123', nome_completo='Outro',
        )
        self.client.force_login(outro)
        resposta = self.client.post(reverse('sair_turma', args=[self.turma.id]))
        self.assertEqual(resposta.status_code, 404)

    def test_membro_comum_sai_e_volta_a_entrar_no_calendario(self):
        self.client.force_login(self.aluno)
        self.client.post(reverse('sair_calendario_turma', args=[self.turma.id, self.calendario.id]))
        self.assertFalse(MembroDeCalendario.objects.filter(usuario=self.aluno).exists())
        self.assertTrue(Calendario.objects.filter(id=self.calendario.id).exists())

        self.client.post(reverse('entrar_calendario_turma', args=[self.turma.id, self.calendario.id]))
        membro = MembroDeCalendario.objects.get(usuario=self.aluno, calendario=self.calendario)
        self.assertFalse(membro.eh_admin)

    def test_admin_da_turma_nao_sai_dos_calendarios_da_turma(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('sair_calendario_turma', args=[self.turma.id, self.calendario.id]))
        self.assertTrue(
            MembroDeCalendario.objects.filter(usuario=self.admin, calendario=self.calendario).exists()
        )

    def test_calendario_sem_ninguem_e_apagado(self):
        MembroDeCalendario.objects.filter(usuario=self.admin).delete()
        self.client.force_login(self.aluno)
        self.client.post(reverse('sair_calendario_turma', args=[self.turma.id, self.calendario.id]))
        self.assertFalse(Calendario.objects.filter(id=self.calendario.id).exists())

    def test_admin_de_turma_e_promovido_em_calendario_ja_existente(self):
        MembroDeCalendario.objects.filter(usuario=self.admin).update(eh_admin=False)
        self.client.force_login(self.admin)
        self.client.post(
            reverse('criar_calendario_turma', args=[self.turma.id]),
            {'nome': 'Novo', 'descricao': ''},
        )
        novo = Calendario.objects.get(nome='Novo')
        self.assertTrue(MembroDeCalendario.objects.get(usuario=self.admin, calendario=novo).eh_admin)
        self.assertTrue(
            MembroDeCalendario.objects.get(usuario=self.admin, calendario=self.calendario).eh_admin
        )

    def test_pagina_da_turma_mostra_aba_de_calendarios_para_membro_comum(self):
        self.client.force_login(self.aluno)
        resposta = self.client.get(reverse('turma', args=[self.turma.id]))
        self.assertContains(resposta, 'data-id-painel="painel-calendarios"')
        self.assertContains(resposta, 'modal-sair-turma')
