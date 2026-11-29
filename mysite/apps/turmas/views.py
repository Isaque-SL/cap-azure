from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, render, redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from apps.turmas.models import Turma, MembroDeTurma
from apps.turmas.models.turma import TAMANHO_CODIGO
from apps.calendarios.models import Calendario, MembroDeCalendario
from apps.turmas.utils import obter_dados_turma
from apps.core.views import gerar_context_grade_eventos


PALETAS_TURMA = [
    (1, 'Vermelho'),
    (2, 'Laranja'),
    (3, 'Verde'),
    (4, 'Azul'),
    (5, 'Ciano'),
    (6, 'Violeta'),
    (7, 'Rosa'),
]


def _sincronizar_membros_calendario_turma(turma, calendario):
    for membro_turma in MembroDeTurma.objects.filter(turma=turma):
        membro_calendario, criado = MembroDeCalendario.objects.get_or_create(
            usuario=membro_turma.usuario,
            calendario=calendario,
            defaults={
                'eh_admin': membro_turma.eh_admin,
                'numero_paleta': membro_turma.numero_paleta,
            },
        )

        if not criado:
            campos_alterados = []

            if membro_calendario.numero_paleta != membro_turma.numero_paleta:
                membro_calendario.numero_paleta = membro_turma.numero_paleta
                campos_alterados.append('numero_paleta')

            # Admin de turma é sempre admin dos calendários da turma.
            if membro_turma.eh_admin and not membro_calendario.eh_admin:
                membro_calendario.eh_admin = True
                campos_alterados.append('eh_admin')

            if campos_alterados:
                membro_calendario.save(update_fields=campos_alterados)


def _garantir_admins_nos_calendarios(turma):
    """Todo admin da turma deve ser membro e admin de todos os calendários dela."""
    admins = MembroDeTurma.objects.filter(turma=turma, eh_admin=True)

    for calendario in turma.calendarios.all():
        for admin in admins:
            membro_calendario, criado = MembroDeCalendario.objects.get_or_create(
                usuario=admin.usuario,
                calendario=calendario,
                defaults={
                    'eh_admin': True,
                    'numero_paleta': admin.numero_paleta,
                },
            )
            if not criado and not membro_calendario.eh_admin:
                membro_calendario.eh_admin = True
                membro_calendario.save(update_fields=['eh_admin'])


@login_required
def turma(request, id):
    turma = get_object_or_404(Turma, id=id)
    membro_turma = get_object_or_404(
        MembroDeTurma,
        usuario=request.user,
        turma=turma,
    )

    dados_turma = obter_dados_turma(request, turma)
    dados_membros = dados_turma.pop('membros')
    
    context = {
        'turma': dados_turma,
        'painel_membros': dados_membros,
        'usuario_eh_admin': membro_turma.eh_admin,
        'pode_remover_participantes': membro_turma.eh_admin,
        'calendarios_disponiveis': request.user.calendarios.filter(turma__isnull=True),
        'paletas_disponiveis': PALETAS_TURMA,
    }

    participacoes = set(
        MembroDeCalendario.objects.filter(
            usuario=request.user,
            calendario__turma=turma,
        ).values_list('calendario_id', flat=True)
    )
    context['calendarios_da_turma'] = [
        {'id': calendario.id, 'nome': calendario.nome, 'participa': calendario.id in participacoes}
        for calendario in turma.calendarios.order_by('nome')
    ]
    membros_da_turma = MembroDeTurma.objects.filter(turma=turma)
    context['usuario_eh_unico_membro'] = membros_da_turma.count() == 1
    context['usuario_eh_unico_admin'] = (
        membro_turma.eh_admin and membros_da_turma.filter(eh_admin=True).count() == 1
    )
    context['usuario_nao_pode_sair'] = (
        context['usuario_eh_unico_admin'] and not context['usuario_eh_unico_membro']
    )
    context['pode_alterar_permissoes'] = membro_turma.eh_admin
    
    context_grade_eventos = gerar_context_grade_eventos(
        request, calendarios=turma.calendarios.all()
    )
    context.update(context_grade_eventos)

    return render(request, 'turmas/turma.html', context)


