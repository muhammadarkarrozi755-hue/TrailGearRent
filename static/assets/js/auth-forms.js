/* Validasi sisi klien untuk halaman Login & Register (validasi utama tetap di server Django) */
(function () {
  "use strict";

  // 1. Halaman Login (#loginForm)
  const loginForm = document.getElementById("loginForm");
  if (loginForm && !loginForm.dataset.tgBound) {
    loginForm.dataset.tgBound = "1";
    const msg = document.getElementById("authMsg");
    const showLoginMsg = (text, type) => {
      if (!msg) return;
      msg.textContent = text;
      msg.className = "auth-msg show " + type;
    };

    loginForm.addEventListener("submit", (e) => {
      const user = document.getElementById("loginUser");
      const pass = document.getElementById("loginPass");
      if (!user || !pass) return;
      user.classList.remove("input-error");
      pass.classList.remove("input-error");

      if (!user.value.trim()) {
        e.preventDefault();
        user.classList.add("input-error");
        showLoginMsg("Email/Username wajib diisi.", "error");
        user.focus();
        return;
      }
      if (!pass.value) {
        e.preventDefault();
        pass.classList.add("input-error");
        showLoginMsg("Password wajib diisi.", "error");
        pass.focus();
        return;
      }
      pass.type = "password";
    });
  }

  // 2. Halaman Register (#registerForm)
  const regForm = document.getElementById("registerForm");
  if (regForm && !regForm.dataset.tgBound) {
    regForm.dataset.tgBound = "1";
    const msg = document.getElementById("authMsg");
    const firstNameEl = document.getElementById("regFirstName");
    const lastNameEl = document.getElementById("regLastName");
    const usernameEl = document.getElementById("regUsername");
    const emailEl = document.getElementById("regEmail");
    const phoneEl = document.getElementById("regPhone");
    const passEl = document.getElementById("regPass");
    const pass2El = document.getElementById("regPass2");
    const matchStatusEl = document.getElementById("pwMatchStatus");

    const SPECIAL_CHARS = "!@#$%^&*()_+-=[]{};:'\",.<>/?\\|`~";
    const COMMON_WEAK = new Set([
      "password", "password1", "password1!", "password123", "password123!",
      "p@ssword", "p@ssw0rd", "passw0rd", "qwerty123", "qwerty123!",
      "12345678", "123456789", "1234567890", "admin123", "admin123!",
      "welcome1", "welcome1!", "letmein1", "iloveyou", "abc12345",
      "trailgear", "trailgear123", "trailgear1!"
    ]);

    function hasAllowedSymbol(val) {
      for (let i = 0; i < val.length; i++) {
        if (SPECIAL_CHARS.includes(val[i])) return true;
      }
      return false;
    }

    function isNotCommonOrSimilar(val) {
      if (!val) return false;
      const lower = val.toLowerCase();
      if (/^[0-9]+$/.test(val)) return false;
      if (COMMON_WEAK.has(lower)) return false;
      const emailLocal = (emailEl && emailEl.value ? emailEl.value : "").trim().toLowerCase().split("@")[0];
      const attrs = [
        (usernameEl && usernameEl.value ? usernameEl.value : "").trim().toLowerCase(),
        (firstNameEl && firstNameEl.value ? firstNameEl.value : "").trim().toLowerCase(),
        (lastNameEl && lastNameEl.value ? lastNameEl.value : "").trim().toLowerCase(),
        emailLocal
      ];
      for (const attr of attrs) {
        if (attr.length >= 3 && lower.includes(attr)) return false;
      }
      return true;
    }

    function setReqState(key, met, warn) {
      const li = document.querySelector(`.pw-req-item[data-req="${key}"]`);
      if (!li) return;
      li.classList.toggle("is-met", Boolean(met));
      li.classList.toggle("is-warn", Boolean(warn && !met));
      const mark = li.querySelector(".req-mark");
      if (mark) mark.textContent = met ? "\u2713" : "\u25cb";
    }

    function updatePasswordFeedback() {
      if (!passEl || !pass2El || !matchStatusEl) return;
      const val = passEl.value || "";
      const conf = pass2El.value || "";
      const hasInput = val.length > 0;

      setReqState("length", val.length >= 8 && val.length <= 128, false);
      setReqState("upper", /[A-Z]/.test(val), false);
      setReqState("lower", /[a-z]/.test(val), false);
      setReqState("digit", /[0-9]/.test(val), false);
      setReqState("symbol", hasAllowedSymbol(val), false);
      setReqState("strength", hasInput && isNotCommonOrSimilar(val), hasInput && !isNotCommonOrSimilar(val));

      const markEl = matchStatusEl.querySelector(".req-mark");
      const textEl = matchStatusEl.querySelector(".match-text");
      if (!conf && !val) {
        matchStatusEl.classList.remove("is-match", "is-mismatch");
        if (markEl) markEl.textContent = "\u25cb";
        if (textEl) textEl.textContent = "Password belum cocok";
      } else if (conf && val === conf) {
        matchStatusEl.classList.add("is-match");
        matchStatusEl.classList.remove("is-mismatch");
        if (markEl) markEl.textContent = "\u2713";
        if (textEl) textEl.textContent = "Password cocok";
      } else {
        matchStatusEl.classList.remove("is-match");
        matchStatusEl.classList.toggle("is-mismatch", conf.length > 0);
        if (markEl) markEl.textContent = "\u25cb";
        if (textEl) textEl.textContent = "Password belum cocok";
      }
    }

    [passEl, pass2El, usernameEl, firstNameEl, lastNameEl, emailEl].forEach((el) => {
      if (el) el.addEventListener("input", updatePasswordFeedback);
    });
    updatePasswordFeedback();

    function showRegMsg(text, type) {
      if (!msg) return;
      msg.textContent = text;
      msg.className = "auth-msg show " + type;
    }

    function errFocus(id) {
      const el = document.getElementById(id);
      if (el) {
        el.classList.add("input-error");
        el.focus();
      }
      return el;
    }

    regForm.addEventListener("submit", (e) => {
      [firstNameEl, lastNameEl, usernameEl, emailEl, phoneEl, passEl, pass2El].forEach((el) => {
        if (el) el.classList.remove("input-error");
      });

      const uVal = (usernameEl ? usernameEl.value : "").trim();
      const eVal = (emailEl ? emailEl.value : "").trim();
      const pVal = (phoneEl ? phoneEl.value : "").trim();
      const pw = passEl ? passEl.value : "";
      const pw2 = pass2El ? pass2El.value : "";

      if (!uVal || uVal.length < 3) { e.preventDefault(); errFocus("regUsername"); showRegMsg("Username minimal 3 karakter.", "error"); return; }
      if (!/^[A-Za-z0-9_]+$/.test(uVal)) { e.preventDefault(); errFocus("regUsername"); showRegMsg("Username hanya boleh huruf, angka, dan underscore.", "error"); return; }
      if (!eVal) { e.preventDefault(); errFocus("regEmail"); showRegMsg("Email wajib diisi.", "error"); return; }
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(eVal)) { e.preventDefault(); errFocus("regEmail"); showRegMsg("Format email tidak valid.", "error"); return; }
      if (pVal && !/^\+?[0-9][0-9\s\-()]{6,19}$/.test(pVal)) { e.preventDefault(); errFocus("regPhone"); showRegMsg("Nomor telepon tidak valid.", "error"); return; }
      if (!pw) { e.preventDefault(); errFocus("regPass"); showRegMsg("Password wajib diisi.", "error"); return; }
      if (pw.length < 8) { e.preventDefault(); errFocus("regPass"); showRegMsg("Password minimal 8 karakter.", "error"); return; }
      if (pw.length > 128) { e.preventDefault(); errFocus("regPass"); showRegMsg("Password maksimal 128 karakter.", "error"); return; }
      if (!/[a-z]/.test(pw)) { e.preventDefault(); errFocus("regPass"); showRegMsg("Password harus mengandung huruf kecil.", "error"); return; }
      if (!/[A-Z]/.test(pw)) { e.preventDefault(); errFocus("regPass"); showRegMsg("Password harus mengandung huruf kapital.", "error"); return; }
      if (!/[0-9]/.test(pw)) { e.preventDefault(); errFocus("regPass"); showRegMsg("Password harus mengandung angka.", "error"); return; }
      if (!hasAllowedSymbol(pw)) { e.preventDefault(); errFocus("regPass"); showRegMsg("Password harus mengandung minimal satu simbol.", "error"); return; }
      if (pw !== pw2) { e.preventDefault(); errFocus("regPass2"); showRegMsg("Konfirmasi password tidak cocok.", "error"); return; }
      passEl.type = "password";
      pass2El.type = "password";
    });
  }
})();
