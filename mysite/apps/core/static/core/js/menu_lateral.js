const menuLateral = document.querySelector('.menu-lateral')
const painelMenu = document.querySelector('.menu-lateral__painel')
const calendarios = document.querySelectorAll('.item-menu.calendario')
const turmas = document.querySelectorAll('.item-menu.turma')

// ------------------------------ Recolher / expandir o menu ------------------------------
// Recolhido: só o trilho de turmas fica visível. A escolha é lembrada entre as páginas.

const CHAVE_MENU_RECOLHIDO = 'menuLateralRecolhido'
const botaoAlternarMenu = document.querySelector('[data-alternar-menu]')

function definirMenuRecolhido(recolhido) {
    menuLateral.classList.toggle('menu-lateral--recolhido', recolhido)
    if (!botaoAlternarMenu) return
    const rotulo = recolhido ? 'Expandir menu' : 'Recolher menu'
    botaoAlternarMenu.title = rotulo
    botaoAlternarMenu.setAttribute('aria-label', rotulo)
    botaoAlternarMenu.setAttribute('aria-expanded', !recolhido)
    botaoAlternarMenu.querySelector('.material-symbols-outlined').textContent =
        recolhido ? 'left_panel_open' : 'left_panel_close'
}

function lerMenuRecolhido() {
    try {
        return localStorage.getItem(CHAVE_MENU_RECOLHIDO) === '1'
    } catch {
        return false
    }
}

// Telas pequenas (celular e tablet): o trilho fica sempre à vista e o painel vira uma gaveta por cima
// do conteúdo. Ela começa fechada em toda página e não mexe na escolha salva para o computador.
const telaPequena = window.matchMedia('(max-width: 900px)')

const fundoGaveta = document.createElement('div')
fundoGaveta.className = 'menu-lateral__fundo'
menuLateral.appendChild(fundoGaveta)

function gavetaAberta() {
    return menuLateral.classList.contains('menu-lateral--gaveta-aberta')
}

function definirGaveta(aberta) {
    menuLateral.classList.toggle('menu-lateral--gaveta-aberta', aberta)
    if (!botaoAlternarMenu) return
    const rotulo = aberta ? 'Fechar menu' : 'Abrir menu'
    botaoAlternarMenu.title = rotulo
    botaoAlternarMenu.setAttribute('aria-label', rotulo)
    botaoAlternarMenu.setAttribute('aria-expanded', aberta)
    botaoAlternarMenu.querySelector('.material-symbols-outlined').textContent =
        aberta ? 'left_panel_close' : 'left_panel_open'
}

function aplicarModoDaTela() {
    if (telaPequena.matches) {
        menuLateral.classList.remove('menu-lateral--recolhido')
        definirGaveta(false)
    } else {
        menuLateral.classList.remove('menu-lateral--gaveta-aberta')
        definirMenuRecolhido(lerMenuRecolhido())
    }
}

function alternarMenu() {
    if (telaPequena.matches) {
        definirGaveta(!gavetaAberta())
        return
    }
    const recolhido = !menuLateral.classList.contains('menu-lateral--recolhido')
    definirMenuRecolhido(recolhido)
    try {
        localStorage.setItem(CHAVE_MENU_RECOLHIDO, recolhido ? '1' : '0')
    } catch {
        // Sem armazenamento: o menu só não lembra o modo escolhido.
    }
}

aplicarModoDaTela()
telaPequena.addEventListener('change', aplicarModoDaTela)

fundoGaveta.addEventListener('click', () => definirGaveta(false))
document.addEventListener('keydown', (evento) => {
    if (evento.key === 'Escape' && gavetaAberta()) definirGaveta(false)
})

botaoAlternarMenu?.addEventListener('click', alternarMenu)

// Clicar no item do trilho cuja aba já está aberta recolhe (ou expande) o menu em vez de recarregar a página.
document.querySelectorAll('.trilho .trilho__botao.ativo, .trilho .trilho__turma.ativo').forEach((item) => {
    item.addEventListener('click', (evento) => {
        evento.preventDefault()
        alternarMenu()
    })
})

// A animação só liga depois do primeiro desenho, para o estado salvo não "deslizar" ao carregar a página.
requestAnimationFrame(() => {
    requestAnimationFrame(() => menuLateral.classList.add('menu-lateral--animavel'))
})

// ------------------------------ Visibilidade dos calendários ------------------------------
// A caixa e a grade mudam na hora; o servidor só guarda o estado em segundo plano.

function animarCaixa(botao) {
    botao.classList.toggle('preenchida')
    botao.classList.remove('caixa--animar')
    void botao.offsetWidth
    botao.classList.add('caixa--animar')
}

