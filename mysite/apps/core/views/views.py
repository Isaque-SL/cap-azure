from django.contrib.auth.decorators import login_required
from .grade_eventos import gerar_context_grade_eventos
from django.shortcuts import render, redirect


@login_required
def inicio(request):
    context = gerar_context_grade_eventos(request, calendarios=request.user.calendarios.all())
    return render(request, 'core/inicio.html', context)