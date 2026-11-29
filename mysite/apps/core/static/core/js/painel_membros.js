// Menu de ações (3 pontinhos) de cada membro no painel de membros.
(function () {
    const painel = document.getElementById('painel-membros');
    if (!painel) return;

    function fecharMenus() {
        painel.querySelectorAll('.membro__menu').forEach((menu) => { menu.hidden = true; });
        painel.querySelectorAll('.membro__menu-botao').forEach((botao) => {
            botao.setAttribute('aria-expanded', 'false');
        });
    }

    document.addEventListener('click', (evento) => {
        const botao = evento.target.closest('.membro__menu-botao');

        if (botao && painel.contains(botao)) {
            const menu = botao.parentElement.querySelector('.membro__menu');
            const vaiAbrir = menu.hidden;
            fecharMenus();
            menu.hidden = !vaiAbrir;
            botao.setAttribute('aria-expanded', String(vaiAbrir));
            return;
        }

        // Clique em qualquer outro lugar (inclusive num item do menu) fecha os menus.
        fecharMenus();
    });

    document.addEventListener('keydown', (evento) => {
        if (evento.key === 'Escape') fecharMenus();
    });
})();
