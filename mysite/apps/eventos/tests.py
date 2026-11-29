from datetime import datetime

from django.test import TestCase
from django.urls import reverse

from apps.calendarios.models import Calendario, MembroDeCalendario
from apps.eventos.models import Evento
from apps.usuarios.models import Usuario


class EventoViewTests(TestCase):
	def setUp(self):
		self.admin = Usuario.objects.create_user(
			email='admin@teste.com',
			password='Senha@123',
			nome_completo='Admin Teste',
		)
		self.membro = Usuario.objects.create_user(
			email='membro@teste.com',
			password='Senha@123',
			nome_completo='Membro Teste',
		)
		self.calendario = Calendario.objects.create(
			nome='Calendário Teste',
			descricao='Descrição do calendário',
		)
		MembroDeCalendario.objects.create(
			usuario=self.admin,
			calendario=self.calendario,
			eh_admin=True,
			numero_paleta=1,
		)
		MembroDeCalendario.objects.create(
			usuario=self.membro,
			calendario=self.calendario,
			eh_admin=False,
			numero_paleta=2,
		)
		self.evento = Evento.objects.create(
			nome='Reunião do grupo',
			conteudo='Planejamento da semana',
			inicio=datetime(2026, 8, 12, 9, 0, 0),
			fim=datetime(2026, 8, 12, 10, 30, 0),
			calendario=self.calendario,
		)

	def test_get_deletar_evento_redireciona_para_calendario(self):
		self.client.force_login(self.admin)

		response = self.client.get(
			reverse('eventos:deletar_evento', args=[self.evento.id])
		)

		self.assertRedirects(
			response,
			reverse('calendario', args=[self.calendario.id]),
		)

	def test_deletar_evento_remove_evento_e_redireciona(self):
		self.client.force_login(self.admin)

		response = self.client.post(
			reverse('eventos:deletar_evento', args=[self.evento.id])
		)

		self.assertRedirects(
			response,
			reverse('inicio'),
		)
		self.assertFalse(Evento.objects.filter(id=self.evento.id).exists())

	def test_membro_comum_nao_pode_deletar_evento(self):
		self.client.force_login(self.membro)

		response = self.client.post(
			reverse('eventos:deletar_evento', args=[self.evento.id])
		)

		self.assertRedirects(
			response,
			reverse('calendario', args=[self.calendario.id]),
		)
		self.assertTrue(Evento.objects.filter(id=self.evento.id).exists())

	def test_detalhes_evento_retorna_paleta_do_usuario_no_calendario(self):
		self.client.force_login(self.membro)

		response = self.client.get(
			reverse('eventos:detalhes_evento', args=[self.evento.id])
		)

		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.json()['paleta'], 2)

	def test_criar_evento_aceita_variantes_do_campo_calendario(self):
		self.client.force_login(self.admin)

		for nome_campo in ('id-calendario', 'id_calendario', 'calendario'):
			with self.subTest(nome_campo=nome_campo):
				response = self.client.post(
					reverse('eventos:criar_evento'),
					{
						nome_campo: self.calendario.id,
						'titulo': f'Evento {nome_campo}',
						'data': '2026-08-14',
						'inicio': '09:00',
						'fim': '10:00',
						'descricao': '',
					},
				)
				criado = Evento.objects.latest('id')
				self.assertRedirects(
					response,
					f"{reverse('inicio')}?destacar={criado.id}",
					fetch_redirect_response=False,
				)

		self.assertEqual(Evento.objects.filter(calendario=self.calendario).count(), 4)

	def test_criar_evento_volta_para_a_pagina_atual_quando_ela_exibe_o_calendario(self):
		self.client.force_login(self.admin)
		dados = {
			'calendario': self.calendario.id,
			'titulo': 'Aula',
			'data': '2026-08-14',
			'inicio': '09:00',
			'fim': '10:00',
		}

		for pagina in (reverse('inicio'), reverse('calendario', args=[self.calendario.id])):
			with self.subTest(pagina=pagina):
				response = self.client.post(
					reverse('eventos:criar_evento'), {**dados, 'next': pagina},
				)
				criado = Evento.objects.latest('id')
				self.assertRedirects(
					response,
					f'{pagina}?destacar={criado.id}',
					fetch_redirect_response=False,
				)

	def test_criar_evento_leva_ao_grade_eventos_quando_a_pagina_atual_nao_o_exibe(self):
		outro = Calendario.objects.create(nome='Outro')
		MembroDeCalendario.objects.create(
			usuario=self.admin, calendario=outro, eh_admin=True, numero_paleta=3,
		)
		self.client.force_login(self.admin)

		response = self.client.post(
			reverse('eventos:criar_evento'),
			{
				'calendario': self.calendario.id,
				'titulo': 'Aula',
				'data': '2026-08-14',
				'inicio': '09:00',
				'fim': '10:00',
				'next': reverse('calendario', args=[outro.id]),
			},
		)

		criado = Evento.objects.latest('id')
		self.assertRedirects(
			response,
			f"{reverse('inicio')}?destacar={criado.id}",
			fetch_redirect_response=False,
		)

	def test_criar_evento_em_calendario_oculto_reexibe_no_grade_eventos(self):
		outro = Calendario.objects.create(nome='Outro')
		MembroDeCalendario.objects.create(
			usuario=self.admin, calendario=outro, eh_admin=True, numero_paleta=3,
		)
		self.client.force_login(self.admin)
		sessao = self.client.session
		sessao['calendarios_ocultos'] = [self.calendario.id]
		sessao.save()

		self.client.post(
			reverse('eventos:criar_evento'),
			{
				'calendario': self.calendario.id,
				'titulo': 'Aula',
				'data': '2026-08-14',
				'inicio': '09:00',
				'fim': '10:00',
				'next': reverse('calendario', args=[outro.id]),
			},
		)

		self.assertNotIn(self.calendario.id, self.client.session['calendarios_ocultos'])

	def test_criar_evento_ignora_next_externo(self):
		self.client.force_login(self.admin)

		response = self.client.post(
			reverse('eventos:criar_evento'),
			{
				'calendario': self.calendario.id,
				'titulo': 'Aula',
				'data': '2026-08-14',
				'inicio': '09:00',
				'fim': '10:00',
				'next': 'https://externo.exemplo/',
			},
		)

		self.assertTrue(response.url.startswith(reverse('inicio')))

	def test_criar_evento_em_outra_semana_muda_a_semana_em_foco(self):
		self.client.force_login(self.admin)

		self.client.post(
			reverse('eventos:criar_evento'),
			{
				'calendario': self.calendario.id,
				'titulo': 'Prova',
				'data': '2031-03-12',
				'inicio': '09:00',
				'fim': '10:00',
				'next': reverse('inicio'),
			},
		)

		self.assertEqual(self.client.session['dia_em_foco'], '2031-03-12')

	def test_modal_de_criar_evento_tem_valores_padrao_e_descricao_vazia(self):
		self.client.force_login(self.admin)

		response = self.client.get(reverse('inicio'))

		self.assertContains(response, 'placeholder="Digite a descrição do evento (opcional)"></textarea>')