@login_required
def criar_turma(request):
    usuario = request.user

    numero_turma = 1
    while True:
        if not usuario.turmas.filter(nome__icontains=f'Turma {numero_turma}'):
            break
        numero_turma += 1
    nome_turma = f'Turma {numero_turma}'

    turma = Turma.objects.create(
        nome=nome_turma,
        descricao=f'Bem vindo a {nome_turma}!'
    )

    numero_paleta = usuario.paleta_menos_usada()

    MembroDeTurma.objects.create(
        usuario=usuario,
        turma=turma,
        eh_admin=True,
        numero_paleta=numero_paleta
    )

    return redirect('turma', turma.id)


@login_required
def atualizar_turma(request, id):
    usuario = request.user
    turma = get_object_or_404(Turma, id=id)
    membro = get_object_or_404(MembroDeTurma, usuario=usuario, turma=turma)

    if membro.eh_admin:
        if request.method == 'POST':
            try:
                numero_paleta = int(request.POST.get('numero_paleta', membro.numero_paleta))
            except (TypeError, ValueError):
                numero_paleta = None

            if numero_paleta not in range(1, 8):
                messages.error(request, 'Selecione uma cor válida para a turma.')
                return redirect('turma', id)

            turma.nome = request.POST.get('nome', '').strip()
            turma.descricao = request.POST.get('descricao', '').strip()
            turma.sigla = request.POST.get('sigla', '').strip().upper()

            try:
                turma.full_clean()
            except ValidationError as erro:
                messages.error(request, erro)
            else:
                turma.save(update_fields=['nome', 'descricao', 'sigla'])
                membro.numero_paleta = numero_paleta
                membro.save(update_fields=['numero_paleta'])
                MembroDeCalendario.objects.filter(
                    usuario=usuario,
                    calendario__turma=turma,
                ).update(numero_paleta=numero_paleta)
                messages.success(request, 'Turma atualizada com sucesso.')
    else:
        messages.error(request, 'Somente administradores podem atualizar a turma.')

    return redirect('turma', id)


@login_required
@require_POST
def deletar_turma(request, id):
    turma = get_object_or_404(Turma, id=id)

    membro = MembroDeTurma.objects.filter(
        usuario=request.user,
        turma=turma,
        eh_admin=True,).first()

    if not membro:
        messages.error(request, 'Somente administradores podem excluir a turma.')
        return redirect('turma', id)
    turma.delete()
    return redirect('inicio')


@login_required
@require_POST
def adicionar_calendario_turma(request, turma_id):
    turma = get_object_or_404(Turma, id=turma_id)
    membro = MembroDeTurma.objects.filter(
        usuario=request.user,
        turma=turma,
        eh_admin=True,
    ).first()

    if not membro:
        messages.error(request, 'Você não tem permissão para adicionar calendários a esta turma.')
        return redirect('turma', turma.id)

    try:
        calendario_id = int(request.POST.get('calendario_id'))
    except (TypeError, ValueError):
        messages.error(request, 'Selecione um calendário válido.')
        return redirect('turma', turma.id)

    calendario = get_object_or_404(Calendario, id=calendario_id)
    if calendario.turma_id == turma.id:
        messages.info(request, 'Este calendário já está associado a esta turma.')
        return redirect('turma', turma.id)
    if calendario.turma_id is not None:
        messages.error(request, 'Este calendário já pertence a outra turma e não pode ser associado a esta.')
        return redirect('turma', turma.id)
    if not MembroDeCalendario.objects.filter(
        usuario=request.user,
        calendario=calendario,
    ).exists():
        messages.error(request, 'Você não tem acesso a este calendário.')
        return redirect('turma', turma.id)

    calendario.turma = turma
    calendario.save(update_fields=['turma'])
    _sincronizar_membros_calendario_turma(turma, calendario)
    _garantir_admins_nos_calendarios(turma)

    messages.success(request, 'Calendário associado à turma com sucesso.')
    return redirect('turma', turma.id)


