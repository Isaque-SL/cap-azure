from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect


def _alternar(request, chave_sessao, id):
    """Alterna (ou define, com ?visivel=0/1) a visibilidade e devolve se ficou oculto."""
    ocultos = request.session.setdefault(chave_sessao, [])
    visivel = request.GET.get('visivel')

    if visivel in ('0', '1'):
        deve_ocultar = visivel == '0'
    else:
        deve_ocultar = id not in ocultos

    if deve_ocultar and id not in ocultos:
        ocultos.append(id)
    elif not deve_ocultar and id in ocultos:
        ocultos.remove(id)

    request.session.modified = True
    return deve_ocultar


def _responder(request, oculto):
    # O menu lateral chama estas rotas por JavaScript (sem recarregar a página).
    if request.headers.get('X-Requested-With') == 'fetch':
        return JsonResponse({'oculto': oculto})
    return redirect(request.GET.get("next", "inicio"))


@login_required
def alterar_visibilidade_calendario(request, id):
    oculto = _alternar(request, 'calendarios_ocultos', id)
    return _responder(request, oculto)


@login_required
def alterar_visibilidade_turma(request, id):
    oculto = _alternar(request, 'turmas_ocultas', id)
    return _responder(request, oculto)