// Mostra ou oculta na grade os eventos do calendário/turma, sem recarregar a página.
function atualizarEventosNaGrade(atributo, id, oculto) {
    const grade = document.querySelector('.calendario-geral[data-respeita-ocultos]')
    if (!grade) return

    const campo = atributo === 'calendario' ? 'calendarioOculto' : 'turmaOculta'
    grade.querySelectorAll(`.evento-calendario[data-${atributo}-id="${id}"]`).forEach((evento) => {
        evento.dataset[campo] = oculto ? '1' : '0'
        const algumOculto = evento.dataset.calendarioOculto === '1' || evento.dataset.turmaOculta === '1'
        evento.classList.toggle('evento-calendario--oculto', algumOculto)
    })
}

// A caixa muda na hora; o servidor guarda o estado em segundo plano e, se falhar, a caixa volta.
function alternarVisibilidade(botao, tipo, id) {
    const rota = tipo === 'calendario' ? 'alterar_visibilidade_calendario' : 'alterar_visibilidade_turma'
    animarCaixa(botao)
    const oculto = !botao.classList.contains('preenchida')
    atualizarEventosNaGrade(tipo, id, oculto)

    fetch(`/${rota}/${id}?visivel=${oculto ? 0 : 1}`, {
        headers: { 'X-Requested-With': 'fetch' },
        credentials: 'same-origin',
    }).then((resposta) => {
        if (!resposta.ok) throw new Error(resposta.status)
    }).catch(() => {
        botao.classList.toggle('preenchida', oculto)
        atualizarEventosNaGrade(tipo, id, !oculto)
    })
}

calendarios.forEach((calendario) => {
    const botaoMenu = calendario.querySelector(':scope > .botao-menu');
    const idCalendario = calendario.dataset.idCalendario;

    botaoMenu.addEventListener('click', (event) => {
        event.preventDefault();
        event.stopPropagation();

        alternarVisibilidade(botaoMenu, 'calendario', idCalendario);
    });
});

turmas.forEach((turma) => {
    const botaoMenu = turma.querySelector(':scope > .botao-menu')
    const idTurma = turma.dataset.idTurma

    botaoMenu.addEventListener('click', (event) => {
        event.preventDefault();
        event.stopPropagation();

        alternarVisibilidade(botaoMenu, 'turma', idTurma);
    })
})

// ------------------------------ Scroll do painel ------------------------------
// A posição é lembrada por contexto (agenda ou cada turma), porque o conteúdo do painel muda de uma página para outra.

if (painelMenu) {
    const turmaDoPainel = painelMenu.querySelector('.item-menu.turma')
    const apenasUmaTurma = !painelMenu.querySelector('.painel-pessoal') && turmaDoPainel
    const contextoDoPainel = apenasUmaTurma ? `turma-${turmaDoPainel.dataset.idTurma}` : 'geral'
    const chaveScrollPainel = `scrollMenuLateral:${contextoDoPainel}`

    painelMenu.addEventListener('scroll', () => {
        try {
            sessionStorage.setItem(chaveScrollPainel, painelMenu.scrollTop)
        } catch {
            // Sem armazenamento disponível.
        }
    })

    let scrollSalvo = null
    try {
        scrollSalvo = sessionStorage.getItem(chaveScrollPainel)
    } catch {
        scrollSalvo = null
    }

    if (scrollSalvo !== null) {
        painelMenu.scrollTo(0, parseInt(scrollSalvo, 10))
    }
}

// ------------------------------ Rótulos do trilho ------------------------------
// Tooltip fixo (o trilho rola, então um tooltip dentro dele ficaria cortado).

const rotuloTrilho = document.createElement('div')
rotuloTrilho.className = 'trilho__rotulo'
rotuloTrilho.hidden = true
document.body.appendChild(rotuloTrilho)

document.querySelectorAll('.trilho [data-rotulo]').forEach((botao) => {
    const mostrar = () => {
        const caixa = botao.getBoundingClientRect()
        rotuloTrilho.textContent = botao.dataset.rotulo
        rotuloTrilho.style.left = `${caixa.right + 10}px`
        rotuloTrilho.style.top = `${caixa.top + caixa.height / 2}px`
        rotuloTrilho.hidden = false
    }
    const ocultar = () => { rotuloTrilho.hidden = true }
    botao.addEventListener('mouseenter', mostrar)
    botao.addEventListener('focus', mostrar)
    botao.addEventListener('mouseleave', ocultar)
    botao.addEventListener('blur', ocultar)
})
