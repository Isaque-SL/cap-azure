// Grade de eventos (agenda, página de calendário e página de turma):
// abre às 6h por padrão e lembra a posição do scroll de cada página.
(function () {
    const container = document.querySelector('.scroll-container');
    if (!container || container.dataset.scrollIniciado) {
        return;
    }
    container.dataset.scrollIniciado = 'sim';

    const HORA_PADRAO = 6;
    const chave = `posicaoGradeEventos:${window.location.pathname}`;
    let posicaoAplicada = false;

    function lerPosicaoSalva() {
        try {
            return JSON.parse(sessionStorage.getItem(chave));
        } catch (erro) {
            return null;
        }
    }

    function salvarPosicao() {
        if (!posicaoAplicada) {
            return;
        }
        try {
            sessionStorage.setItem(chave, JSON.stringify({
                x: container.scrollLeft,
                y: container.scrollTop,
            }));
        } catch (erro) {
            // Sem armazenamento disponível: a grade só não lembra a posição.
        }
    }

    // Posição em que a linha das 6h fica logo abaixo do cabeçalho das datas.
    function posicaoPadrao() {
        const horario = container.querySelectorAll('.horarios > div')[HORA_PADRAO];
        if (!horario) {
            return 0;
        }
        const cabecalho = container.querySelector('.datas');
        const alturaCabecalho = cabecalho ? cabecalho.getBoundingClientRect().height : 0;
        const caixaContainer = container.getBoundingClientRect();
        const caixaHorario = horario.getBoundingClientRect();
        const centroDoHorario = caixaHorario.top + caixaHorario.height / 2;
        return Math.max(
            container.scrollTop + centroDoHorario - caixaContainer.top - alturaCabecalho - 8,
            0
        );
    }

    // Em telas pequenas só alguns dias cabem: começa pelo dia de hoje, se ele estiver nesta semana.
    function posicaoHorizontalPadrao() {
        const agora = new Date();
        const hoje = [
            agora.getFullYear(),
            String(agora.getMonth() + 1).padStart(2, '0'),
            String(agora.getDate()).padStart(2, '0'),
        ].join('-');
        const coluna = container.querySelector(`.colunas-datas > div[data-data="${hoje}"]`);
        return coluna ? coluna.offsetLeft : 0;
    }

    function aplicarPosicao() {
        if (container.clientHeight === 0) {
            return false; // Painel escondido (outra aba ativa): tenta quando aparecer.
        }
        const salva = lerPosicaoSalva();
        if (salva) {
            container.scrollTo(salva.x || 0, salva.y || 0);
        } else {
            container.scrollTop = posicaoPadrao();
            container.scrollLeft = posicaoHorizontalPadrao();
        }
        posicaoAplicada = true;
        return true;
    }

    container.addEventListener('scroll', salvarPosicao, { passive: true });

    if (!aplicarPosicao() && 'ResizeObserver' in window) {
        const observador = new ResizeObserver(function () {
            if (aplicarPosicao()) {
                observador.disconnect();
            }
        });
        observador.observe(container);
    }
})();

// Seletor de data (mês em foco): usa o calendário nativo do navegador.
(function () {
    const campo = document.querySelector('.seletor-data__campo');
    const botao = document.querySelector('.seletor-data__botao');
    if (!campo || !botao) {
        return;
    }

    botao.addEventListener('click', function () {
        if (typeof campo.showPicker === 'function') {
            campo.showPicker();
        } else {
            campo.focus();
            campo.click();
        }
    });

    campo.addEventListener('change', function () {
        if (!campo.value) {
            return;
        }
        window.location.href = campo.dataset.url + '?data=' + encodeURIComponent(campo.value);
    });
})();