@login_required
@require_POST
def criar_calendario_turma(request, turma_id):
    turma = get_object_or_404(Turma, id=turma_id)
    membro = MembroDeTurma.objects.filter(
        usuario=request.user,
        turma=turma,
        eh_admin=True,
    ).first()

    if not membro:
        messages.error(request, 'Você não tem permissão para criar calendários para esta turma.')
        return redirect('turma', turma.id)

    nome = (request.POST.get('nome') or '').strip()
    descricao = (request.POST.get('descricao') or '').strip()

    if not nome:
        messages.error(request, 'Informe o nome do calendário para criar para a turma.')
        return redirect('turma', turma.id)

    calendario = Calendario.objects.create(
        nome=nome,
        descricao=descricao or 'Calendário criado para a turma.',
        turma=turma,
    )

    _sincronizar_membros_calendario_turma(turma, calendario)
    _garantir_admins_nos_calendarios(turma)

    messages.success(request, 'Calendário criado e associado à turma com sucesso.')
    return redirect('turma', turma.id)


@login_required
@require_POST
def remover_calendario_turma(request, turma_id=None, calendario_id=None):
    turma = get_object_or_404(Turma, id=turma_id)
    membro = MembroDeTurma.objects.filter(
        usuario=request.user,
        turma=turma,
        eh_admin=True,
    ).first()

    if not membro:
        messages.error(request, 'Você não tem permissão para remover calendários desta turma.')
        return redirect('turma', turma.id)

    calendario_id = calendario_id or request.POST.get('calendario_id')
    if not calendario_id:
        messages.error(request, 'Selecione um calendário para remover da turma.')
        return redirect('turma', turma.id)

    try:
        calendario_id = int(calendario_id)
    except (TypeError, ValueError):
        messages.error(request, 'Selecione um calendário válido.')
        return redirect('turma', turma.id)

    calendario = get_object_or_404(Calendario, id=calendario_id)
    if calendario.turma_id != turma.id:
        messages.error(request, 'Este calendário não está associado a esta turma.')
        return redirect('turma', turma.id)

    calendario.delete()
    messages.success(request, 'Calendário removido da turma com sucesso.')
    return redirect('turma', turma.id)


@login_required
@require_POST
def remover_participante_turma(request, turma_id, usuario_id):
    turma = get_object_or_404(Turma, id=turma_id)
    administrador = MembroDeTurma.objects.filter(
        usuario=request.user,
        turma=turma,
        eh_admin=True,
    ).first()

    if not administrador:
        messages.error(
            request,
            'Você não tem permissão para remover participantes desta turma.',
        )
        return redirect('turma', turma.id)

    if request.user.id == usuario_id:
        messages.error(
            request,
            'Você não pode remover a si mesmo da turma. Use a opção de sair da turma.',
        )
        return redirect('turma', turma.id)

    membro = get_object_or_404(
        MembroDeTurma,
        turma=turma,
        usuario_id=usuario_id,
    )

    if membro.eh_admin:
        messages.error(
            request,
            'Administradores não podem remover outros administradores da turma.',
        )
        return redirect('turma', turma.id)

    nome_participante = membro.usuario.nome_completo
    with transaction.atomic():
        membro.delete()
        MembroDeCalendario.objects.filter(
            usuario_id=usuario_id,
            calendario__turma=turma,
        ).delete()

    messages.success(
        request,
        f'{nome_participante} foi removido da turma.',
    )
    return redirect('turma', turma.id)


