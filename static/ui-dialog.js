(() => {
    const noticeQueue = [];
    let noticeReturnFocus = null;
    let confirmResolver = null;
    let confirmReturnFocus = null;

    function ensureStylesAndDom() {
        if (!document.body) return null;

        let noticeModal = document.getElementById('uiNoticeModal');
        if (!noticeModal) {
            noticeModal = document.createElement('div');
            noticeModal.id = 'uiNoticeModal';
            noticeModal.className = 'ui-dialog-overlay ui-notice-overlay';
            noticeModal.setAttribute('aria-hidden', 'true');
            noticeModal.innerHTML = `
                <section class="ui-dialog-card" role="alertdialog" aria-modal="true" aria-labelledby="uiNoticeTitle" aria-describedby="uiNoticeMessage">
                    <h2 id="uiNoticeTitle">提示</h2>
                    <div id="uiNoticeMessage" class="ui-dialog-message" aria-live="assertive"></div>
                    <div class="ui-dialog-actions">
                        <button type="button" id="uiNoticeCloseButton">確定</button>
                    </div>
                </section>
            `;
            noticeModal.addEventListener('click', event => {
                if (event.target === noticeModal) closeNotice();
            });
            noticeModal.querySelector('#uiNoticeCloseButton').addEventListener('click', closeNotice);
            document.body.appendChild(noticeModal);
        }

        let confirmModal = document.getElementById('uiConfirmModal');
        if (!confirmModal) {
            confirmModal = document.createElement('div');
            confirmModal.id = 'uiConfirmModal';
            confirmModal.className = 'ui-dialog-overlay ui-confirm-overlay';
            confirmModal.setAttribute('aria-hidden', 'true');
            confirmModal.innerHTML = `
                <section class="ui-dialog-card" role="alertdialog" aria-modal="true" aria-labelledby="uiConfirmTitle" aria-describedby="uiConfirmMessage">
                    <h2 id="uiConfirmTitle">請確認</h2>
                    <div id="uiConfirmMessage" class="ui-dialog-message"></div>
                    <div class="ui-dialog-actions">
                        <button type="button" id="uiConfirmCancelButton" class="btn-secondary">取消</button>
                        <button type="button" id="uiConfirmAcceptButton" class="btn-danger">確認</button>
                    </div>
                </section>
            `;
            confirmModal.addEventListener('click', event => {
                if (event.target === confirmModal) closeConfirm(false);
            });
            confirmModal.querySelector('#uiConfirmCancelButton').addEventListener('click', () => closeConfirm(false));
            confirmModal.querySelector('#uiConfirmAcceptButton').addEventListener('click', () => closeConfirm(true));
            document.body.appendChild(confirmModal);
        }

        return { noticeModal, confirmModal };
    }

    function renderMessage(container, rawMessage) {
        const lines = String(rawMessage ?? '')
            .split('\n')
            .map(line => line.trim())
            .filter(Boolean);
        container.replaceChildren();
        if (lines.length === 0) {
            const p = document.createElement('p');
            p.className = 'ui-dialog-summary';
            container.appendChild(p);
            return;
        }
        lines.forEach((line, index) => {
            const p = document.createElement('p');
            p.className = index === 0 ? 'ui-dialog-summary' : 'ui-dialog-line';
            p.textContent = line;
            container.appendChild(p);
        });
    }

    function displayNextNotice() {
        const dom = ensureStylesAndDom();
        if (!dom || noticeQueue.length === 0) return;
        const next = noticeQueue.shift();
        document.getElementById('uiNoticeTitle').textContent = next.title;
        renderMessage(document.getElementById('uiNoticeMessage'), next.message);
        dom.noticeModal.classList.add('is-open');
        dom.noticeModal.setAttribute('aria-hidden', 'false');
        document.getElementById('uiNoticeCloseButton').focus();
    }

    function closeNotice() {
        const modal = document.getElementById('uiNoticeModal');
        if (!modal || !modal.classList.contains('is-open')) return;
        if (noticeQueue.length > 0) {
            displayNextNotice();
            return;
        }
        modal.classList.remove('is-open');
        modal.setAttribute('aria-hidden', 'true');
        if (noticeReturnFocus?.isConnected) {
            noticeReturnFocus.focus();
        }
        noticeReturnFocus = null;
    }

    function showUiNotice(message, title = '提示') {
        const run = () => {
            const dom = ensureStylesAndDom();
            if (!dom) return;
            if (!dom.noticeModal.classList.contains('is-open')) {
                noticeReturnFocus = document.activeElement;
            }
            noticeQueue.push({
                message: String(message ?? ''),
                title: String(title || '提示')
            });
            if (!dom.noticeModal.classList.contains('is-open')) {
                displayNextNotice();
            }
        };
        if (document.body) {
            run();
        } else {
            document.addEventListener('DOMContentLoaded', run, { once: true });
        }
    }

    function closeConfirm(confirmed) {
        const modal = document.getElementById('uiConfirmModal');
        if (modal) {
            modal.classList.remove('is-open');
            modal.setAttribute('aria-hidden', 'true');
        }
        if (confirmReturnFocus?.isConnected) {
            confirmReturnFocus.focus();
        }
        confirmReturnFocus = null;
        if (confirmResolver) {
            const resolve = confirmResolver;
            confirmResolver = null;
            resolve(Boolean(confirmed));
        }
    }

    function showUiConfirm(message, optionsOrTitle = '請確認') {
        const opts = typeof optionsOrTitle === 'string'
            ? { title: optionsOrTitle }
            : (optionsOrTitle || {});
        const title = String(opts.title || '請確認');
        const text = String(message ?? '');
        const isDanger = opts.danger ?? (title.includes('刪除') || text.includes('刪除'));

        return new Promise(resolve => {
            const open = () => {
                const dom = ensureStylesAndDom();
                if (!dom) {
                    resolve(false);
                    return;
                }
                if (confirmResolver) {
                    confirmResolver(false);
                }
                confirmReturnFocus = document.activeElement;
                confirmResolver = resolve;

                document.getElementById('uiConfirmTitle').textContent = title;
                renderMessage(document.getElementById('uiConfirmMessage'), text);

                const cancelBtn = document.getElementById('uiConfirmCancelButton');
                cancelBtn.textContent = opts.cancelText || '取消';

                const acceptBtn = document.getElementById('uiConfirmAcceptButton');
                acceptBtn.textContent = opts.confirmText || (isDanger ? '確認刪除' : '確認');
                acceptBtn.className = isDanger ? 'btn-danger' : 'btn-approve';

                dom.confirmModal.classList.add('is-open');
                dom.confirmModal.setAttribute('aria-hidden', 'false');
                acceptBtn.focus();
            };

            if (document.body) {
                open();
            } else {
                document.addEventListener('DOMContentLoaded', open, { once: true });
            }
        });
    }

    document.addEventListener('keydown', event => {
        if (event.key !== 'Escape') return;
        const noticeModal = document.getElementById('uiNoticeModal');
        if (noticeModal?.classList.contains('is-open')) {
            closeNotice();
            return;
        }
        const confirmModal = document.getElementById('uiConfirmModal');
        if (confirmModal?.classList.contains('is-open')) {
            closeConfirm(false);
        }
    });

    window.showUiNotice = showUiNotice;
    window.showUiConfirm = showUiConfirm;
    window.alert = showUiNotice;
})();
