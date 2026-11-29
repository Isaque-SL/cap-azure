(function () {
    const modal = document.getElementById('modal-entrar-turma');
    if (!modal) return;

    const form = modal.querySelector('#form-entrar-turma');
    const campoCodigo = form.elements.codigo;
    const erro = modal.querySelector('[data-erro]');
    const resultado = modal.querySelector('[data-resultado]');
    const nomeTurma = modal.querySelector('[data-turma-nome]');
    const descricaoTurma = modal.querySelector('[data-turma-descricao]');
    const semCalendarios = modal.querySelector('[data-sem-calendarios]');
    const listaCalendarios = modal.querySelector('[data-lista-calendarios]');
    const botaoProcurar = modal.querySelector('[data-acao="procurar"]');
    const botaoEntrar = modal.querySelector('[data-acao="entrar"]');

    // Código da turma que foi encontrada (null = ainda não procurou).
    let codigoEncontrado = null;

    function mostrarErro(mensagem) {
        erro.textContent = mensagem;
        erro.hidden = false;
    }

    function limparErro() {
        erro.textContent = '';
        erro.hidden = true;
    }

    function reiniciar() {
        form.reset();
        limparErro();
        esconderResultado();
        botaoProcurar.disabled = false;
    }

    function esconderResultado() {
        codigoEncontrado = null;
        resultado.hidden = true;
        botaoEntrar.hidden = true;
        listaCalendarios.replaceChildren();
    }

    function mostrarResultado(dados) {
        nomeTurma.textContent = dados.turma.nome;
        descricaoTurma.textContent = dados.turma.descricao;
        descricaoTurma.hidden = !dados.turma.descricao;

        listaCalendarios.replaceChildren();
        dados.calendarios.forEach((calendario) => {
            const item = document.createElement('li');
            const rotulo = document.createElement('label');
            rotulo.className = 'entrar-turma__calendario';

            const caixa = document.createElement('input');
            caixa.type = 'checkbox';
            caixa.name = 'calendarios';
            caixa.value = calendario.id;
            caixa.checked = true;

            const nome = document.createElement('span');
            nome.textContent = calendario.nome;

            rotulo.append(caixa, nome);
            item.append(rotulo);
            listaCalendarios.append(item);
        });

        semCalendarios.hidden = dados.calendarios.length > 0;
        resultado.hidden = false;
        botaoEntrar.hidden = false;
    }

    async function lerJson(resposta) {
        try {
            return await resposta.json();
        } catch (e) {
            return {};
        }
    }

    async function procurar() {
        limparErro();
        esconderResultado();

        const codigo = campoCodigo.value.trim();
        if (!codigo) {
            mostrarErro('Informe o código da turma.');
            return;
        }

        botaoProcurar.disabled = true;
        try {
            const url = `${modal.dataset.urlBuscar}?codigo=${encodeURIComponent(codigo)}`;
            const resposta = await fetch(url, {
                headers: { 'X-Requested-With': 'XMLHttpRequest' },
            });
            const dados = await lerJson(resposta);

            if (!resposta.ok) {
                mostrarErro(dados.erro || 'Não foi possível procurar a turma.');
                return;
            }

            codigoEncontrado = codigo;
            mostrarResultado(dados);
        } catch (e) {
            mostrarErro('Falha de conexão. Tente novamente.');
        } finally {
            botaoProcurar.disabled = false;
        }
    }

    async function entrar() {
        limparErro();
        botaoEntrar.disabled = true;
        try {
            const corpo = new FormData(form);
            corpo.set('codigo', codigoEncontrado);

            const resposta = await fetch(modal.dataset.urlEntrar, {
                method: 'POST',
                body: corpo,
                headers: { 'X-Requested-With': 'XMLHttpRequest' },
            });
            const dados = await lerJson(resposta);

            if (!resposta.ok) {
                mostrarErro(dados.erro || 'Não foi possível entrar na turma.');
                return;
            }

            window.location.href = dados.redirect;
        } catch (e) {
            mostrarErro('Falha de conexão. Tente novamente.');
        } finally {
            botaoEntrar.disabled = false;
        }
    }

    botaoProcurar.addEventListener('click', procurar);

    // Enter no campo do código procura; Enter com a turma encontrada entra.
    form.addEventListener('submit', (evento) => {
        evento.preventDefault();
        if (codigoEncontrado) entrar();
        else procurar();
    });

    // Mudou o código: o resultado anterior não vale mais.
    campoCodigo.addEventListener('input', () => {
        if (codigoEncontrado && campoCodigo.value.trim() !== codigoEncontrado) {
            esconderResultado();
        }
        limparErro();
    });

    modal.addEventListener('modal:aberto', () => {
        reiniciar();
        campoCodigo.focus();
    });
})();