def _destino_apos_permissao(request, turma):
    """Volta para a página de onde veio o pedido (turma ou calendário), se for segura."""
    destino = request.POST.get('next', '')
    if destino and url_has_allowed_host_and_scheme(
        destino,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(destino)
    return redirect('turma', turma.id)


@login_required
@require_POST
def alterar_permissao_participante(request, turma_id, usuario_id):
    turma = get_object_or_404(Turma, id=turma_id)

    administrador = MembroDeTurma.objects.filter(
        usuario=request.user,
        turma=turma,
        eh_admin=True,
    ).first()
    if not administrador:
        return HttpResponseForbidden(
            'Somente administradores podem alterar permissões nesta turma.'
        )

    membro = get_object_or_404(
        MembroDeTurma,
        turma=turma,
        usuario_id=usuario_id,
    )

    eh_admin_solicitado = request.POST.get(
        'eh_admin',
        request.POST.get('permissao', request.POST.get('acao')),
    )
    valores_promocao = ('true', 'True', '1', 'promover', 'administrador')
    valores_rebaixamento = ('false', 'False', '0', 'rebaixar', 'comum')

    if eh_admin_solicitado not in valores_promocao + valores_rebaixamento:
        messages.error(request, 'Selecione uma alteração de permissão válida.')
        return _destino_apos_permissao(request, turma)

    eh_admin_solicitado = eh_admin_solicitado in valores_promocao

    if membro.eh_admin == eh_admin_solicitado:
        estado = 'administrador' if eh_admin_solicitado else 'participante comum'
        messages.info(
            request,
            f'O participante já é {estado}; nenhuma permissão foi alterada.',
        )
        return _destino_apos_permissao(request, turma)

    if membro.eh_admin and not eh_admin_solicitado:
        quantidade_administradores = MembroDeTurma.objects.filter(
            turma=turma,
            eh_admin=True,
        ).count()
        if quantidade_administradores <= 1:
            return HttpResponseForbidden(
                'Não é possível rebaixar o último administrador da turma.'
            )

    with transaction.atomic():
        membro = MembroDeTurma.objects.select_for_update().get(
            pk=membro.pk,
        )
        if membro.eh_admin == eh_admin_solicitado:
            return _destino_apos_permissao(request, turma)

        if membro.eh_admin and not eh_admin_solicitado:
            quantidade_administradores = MembroDeTurma.objects.select_for_update().filter(
                turma=turma,
                eh_admin=True,
            ).count()
            if quantidade_administradores <= 1:
                return HttpResponseForbidden(
                    'Não é possível rebaixar o último administrador da turma.'
                )

        membro.eh_admin = eh_admin_solicitado
        membro.save(update_fields=['eh_admin'])

        for calendario in turma.calendarios.all():
            membro_calendario, criado = MembroDeCalendario.objects.select_for_update().get_or_create(
                usuario=membro.usuario,
                calendario=calendario,
                defaults={
                    'eh_admin': eh_admin_solicitado,
                    'numero_paleta': membro.numero_paleta,
                },
            )
            if not criado and membro_calendario.eh_admin != eh_admin_solicitado:
                membro_calendario.eh_admin = eh_admin_solicitado
                membro_calendario.save(update_fields=['eh_admin'])

    acao = (
        'promovido a administrador'
        if eh_admin_solicitado
        else 'rebaixado a participante comum'
    )
    messages.success(
        request,
        f'{membro.usuario.nome_completo} foi {acao}.',
    )
    return _destino_apos_permissao(request, turma)


@login_required
@require_POST
def sair_turma(request, id):
    turma = get_object_or_404(Turma, id=id)
    membro = get_object_or_404(MembroDeTurma, usuario=request.user, turma=turma)
    nome_turma = turma.nome
    turma_apagada = False

    outros_membros = MembroDeTurma.objects.filter(turma=turma).exclude(pk=membro.pk)
    if (
        membro.eh_admin
        and outros_membros.exists()
        and not outros_membros.filter(eh_admin=True).exists()
    ):
        messages.error(
            request,
            'Você é o único administrador da turma. '
            'Promova outro participante a administrador antes de sair.',
        )
        return redirect('turma', turma.id)

    with transaction.atomic():
        MembroDeCalendario.objects.filter(
            usuario=request.user,
            calendario__turma=turma,
        ).delete()
        membro.delete()

        restantes = MembroDeTurma.objects.filter(turma=turma).order_by('id')

        if not restantes.exists():
            # Turma sem ninguém é apagada (junto com seus calendários).
            turma.delete()
            turma_apagada = True

    if turma_apagada:
        messages.success(request, f'Você saiu da turma "{nome_turma}". Como ela ficou sem participantes, foi excluída.')
    else:
        messages.success(request, f'Você saiu da turma "{nome_turma}".')
    return redirect('inicio')


def _obter_calendario_da_turma(request, turma_id, calendario_id):
    turma = get_object_or_404(Turma, id=turma_id)
    membro_turma = get_object_or_404(MembroDeTurma, usuario=request.user, turma=turma)
    calendario = get_object_or_404(Calendario, id=calendario_id, turma=turma)
    return turma, membro_turma, calendario


@login_required
@require_POST
def sair_calendario_turma(request, turma_id, calendario_id):
    turma, membro_turma, calendario = _obter_calendario_da_turma(
        request, turma_id, calendario_id,
    )

    if membro_turma.eh_admin:
        messages.error(
            request,
            'Administradores da turma não podem sair dos calendários da turma.',
        )
        return redirect('turma', turma.id)

    with transaction.atomic():
        MembroDeCalendario.objects.filter(
            usuario=request.user,
            calendario=calendario,
        ).delete()

        if not MembroDeCalendario.objects.filter(calendario=calendario).exists():
            calendario.delete()

    messages.success(request, 'Você saiu do calendário.')
    return redirect('turma', turma.id)


@login_required
@require_POST
def entrar_calendario_turma(request, turma_id, calendario_id):
    turma, membro_turma, calendario = _obter_calendario_da_turma(
        request, turma_id, calendario_id,
    )

    MembroDeCalendario.objects.get_or_create(
        usuario=request.user,
        calendario=calendario,
        defaults={
            'eh_admin': membro_turma.eh_admin,
            'numero_paleta': membro_turma.numero_paleta,
        },
    )

    messages.success(request, 'Você entrou no calendário.')
    return redirect('turma', turma.id)


def _buscar_turma_por_codigo(request):
    """Retorna (turma, resposta_de_erro). Um dos dois é sempre None."""
    codigo = (request.GET.get('codigo') or request.POST.get('codigo') or '').strip()

    if len(codigo) != TAMANHO_CODIGO:
        return None, JsonResponse(
            {'erro': f'O código da turma tem {TAMANHO_CODIGO} caracteres.'},
            status=400,
        )

    turma = Turma.objects.filter(codigo=codigo).first()
    if turma is None:
        return None, JsonResponse({'erro': 'Nenhuma turma encontrada com esse código.'}, status=404)

    if MembroDeTurma.objects.filter(usuario=request.user, turma=turma).exists():
        return None, JsonResponse(
            {
                'erro': 'Você já participa desta turma.',
                'url': reverse('turma', args=[turma.id]),
            },
            status=409,
        )

    return turma, None


@login_required
@require_GET
def buscar_turma(request):
    turma, erro = _buscar_turma_por_codigo(request)
    if erro:
        return erro

    return JsonResponse({
        'turma': {
            'id': turma.id,
            'nome': turma.nome,
            'descricao': turma.descricao,
        },
        'calendarios': [
            {'id': calendario.id, 'nome': calendario.nome}
            for calendario in turma.calendarios.order_by('nome')
        ],
    })


@login_required
@require_POST
def entrar_turma(request):
    turma, erro = _buscar_turma_por_codigo(request)
    if erro:
        return erro

    try:
        ids_escolhidos = {int(id_) for id_ in request.POST.getlist('calendarios')}
    except (TypeError, ValueError):
        return JsonResponse({'erro': 'Seleção de calendários inválida.'}, status=400)

    calendarios = list(turma.calendarios.filter(id__in=ids_escolhidos))
    if len(calendarios) != len(ids_escolhidos):
        return JsonResponse(
            {'erro': 'Algum calendário selecionado não pertence a esta turma.'},
            status=400,
        )

    with transaction.atomic():
        membro, criado = MembroDeTurma.objects.get_or_create(
            usuario=request.user,
            turma=turma,
            defaults={
                'eh_admin': False,
                'numero_paleta': request.user.paleta_menos_usada(),
            },
        )
        if not criado:
            return JsonResponse({'erro': 'Você já participa desta turma.'}, status=409)

        for calendario in calendarios:
            MembroDeCalendario.objects.get_or_create(
                usuario=request.user,
                calendario=calendario,
                defaults={
                    'eh_admin': False,
                    'numero_paleta': membro.numero_paleta,
                },
            )

    return JsonResponse({'redirect': reverse('turma', args=[turma.id])})
