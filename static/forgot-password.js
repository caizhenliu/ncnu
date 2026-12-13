/* =========================================================
   忘記密碼提示：登入表單的「忘記密碼？」按下後跳出說明視窗
   用法：<button type="button" class="forgot-password-link" onclick="showForgotPassword()">忘記密碼？</button>
   ========================================================= */
(function () {
    let overlay = null;
    let lastFocus = null;

    function close() {
        if (!overlay) return;
        overlay.classList.add('is-leaving');
        const el = overlay;
        overlay = null;
        setTimeout(() => el.remove(), 200);
        document.removeEventListener('keydown', onKey);
        if (lastFocus && lastFocus.isConnected) lastFocus.focus();
    }

    function onKey(event) {
        if (event.key === 'Escape') close();
    }

    function showForgotPassword() {
        if (overlay) return;
        lastFocus = document.activeElement;

        overlay = document.createElement('div');
        overlay.className = 'forgot-overlay';
        overlay.innerHTML = `
            <div class="forgot-dialog" role="alertdialog" aria-modal="true"
                 aria-labelledby="forgotTitle" aria-describedby="forgotDesc">
                <div class="forgot-icon"><i class="ic ic-lock ic-only" aria-hidden="true"></i></div>
                <h3 id="forgotTitle">忘記密碼</h3>
                <p id="forgotDesc">
                    請至<strong>行政大樓</strong>，找負責人<strong>劉承軒</strong>協助變更密碼。
                </p>
                <button type="button" class="forgot-ok">我知道了</button>
            </div>`;
        overlay.addEventListener('click', event => {
            if (event.target === overlay) close();
        });
        overlay.querySelector('.forgot-ok').addEventListener('click', close);
        document.body.appendChild(overlay);
        document.addEventListener('keydown', onKey);
        overlay.querySelector('.forgot-ok').focus();
    }

    window.showForgotPassword = showForgotPassword;
})();
