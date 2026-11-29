document.addEventListener('DOMContentLoaded', function () {
    const createModal = document.getElementById('eventModal');
    const addEventButtons =
        document.querySelectorAll('.botao-criar-evento');
    const cancelButtons =
        document.querySelectorAll('.botao-cancelar-evento');
    const closeButtons =
        document.querySelectorAll('.modal .close');
    function showModal(modal) {
        if (modal) {
            modal.style.display = 'flex';
        }

    }


    function hideModal(modal) {

        if (modal) {
            modal.style.display = 'none';
        }

    }


    function closeAllModals() {
        hideModal(createModal);
    }

    function openCreateModal() {
        if (!createModal) {
            return;
        }
        const form = createModal.querySelector('form');
        if (form) {
            form.reset();
            preencherValoresPadrao(form);
            limparErro();
        }
        showModal(createModal);
        const campoTitulo = createModal.querySelector('#titulo');
        if (campoTitulo) {
            campoTitulo.focus();
        }
    }

    const DURACAO_PADRAO = 30;
    const DURACAO_MINIMA = 5;

    function doisDigitos(numero) {
        return String(numero).padStart(2, '0');
    }

    function formatarHorario(minutosDoDia) {
        return `${doisDigitos(Math.floor(minutosDoDia / 60))}:${doisDigitos(minutosDoDia % 60)}`;
    }

    // Título vazio, data de hoje, início = agora arredondado para cima
    // (múltiplo de 5 min) e fim = início + 30 min. Se não houver 30 min de
    // margem até o fim do dia, o evento padrão fica em 00:00 do dia seguinte.
    function preencherValoresPadrao(form) {
        const agora = new Date();
        let inicio = Math.ceil((agora.getHours() * 60 + agora.getMinutes() + agora.getSeconds() / 60) / 5) * 5;
        const data = new Date(agora.getFullYear(), agora.getMonth(), agora.getDate());
        if (inicio + DURACAO_PADRAO >= 24 * 60) {
            data.setDate(data.getDate() + 1);
            inicio = 0;
        }
        const fim = inicio + DURACAO_PADRAO;

        form.querySelector('#titulo').value = '';
        form.querySelector('#data').value =
            `${data.getFullYear()}-${doisDigitos(data.getMonth() + 1)}-${doisDigitos(data.getDate())}`;
        form.querySelector('#inicio').value = formatarHorario(inicio);
        form.querySelector('#fim').value = formatarHorario(fim);
        form.querySelector('#descricao').value = '';
        form.querySelector('#criar-evento-next').value =
            window.location.pathname + window.location.search;
    }

    window.openCreateModal = openCreateModal;

    // ----- Validação do formulário de criar evento -----
    const formCriar = createModal ? createModal.querySelector('form') : null;
    const mensagemErro = createModal ? createModal.querySelector('#erro-criar-evento') : null;

    function minutosDoCampo(valor) {
        const [hora, minuto] = valor.split(':').map(Number);
        return hora * 60 + minuto;
    }

    // Devolve a mensagem de erro (ou '' se estiver tudo certo) e o campo com problema.
    function validarEvento(form) {
        const titulo = form.querySelector('#titulo');
        const inicio = form.querySelector('#inicio');
        const fim = form.querySelector('#fim');

        if (!titulo.value.trim()) {
            return { campo: titulo, texto: 'Informe o título do evento.' };
        }
        if (titulo.value.length > 100) {
            return { campo: titulo, texto: 'O título pode ter no máximo 100 caracteres.' };
        }
        if (!inicio.value || !fim.value) {
            return { campo: inicio.value ? fim : inicio, texto: 'Informe o horário de início e de término.' };
        }

        // Data única: o evento sempre começa e termina no mesmo dia.
        const duracao = minutosDoCampo(fim.value) - minutosDoCampo(inicio.value);
        if (duracao <= 0) {
            return { campo: fim, texto: 'O horário final deve ser depois do horário inicial.' };
        }
        if (duracao < DURACAO_MINIMA) {
            return { campo: fim, texto: 'O evento deve durar pelo menos 5 minutos.' };
        }
        return null;
    }

    function limparErro() {
        if (mensagemErro) {
            mensagemErro.hidden = true;
            mensagemErro.textContent = '';
        }
    }

    if (formCriar && mensagemErro) {
        formCriar.addEventListener('submit', function (event) {
            const erro = validarEvento(formCriar);
            if (erro) {
                event.preventDefault();
                mensagemErro.textContent = erro.texto;
                mensagemErro.hidden = false;
                erro.campo.focus();
            }
        });
        formCriar.addEventListener('input', limparErro);
    }

    addEventButtons.forEach(function (button) {
        button.addEventListener('click', function (event) {
            event.preventDefault();
            openCreateModal();
        });
    });

    cancelButtons.forEach(function (button) {
        button.addEventListener('click', closeAllModals);
    });

    closeButtons.forEach(function (button) {
        button.addEventListener('click', closeAllModals);
    });

    window.addEventListener('click', function (event) {
        if (event.target === createModal) {
            hideModal(createModal);
        }
    });

    function posicionarEventos() {
        const eventos =
            document.querySelectorAll('.evento-calendario');
        const colunas =
            document.querySelectorAll(
                '.colunas-datas > div'
            );
        const grade =
            document.querySelector('.grade-eventos');
        if (!eventos.length) {
            return;
        }
        if (!colunas.length) {
            return;
        }
        if (!grade) {
            return;
        }
        const alturaGrade =
            grade.clientHeight;
        const minutosDoDia =
            24 * 60;


        eventos.forEach(function (evento) {
            const data =
                evento.dataset.data;
            const inicio =
                evento.dataset.inicio;
            const fim =
                evento.dataset.fim;
            if (!data || !inicio || !fim) {
                return;
            }
            const coluna =
                Array.from(colunas).find(function (coluna) {

                    return coluna.dataset.data === data;

                });
            if (!coluna) {
                return;
            }
            const partesInicio =
                inicio.split(':');
            const partesFim =
                fim.split(':');
            const horaInicio =
                Number(partesInicio[0]);
            const minutoInicio =
                Number(partesInicio[1]);
            const horaFim =
                Number(partesFim[0]);
            const minutoFim =
                Number(partesFim[1]);
            const inicioEmMinutos =
                horaInicio * 60 + minutoInicio;
            const fimEmMinutos =
                horaFim * 60 + minutoFim;
            const top =
                (inicioEmMinutos / minutosDoDia)
                * alturaGrade;
            const height =
                ((fimEmMinutos - inicioEmMinutos)
                / minutosDoDia)
                * alturaGrade;
            evento.style.top =
                `${top}px`;
            evento.style.height =
                `${height}px`;
            evento.style.left =
                `${coluna.offsetLeft + 4}px`;
            evento.style.width =
                `${coluna.offsetWidth - 8}px`;

        });

    }
    posicionarEventos();
    window.addEventListener(
        'resize',
        posicionarEventos
    );

    destacarEventoCriado();

    // Rola a grade só se o evento não estiver confortavelmente visível
    // (longe das bordas) e então o deixa no centro da área visível.
    function centralizarEvento(evento) {
        const container = evento.closest('.scroll-container');
        if (!container) {
            evento.scrollIntoView({ block: 'center', inline: 'center' });
            return;
        }

        const caixaContainer = container.getBoundingClientRect();
        const caixaEvento = evento.getBoundingClientRect();
        const margemY = caixaContainer.height * 0.25;
        const margemX = caixaContainer.width * 0.1;

        const visivelNaVertical =
            caixaEvento.top >= caixaContainer.top + margemY &&
            caixaEvento.bottom <= caixaContainer.bottom - margemY;
        const visivelNaHorizontal =
            caixaEvento.left >= caixaContainer.left + margemX &&
            caixaEvento.right <= caixaContainer.right - margemX;

        if (visivelNaVertical && visivelNaHorizontal) {
            return;
        }

        const top = container.scrollTop
            + (caixaEvento.top - caixaContainer.top)
            - (caixaContainer.height - caixaEvento.height) / 2;
        const left = container.scrollLeft
            + (caixaEvento.left - caixaContainer.left)
            - (caixaContainer.width - caixaEvento.width) / 2;

        container.scrollTo({
            top: visivelNaVertical ? container.scrollTop : Math.max(top, 0),
            left: visivelNaHorizontal ? container.scrollLeft : Math.max(left, 0),
        });
    }

    // Destaca o evento recém-criado (?destacar=<id>): rola até centralizá-lo
    // só se necessário e o realça por alguns segundos.
    function destacarEventoCriado() {
        const parametros = new URLSearchParams(window.location.search);
        const idEvento = parametros.get('destacar');
        if (!idEvento) {
            return;
        }

        parametros.delete('destacar');
        const consulta = parametros.toString();
        window.history.replaceState(
            null,
            '',
            window.location.pathname + (consulta ? `?${consulta}` : '') + window.location.hash
        );

        const evento = document.querySelector(
            `.evento-calendario[data-evento-id="${CSS.escape(idEvento)}"]`
        );
        if (!evento) {
            return;
        }

        centralizarEvento(evento);
        evento.classList.add('evento-calendario--destacado');
        window.setTimeout(function () {
            evento.classList.remove('evento-calendario--destacado');
        }, 3600);
    }


});

/* =========================================
MODAL CRIAR EVENTO > SELECIONAR CALENDÁRIO
========================================= */
const botaoSelecionarCalendario = document.querySelector('.calendario-selecionado')
const calendarioSelecionado = document.querySelector('.opcao-calendario.selecionado')
const divOpcoesCalendario = document.querySelector('.opcoes-calendario')
const listaOpcoesCalendario = document.querySelectorAll('.opcoes-calendario .opcao-calendario')
const inputHidden = document.querySelector('#id-calendario')

botaoSelecionarCalendario.addEventListener('click', () => {
    divOpcoesCalendario.classList.toggle('oculto')
})

listaOpcoesCalendario.forEach((opcao) => {
    opcao.addEventListener('click', () => {
        // Preserva o ícone de seta do botão
        const iconeSeta = calendarioSelecionado.querySelector('.icone-abrir-opcoes-calendarios').outerHTML
        
        const conteudoNovo = opcao.children[0].outerHTML + opcao.children[1].outerHTML

        calendarioSelecionado.innerHTML = conteudoNovo + iconeSeta

        console.log(inputHidden)
        inputHidden.value = opcao.dataset.idCalendario
        console.log(inputHidden)

        divOpcoesCalendario.classList.add('oculto')
    })
})