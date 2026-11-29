from apps.calendarios.models import Calendario
from apps.calendarios.models import MembroDeCalendario
from apps.turmas.utils import obter_dados_turma


def _get_dados_calendario(request, calendario: Calendario) -> dict:
    try:
        membro = MembroDeCalendario.objects.get(
            usuario=request.user,
            calendario=calendario
        )
    except MembroDeCalendario.DoesNotExist:
        return {}

    calendarios_ocultos = request.session.get('calendarios_ocultos', [])
    turmas_ocultas = request.session.get('turmas_ocultas', [])

    botao_menu_preenchido = calendario.id not in calendarios_ocultos

    eventos_visiveis = (
        calendario.id not in calendarios_ocultos
        and (
            calendario.turma is None
            or calendario.turma.id not in turmas_ocultas
        )
    )

    dados_calendario = {
        'id': calendario.id,
        'nome': calendario.nome,
        'descricao': calendario.descricao,
        'paleta': membro.numero_paleta,
        'eventos_visiveis': eventos_visiveis,
        'botao_menu_preenchido': botao_menu_preenchido,
    }
    if calendario.turma:
        dados_calendario['turma'] = calendario.turma

    return dados_calendario


def get_dados_calendarios_sem_turma(request):
    if not request.user.is_authenticated:
        return {'calendarios_sem_turma': []}

    dados_calendarios = []

    for calendario in request.user.calendarios.filter(turma=None):
        dados_calendario = _get_dados_calendario(request, calendario)

        if dados_calendario:
            dados_calendarios.append(dados_calendario)

    return {'calendarios_sem_turma': dados_calendarios}

def get_dados_calendarios(request):
    if not request.user.is_authenticated:
        return {'calendarios': []}

    dados_calendarios = []

    for calendario in request.user.calendarios.filter(turma=None):
        dados_calendario = _get_dados_calendario(request, calendario)

        if dados_calendario:
            dados_calendarios.append(dados_calendario)    

    for turma in request.user.turmas.all():
        for calendario in turma.calendarios.all():
            dados_calendario = _get_dados_calendario(request, calendario)

            if dados_calendario:
                dados_calendarios.append(dados_calendario)        

    return {
        'calendarios': dados_calendarios,
        'calendarios_novo_evento': _calendarios_do_contexto(request, dados_calendarios),
    }


def _calendarios_do_contexto(request, dados_calendarios: list) -> list:
    """Calendários oferecidos no "Criar evento", conforme a aba em que o usuário está."""
    correspondencia = getattr(request, 'resolver_match', None)
    if correspondencia is None:
        return dados_calendarios

    id_na_url = correspondencia.kwargs.get('id')

    if correspondencia.url_name == 'calendario':
        return [dados for dados in dados_calendarios if dados['id'] == id_na_url]

    if correspondencia.url_name == 'turma':
        return [
            dados for dados in dados_calendarios
            if dados.get('turma') is not None and dados['turma'].id == id_na_url
        ]

    return dados_calendarios


def _sigla_da_turma(nome: str) -> str:
    """Sigla curta para o trilho do menu: "Infoweb 3M" -> "3M", "Sociologia III" -> "SI"."""
    palavras = [palavra for palavra in nome.split() if palavra[:1].isalnum()]
    if not palavras:
        return '?'
    ultima = palavras[-1]
    if len(palavras) > 1 and any(caractere.isdigit() for caractere in ultima):
        return ultima[:3].upper()
    if len(palavras) > 1:
        return (palavras[0][0] + palavras[1][0]).upper()
    return palavras[0][:2].upper()


def _id_da_turma_da_pagina(request):
    """Turma da página atual (página da turma ou de um calendário dela), se houver."""
    correspondencia = getattr(request, 'resolver_match', None)
    if correspondencia is None:
        return None
    id_na_url = correspondencia.kwargs.get('id')
    if correspondencia.url_name == 'turma':
        return id_na_url
    if correspondencia.url_name == 'calendario' and id_na_url is not None:
        return (
            Calendario.objects.filter(id=id_na_url)
            .values_list('turma_id', flat=True)
            .first()
        )
    return None


def get_dados_turmas(request):
    if not request.user.is_authenticated:
        return {'turmas': []}

    dados_turmas = []

    for turma in request.user.turmas.all():
        dados_turma = obter_dados_turma(request, turma)

        if dados_turma:
            dados_turma['sigla'] = turma.sigla or _sigla_da_turma(turma.nome)
            dados_turmas.append(dados_turma)

    return {
        'turmas': dados_turmas,
        'turma_ativa_menu_id': _id_da_turma_da_pagina(request),
    }