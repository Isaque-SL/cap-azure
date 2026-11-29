from datetime import date, timedelta

from django.shortcuts import render, redirect
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme

from apps.eventos.models import Evento
from apps.calendarios.models import Calendario, MembroDeCalendario


MESES_ptbr = [
    'Janeiro', 'Fevereiro', 'Março', 'Abril',
    'Maio', 'Junho', 'Julho', 'Agosto',
    'Setembro', 'Outubro', 'Novembro', 'Dezembro'
]

DIAS_SEMANA_ptbr = ['seg', 'ter', 'qua', 'qui', 'sex', 'sab', 'dom']


def get_dia_em_foco(request) -> date:
    dia_em_foco_str = request.session.setdefault(
        'dia_em_foco',
        timezone.localdate().isoformat()
    )
    return date.fromisoformat(dia_em_foco_str)


def set_dia_em_foco(request, dia_em_foco: date) -> None:
    request.session['dia_em_foco'] = dia_em_foco.isoformat()


def gerar_context_eventos(
        request, 
        datas: list[date], 
        calendarios: list[Calendario],
        ignorar_ocultos: bool = False
):
    eventos_context = []

    calendarios_ocultos = request.session.get('calendarios_ocultos', [])
    turmas_ocultas = request.session.get('turmas_ocultas', [])

    for calendario in calendarios:
        membro_calendario = MembroDeCalendario.objects.filter(
            calendario=calendario,
            usuario=request.user,
        ).first()
        if membro_calendario is None:
            continue

        eventos = Evento.objects.filter(
            calendario=calendario, 
            inicio__date__in=[data.isoformat() for data in datas]
        )

        turma_id = calendario.turma_id
        calendario_oculto = not ignorar_ocultos and calendario.id in calendarios_ocultos
        turma_oculta = (
            not ignorar_ocultos
            and turma_id is not None
            and turma_id in turmas_ocultas
        )

        for evento in eventos:
            eventos_context.append( {
                'id': evento.id,
                'nome': evento.nome,
                'conteudo': evento.conteudo,
                'inicio': evento.inicio,
                'fim': evento.fim,
                'calendario_id': calendario.id,
                'turma_id': turma_id,
                'calendario_oculto': calendario_oculto,
                'turma_oculta': turma_oculta,
                'oculto': calendario_oculto or turma_oculta,
                'paleta': membro_calendario.numero_paleta
            } )
        
    return eventos_context


def gerar_context_grade_eventos(request, calendarios: list[Calendario], ignorar_ocultos: bool = False):
    dia_em_foco = get_dia_em_foco(request)
    mes = MESES_ptbr[dia_em_foco.month - 1]
    ano = dia_em_foco.year

    dias_ate_domingo = (dia_em_foco.weekday() + 1) % 7
    ultimo_domingo = dia_em_foco - timedelta(days=dias_ate_domingo)

    datas = []

    for i in range(7):
        data = ultimo_domingo + timedelta(days=i)
        nome = f'{DIAS_SEMANA_ptbr[data.weekday()]} {data.day:02}'

        datas.append( {
            'nome': nome,
            'isoformat': data.isoformat(),
        } )

    horarios = [f'{i:02}:00'for i in range(24)]

    eventos = gerar_context_eventos(
        request=request,
        datas=[ultimo_domingo + timedelta(i) for i in range(7)],
        calendarios=calendarios,
        ignorar_ocultos=ignorar_ocultos
    )

    context = {
        'grade_eventos': {
            'dia_em_foco': dia_em_foco,
            'mes': mes,
            'ano': ano,
            'datas': datas,
            'horarios': horarios,
            'eventos': eventos,
            'respeita_ocultos': not ignorar_ocultos,
        }
    }

    return context


def _voltar_para_pagina_anterior(request):
    # Mantém o usuário na página da agenda de onde veio (início, turma ou calendário).
    pagina_anterior = request.META.get('HTTP_REFERER')

    if pagina_anterior and url_has_allowed_host_and_scheme(
        pagina_anterior,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure()
    ):
        return redirect(pagina_anterior)

    return redirect('inicio')


def semana_anterior(request):    
    dia_em_foco = get_dia_em_foco(request)
    set_dia_em_foco(request, dia_em_foco - timedelta(days=7))
    return _voltar_para_pagina_anterior(request)


def proxima_semana(request):
    dia_em_foco = get_dia_em_foco(request)
    set_dia_em_foco(request, dia_em_foco + timedelta(days=7))
    return _voltar_para_pagina_anterior(request)


def voltar_para_hoje(request):
    set_dia_em_foco(request, timezone.localdate())
    return _voltar_para_pagina_anterior(request)


def ir_para_data(request):
    # Escolha de data pelo seletor do navegador (formato AAAA-MM-DD); data inválida é ignorada.
    try:
        dia = date.fromisoformat(request.GET.get('data', ''))
    except ValueError:
        return _voltar_para_pagina_anterior(request)

    set_dia_em_foco(request, dia)
    return _voltar_para_pagina_anterior(request)
