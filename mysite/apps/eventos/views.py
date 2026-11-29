from datetime import date, datetime, timedelta
from urllib.parse import urlencode, urlparse

from django.core.exceptions import ValidationError
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import Resolver404, resolve, reverse
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_time
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from apps.calendarios.models import Calendario
from apps.calendarios.models import MembroDeCalendario
from apps.core.views.grade_eventos import get_dia_em_foco, set_dia_em_foco
from apps.eventos.models import Evento


def _buscar_evento_e_membro(request, id):
    """Retorna (evento, membro) ou 404 se o usuário não participa do calendário."""
    evento = get_object_or_404(
        Evento.objects.select_related('calendario'),
        id=id,
        calendario__usuarios=request.user,
    )
    membro = get_object_or_404(
        MembroDeCalendario,
        calendario=evento.calendario,
        usuario=request.user,
    )
    return evento, membro


def _pagina_exibe_calendario(request, destino, calendario):
    """Diz se a página `destino` (início, turma ou calendário) exibe os eventos do calendário."""
    try:
        correspondencia = resolve(urlparse(destino).path)
    except Resolver404:
        return False

    id_na_url = correspondencia.kwargs.get('id')
    if correspondencia.url_name == 'inicio':
        if calendario.id in request.session.get('calendarios_ocultos', []):
            return False
        if calendario.turma_id in request.session.get('turmas_ocultas', []):
            return False
        return True
    if correspondencia.url_name == 'turma':
        return calendario.turma_id is not None and calendario.turma_id == id_na_url
    if correspondencia.url_name == 'calendario':
        return calendario.id == id_na_url
    return False


def _focar_semana_do_evento(request, dia_do_evento: date):
    """Se a semana exibida não contém o evento, passa a exibir a semana dele."""
    dia_em_foco = get_dia_em_foco(request)
    domingo = dia_em_foco - timedelta(days=(dia_em_foco.weekday() + 1) % 7)
    if not domingo <= dia_do_evento < domingo + timedelta(days=7):
        set_dia_em_foco(request, dia_do_evento)


def _mostrar_no_grade_eventos(request, calendario):
    ocultos = request.session.get('calendarios_ocultos', [])
    if calendario.id in ocultos:
        request.session['calendarios_ocultos'] = [id for id in ocultos if id != calendario.id]
    turmas_ocultas = request.session.get('turmas_ocultas', [])
    if calendario.turma_id in turmas_ocultas:
        request.session['turmas_ocultas'] = [id for id in turmas_ocultas if id != calendario.turma_id]


def _redirecionar_para_evento(request, calendario, evento=None):
    """Leva o usuário à página que exibe o evento e pede o destaque dele."""
    destino = request.POST.get('next', '')
    destino_seguro = bool(destino) and url_has_allowed_host_and_scheme(
        destino,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    )

    if destino_seguro and _pagina_exibe_calendario(request, destino, calendario):
        caminho = urlparse(destino).path
    else:
        # Fora da página atual: vai para a agenda, garantindo que
        # o calendário (e a turma dele) não estejam ocultos lá.
        _mostrar_no_grade_eventos(request, calendario)
        caminho = reverse('inicio')

    if evento is not None:
        caminho += '?' + urlencode({'destacar': evento.id})
    return redirect(caminho)


@login_required
def criar_evento(request):
    if request.method == 'POST':

        titulo = request.POST.get('titulo', '').strip()
        data = request.POST.get('data')
        inicio = request.POST.get('inicio')
        fim = request.POST.get('fim')
        descricao = request.POST.get('descricao', '').strip()
        id_calendario = (
            request.POST.get('id-calendario')
            or request.POST.get('id_calendario')
            or request.POST.get('calendario')
        )

        try:
            calendario_id = int(id_calendario)
        except (TypeError, ValueError):
            return redirect('inicio')

        calendario = get_object_or_404(
            Calendario.objects.filter(usuarios=request.user),
            id=calendario_id,
        )

        evento = None
        if data and inicio and fim:

            try:
                inicio_dt = datetime.fromisoformat(
                    f'{data}T{inicio}'
                )
                fim_dt = datetime.fromisoformat(
                    f'{data}T{fim}'
                )
                evento = Evento(
                    nome=titulo,
                    conteudo=descricao,
                    inicio=inicio_dt,
                    fim=fim_dt,
                    calendario=calendario,
                )
                evento.full_clean()
                evento.save()
            except (ValueError, ValidationError):
                evento = None

        if evento is not None:
            _focar_semana_do_evento(request, inicio_dt.date())
        return _redirecionar_para_evento(request, calendario, evento)
    return redirect('inicio')


@login_required
@require_GET
def detalhes_evento(request, id):
    """Dados do evento em JSON, usados pelo modal de detalhes."""
    evento, membro = _buscar_evento_e_membro(request, id)

    inicio = timezone.localtime(evento.inicio)
    fim = timezone.localtime(evento.fim)

    return JsonResponse({
        'id': evento.id,
        'titulo': evento.nome,
        'descricao': evento.conteudo,
        'data': inicio.strftime('%Y-%m-%d'),
        'inicio': inicio.strftime('%H:%M'),
        'fim': fim.strftime('%H:%M'),
        'calendario': evento.calendario.nome,
        'pode_editar': membro.eh_admin,
        'paleta': membro.numero_paleta,
        'url_atualizar': reverse('eventos:atualizar_evento', args=[evento.id]),
    })


@login_required
@require_POST
def atualizar_evento(request, id):
    evento, membro = _buscar_evento_e_membro(request, id)

    # A permissão é checada aqui no servidor; esconder o botão não basta.
    if not membro.eh_admin:
        return JsonResponse(
            {'erros': {'__all__': ['Você não tem permissão para editar este evento.']}},
            status=403,
        )

    titulo = request.POST.get('titulo', '').strip()
    descricao = request.POST.get('descricao', '').strip()
    data = parse_date(request.POST.get('data', ''))
    inicio = parse_time(request.POST.get('inicio', ''))
    fim = parse_time(request.POST.get('fim', ''))

    erros = {}
    if not titulo:
        erros['titulo'] = ['Informe o título do evento.']
    elif len(titulo) > 100:
        erros['titulo'] = ['O título pode ter no máximo 100 caracteres.']
    if len(descricao) > 500:
        erros['descricao'] = ['A descrição pode ter no máximo 500 caracteres.']
    if data is None:
        erros['data'] = ['Informe uma data válida.']
    if inicio is None:
        erros['inicio'] = ['Informe o horário de início.']
    if fim is None:
        erros['fim'] = ['Informe o horário de término.']

    if erros:
        return JsonResponse({'erros': erros}, status=400)

    evento.nome = titulo
    evento.conteudo = descricao
    # Datetimes "naive", igual ao criar_evento: o Django interpreta no
    # TIME_ZONE do settings ao salvar.
    evento.inicio = datetime.combine(data, inicio)
    evento.fim = datetime.combine(data, fim)

    try:
        evento.full_clean()
    except ValidationError as erro:
        return JsonResponse({'erros': {'__all__': erro.messages}}, status=400)

    evento.save()
    return JsonResponse({'ok': True})


@login_required
def deletar_evento(request, id):
    evento, membro = _buscar_evento_e_membro(request, id)

    if not membro.eh_admin:
        return redirect('calendario', evento.calendario.id)

    if request.method == 'POST':
        evento.delete()
        return redirect('inicio')

    return redirect('calendario', evento.calendario.id)