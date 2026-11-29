from datetime import datetime, timedelta

from django.test import TestCase
from django.urls import reverse

from apps.calendarios.models import Calendario, MembroDeCalendario
from apps.eventos.models import Evento
from apps.turmas.models import MembroDeTurma, Turma
from apps.usuarios.models import Usuario


class CalendarioViewTests(TestCase):
    def setUp(self):
        self.usuario = Usuario.objects.create_user(
            email='teste@teste.com',
            password='Senha@123',
            nome_completo='Usuário Teste',
        )
        self.calendario = Calendario.objects.create(
            nome='Calendário Teste',
            descricao='Descrição do calendário',
        )
        MembroDeCalendario.objects.create(
            usuario=self.usuario,
            calendario=self.calendario,
            eh_admin=True,
            numero_paleta=1,
        )

    def test_calendario_exibe_visualizacao_semanal(self):
        evento = Evento.objects.create(
            nome='Reunião do grupo',
            conteudo='Planejamento da semana',
            inicio=datetime(2026, 8, 12, 9, 0, 0),
            fim=datetime(2026, 8, 12, 10, 30, 0),
            calendario=self.calendario,
        )

        self.client.force_login(self.usuario)
        sessao = self.client.session
        sessao['dia_em_foco'] = '2026-08-12'
        sessao.save()
        response = self.client.get(reverse('calendario', args=[self.calendario.id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'painel-eventos')
        self.assertContains(response, evento.nome)
        self.assertNotContains(response, 'remover_participante_turma')

    def test_criar_evento_redireciona_para_o_calendario(self):
        self.client.force_login(self.usuario)
        response = self.client.post(
            reverse('eventos:criar_evento'),
            {
                'titulo': 'Nova tarefa',
                'calendario': self.calendario.id,
                'data': '2026-08-12',
                'inicio': '09:00',
                'fim': '10:00',
                'descricao': 'Descrição da tarefa',
            },
        )

        evento = Evento.objects.get(calendario=self.calendario, nome='Nova tarefa')
        self.assertRedirects(
            response,
            f"{reverse('inicio')}?destacar={evento.id}",
            fetch_redirect_response=False,
        )


class AtualizarCalendarioTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user(
            email='admin@teste.com',
            password='Senha@123',
            nome_completo='Administrador Teste',
        )
        self.membro_comum = Usuario.objects.create_user(
            email='membro@teste.com',
            password='Senha@123',
            nome_completo='Membro Teste',
        )
        self.sem_vinculo = Usuario.objects.create_user(
            email='externo@teste.com',
            password='Senha@123',
            nome_completo='Usuário Externo',
        )
        self.calendario = Calendario.objects.create(
            nome='Calendário Original',
            descricao='Descrição original',
        )
        MembroDeCalendario.objects.create(
            usuario=self.admin,
            calendario=self.calendario,
            eh_admin=True,
            numero_paleta=1,
        )
        MembroDeCalendario.objects.create(
            usuario=self.membro_comum,
            calendario=self.calendario,
            eh_admin=False,
            numero_paleta=2,
        )
        self.url = reverse('atualizar_calendario', args=[self.calendario.id])

    def test_get_exibe_formulario_com_dados_atuais_e_cancelamento(self):
        self.client.force_login(self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Calendário Original')
        self.assertContains(response, 'Descrição original')
        self.assertContains(response, reverse('calendario', args=[self.calendario.id]))
        self.assertContains(response, 'csrfmiddlewaretoken')

    def test_post_valido_atualiza_e_redireciona_com_confirmacao(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            self.url,
            {'nome': 'Calendário atualizado', 'descricao': 'Nova descrição'},
            follow=True,
        )

        self.assertRedirects(
            response,
            reverse('calendario', args=[self.calendario.id]),
        )
        self.calendario.refresh_from_db()
        self.assertEqual(self.calendario.nome, 'Calendário atualizado')
        self.assertEqual(self.calendario.descricao, 'Nova descrição')
        self.assertContains(response, 'Calendário atualizado com sucesso.')

    def test_post_invalido_preserva_valores_e_nao_atualiza_modelo(self):
        self.client.force_login(self.admin)
        nome_invalido = 'N' * 101
        descricao_invalida = 'D' * 501

        response = self.client.post(
            self.url,
            {'nome': nome_invalido, 'descricao': descricao_invalida},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, nome_invalido)
        self.assertContains(response, descricao_invalida)
        self.calendario.refresh_from_db()
        self.assertEqual(self.calendario.nome, 'Calendário Original')
        self.assertEqual(self.calendario.descricao, 'Descrição original')

    def test_nome_obrigatorio_nao_pode_ser_enviado_vazio(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            self.url,
            {'nome': '', 'descricao': 'Nova descrição'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Este campo é obrigatório.')
        self.calendario.refresh_from_db()
        self.assertEqual(self.calendario.nome, 'Calendário Original')

    def test_post_sem_dados_e_rejeitado_com_erros(self):
        self.client.force_login(self.admin)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Este campo é obrigatório.')
        self.calendario.refresh_from_db()
        self.assertEqual(self.calendario.nome, 'Calendário Original')

    def test_nao_admin_e_usuario_sem_vinculo_recebem_403_sem_alteracao(self):
        for usuario in (self.membro_comum, self.sem_vinculo):
            with self.subTest(usuario=usuario.email):
                self.client.force_login(usuario)
                resposta_get = self.client.get(self.url)
                self.assertEqual(resposta_get.status_code, 403)

                resposta_post = self.client.post(
                    self.url,
                    {'nome': 'Alteração indevida', 'descricao': 'Sem autorização'},
                )

                self.assertEqual(resposta_post.status_code, 403)
                self.assertContains(
                    resposta_post,
                    'Somente administradores podem atualizar este calendário.',
                    status_code=403,
                )
                self.calendario.refresh_from_db()
                self.assertEqual(self.calendario.nome, 'Calendário Original')

    def test_admin_da_turma_pode_atualizar_calendario_associado(self):
        turma = Turma.objects.create(nome='Turma teste')
        MembroDeTurma.objects.create(
            usuario=self.sem_vinculo,
            turma=turma,
            eh_admin=True,
            numero_paleta=4,
        )
        MembroDeCalendario.objects.create(
            usuario=self.sem_vinculo,
            calendario=self.calendario,
            eh_admin=False,
            numero_paleta=4,
        )
        self.calendario.turma = turma
        self.calendario.save(update_fields=['turma'])
        self.client.force_login(self.sem_vinculo)

        response = self.client.post(
            self.url,
            {'nome': 'Calendário da turma atualizado', 'descricao': 'Descrição nova'},
        )

        self.assertRedirects(
            response,
            reverse('calendario', args=[self.calendario.id]),
        )
        self.calendario.refresh_from_db()
        self.assertEqual(self.calendario.nome, 'Calendário da turma atualizado')


class DeletarCalendarioTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user(
            email='admin-del@teste.com', password='Senha@123', nome_completo='Admin Del',
        )
        self.comum = Usuario.objects.create_user(
            email='comum-del@teste.com', password='Senha@123', nome_completo='Comum Del',
        )
        self.calendario = Calendario.objects.create(nome='Para apagar')
        MembroDeCalendario.objects.create(
            usuario=self.admin, calendario=self.calendario, eh_admin=True, numero_paleta=1,
        )
        MembroDeCalendario.objects.create(
            usuario=self.comum, calendario=self.calendario, eh_admin=False, numero_paleta=2,
        )

    def test_deletar_exige_post(self):
        self.client.force_login(self.admin)
        resposta = self.client.get(reverse('deletar_calendario', args=[self.calendario.id]))
        self.assertEqual(resposta.status_code, 405)
        self.assertTrue(Calendario.objects.filter(id=self.calendario.id).exists())

    def test_admin_deleta_calendario_solto(self):
        self.client.force_login(self.admin)
        resposta = self.client.post(reverse('deletar_calendario', args=[self.calendario.id]))
        self.assertRedirects(resposta, reverse('inicio'), fetch_redirect_response=False)
        self.assertFalse(Calendario.objects.filter(id=self.calendario.id).exists())

    def test_membro_comum_nao_deleta(self):
        self.client.force_login(self.comum)
        resposta = self.client.post(reverse('deletar_calendario', args=[self.calendario.id]))
        self.assertEqual(resposta.status_code, 403)
        self.assertTrue(Calendario.objects.filter(id=self.calendario.id).exists())

    def test_pagina_do_calendario_solto_oferece_sair(self):
        self.client.force_login(self.admin)
        resposta = self.client.get(reverse('calendario', args=[self.calendario.id]))
        self.assertContains(resposta, 'Sair do calendário')


class AlterarPermissaoMembroCalendarioTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user(
            email='adm-perm-cal@teste.com', password='Senha@123', nome_completo='Admin Cal',
        )
        self.comum = Usuario.objects.create_user(
            email='comum-perm-cal@teste.com', password='Senha@123', nome_completo='Comum Cal',
        )
        self.calendario = Calendario.objects.create(nome='Solto')
        self.vinculo_admin = MembroDeCalendario.objects.create(
            usuario=self.admin, calendario=self.calendario, eh_admin=True, numero_paleta=1,
        )
        self.vinculo_comum = MembroDeCalendario.objects.create(
            usuario=self.comum, calendario=self.calendario, eh_admin=False, numero_paleta=2,
        )

    def url(self, usuario):
        return reverse(
            'alterar_permissao_membro_calendario', args=[self.calendario.id, usuario.id],
        )

    def test_admin_promove_e_remove_admin_em_calendario_solto(self):
        self.client.force_login(self.admin)

        self.client.post(self.url(self.comum), {'eh_admin': 'true'})
        self.vinculo_comum.refresh_from_db()
        self.assertTrue(self.vinculo_comum.eh_admin)

        self.client.post(self.url(self.comum), {'eh_admin': 'false'})
        self.vinculo_comum.refresh_from_db()
        self.assertFalse(self.vinculo_comum.eh_admin)

    def test_ultimo_admin_nao_remove_a_propria_permissao(self):
        self.client.force_login(self.admin)
        resposta = self.client.post(self.url(self.admin), {'eh_admin': 'false'})

        self.assertEqual(resposta.status_code, 403)
        self.vinculo_admin.refresh_from_db()
        self.assertTrue(self.vinculo_admin.eh_admin)

    def test_membro_comum_nao_altera_permissao(self):
        self.client.force_login(self.comum)
        resposta = self.client.post(self.url(self.admin), {'eh_admin': 'false'})

        self.assertEqual(resposta.status_code, 403)
        self.vinculo_admin.refresh_from_db()
        self.assertTrue(self.vinculo_admin.eh_admin)

    def test_exige_post(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(self.url(self.comum)).status_code, 405)


class AlterarPermissaoCalendarioDeTurmaTests(TestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user(
            email='adm-perm-t@teste.com', password='Senha@123', nome_completo='Admin T',
        )
        self.comum = Usuario.objects.create_user(
            email='comum-perm-t@teste.com', password='Senha@123', nome_completo='Comum T',
        )
        self.turma = Turma.objects.create(nome='Turma P', descricao='')
        MembroDeTurma.objects.create(
            usuario=self.admin, turma=self.turma, eh_admin=True, numero_paleta=1,
        )
        MembroDeTurma.objects.create(
            usuario=self.comum, turma=self.turma, eh_admin=False, numero_paleta=2,
        )
        self.calendario = Calendario.objects.create(nome='Cal T', turma=self.turma)
        MembroDeCalendario.objects.create(
            usuario=self.admin, calendario=self.calendario, eh_admin=True, numero_paleta=1,
        )
        MembroDeCalendario.objects.create(
            usuario=self.comum, calendario=self.calendario, eh_admin=False, numero_paleta=2,
        )

    def test_promover_no_calendario_da_turma_promove_na_turma_toda(self):
        self.client.force_login(self.admin)
        destino = reverse('calendario', args=[self.calendario.id])
        resposta = self.client.post(
            reverse(
                'alterar_permissao_membro_calendario',
                args=[self.calendario.id, self.comum.id],
            ),
            {'eh_admin': 'true', 'next': destino},
        )

        self.assertRedirects(resposta, destino, fetch_redirect_response=False)
        self.assertTrue(
            MembroDeTurma.objects.get(usuario=self.comum, turma=self.turma).eh_admin
        )
        self.assertTrue(
            MembroDeCalendario.objects.get(usuario=self.comum, calendario=self.calendario).eh_admin
        )

    def test_painel_mostra_menu_apenas_para_admin(self):
        self.client.force_login(self.admin)
        resposta = self.client.get(reverse('calendario', args=[self.calendario.id]))
        self.assertContains(resposta, 'Promover a admin')

        self.client.force_login(self.comum)
        resposta = self.client.get(reverse('calendario', args=[self.calendario.id]))
        self.assertNotContains(resposta, 'Promover a admin')
