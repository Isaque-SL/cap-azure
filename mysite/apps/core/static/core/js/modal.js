/*
 * Comportamento base dos modais do CAP (<dialog class="cap-modal">).
 *
 * Marcação:
 *   <button data-abrir-modal="id-do-modal">Abrir</button>
 *   <button data-fechar-modal>Fechar</button>   (dentro do modal)
 *
 * API global:
 *   Modal.abrir('id-do-modal')   Modal.fechar('id-do-modal')
 *
 * Eventos disparados no <dialog> (com bubbles):
 *   'modal:aberto'  e  'modal:fechado'
 *
 * Só atua em <dialog class="cap-modal">; os modais antigos do projeto
 * continuam com seus próprios scripts.
 */
(function () {
    const SELETOR = 'dialog.cap-modal';

    function obter(modal) {
        const elemento = typeof modal === 'string' ? document.getElementById(modal) : modal;
        return elemento && elemento.matches(SELETOR) ? elemento : null;
    }

    function abrir(modal) {
        const dialog = obter(modal);
        if (!dialog || dialog.open) return;
        dialog.showModal();
        dialog.dispatchEvent(new CustomEvent('modal:aberto', { bubbles: true }));
    }

    function fechar(modal) {
        const dialog = obter(modal);
        if (dialog && dialog.open) dialog.close();
    }

    // O evento 'close' não propaga, por isso usamos captura.
    document.addEventListener('close', (evento) => {
        if (evento.target.matches?.(SELETOR)) {
            evento.target.dispatchEvent(new CustomEvent('modal:fechado', { bubbles: true }));
        }
    }, true);

    // Evita fechar ao selecionar texto e soltar o mouse fora do modal.
    let mousedownNoFundo = false;
    document.addEventListener('mousedown', (evento) => {
        mousedownNoFundo = evento.target.matches?.(SELETOR) ?? false;
    });

    document.addEventListener('click', (evento) => {
        const abridor = evento.target.closest('[data-abrir-modal]');
        if (abridor && obter(abridor.dataset.abrirModal)) {
            evento.preventDefault();
            abrir(abridor.dataset.abrirModal);
            return;
        }

        const fechador = evento.target.closest('[data-fechar-modal]');
        if (fechador) {
            const dialog = fechador.closest(SELETOR);
            if (dialog) {
                evento.preventDefault();
                fechar(dialog);
                return;
            }
        }

        // Clique no fundo escuro: o alvo é o próprio <dialog>.
        if (evento.target.matches?.(SELETOR) && mousedownNoFundo) {
            fechar(evento.target);
        }
    });

    window.Modal = { abrir, fechar };
})();
