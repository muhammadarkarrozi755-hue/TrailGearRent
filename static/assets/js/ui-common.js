/* TrailGear Rent — UI Umum, Navigasi, Aksesibilitas & Handler Deklaratif (CSP strict) */
(function () {
  "use strict";

  // 1. Dropdown kategori (desktop hover, mobile/touch click)
  const kategoriItem = document.getElementById("kategoriItem");
  if (kategoriItem && !kategoriItem.dataset.tgBound) {
    kategoriItem.dataset.tgBound = "1";
    const katLink = kategoriItem.querySelector(".nav-link");
    kategoriItem.addEventListener("mouseenter", () => {
      if (window.innerWidth > 991) kategoriItem.classList.add("open");
    });
    kategoriItem.addEventListener("mouseleave", () => {
      if (window.innerWidth > 991) kategoriItem.classList.remove("open");
    });
    if (katLink) {
      katLink.addEventListener("click", (e) => {
        if (window.innerWidth <= 991) {
          e.preventDefault();
          kategoriItem.classList.toggle("open");
        }
      });
    }
    document.addEventListener("click", (e) => {
      if (!kategoriItem.contains(e.target)) {
        kategoriItem.classList.remove("open");
      }
    });
  }

  // 2. Hamburger menu (mobile)
  const hamburger = document.getElementById("hamburger");
  const mainNav = document.getElementById("mainNav");
  if (hamburger && mainNav && !hamburger.dataset.tgBound) {
    hamburger.dataset.tgBound = "1";
    hamburger.addEventListener("click", (e) => {
      e.stopPropagation();
      mainNav.classList.toggle("open");
    });
    document.addEventListener("click", (e) => {
      if (!mainNav.contains(e.target) && e.target !== hamburger) {
        mainNav.classList.remove("open");
      }
    });
  }

  // 3. Dropdown akun (desktop hover + klik toggle untuk touch/keyboard)
  const accountItem = document.getElementById("accountItem");
  if (accountItem && !accountItem.dataset.tgBound) {
    accountItem.dataset.tgBound = "1";
    const toggle = document.getElementById("accountToggle");
    const openAcc = () => {
      accountItem.classList.add("open");
      if (toggle) toggle.setAttribute("aria-expanded", "true");
    };
    const closeAcc = () => {
      accountItem.classList.remove("open");
      if (toggle) toggle.setAttribute("aria-expanded", "false");
    };
    accountItem.addEventListener("mouseenter", () => {
      if (window.innerWidth > 991) openAcc();
    });
    accountItem.addEventListener("mouseleave", () => {
      if (window.innerWidth > 991) closeAcc();
    });
    if (toggle) {
      toggle.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        accountItem.classList.contains("open") ? closeAcc() : openAcc();
      });
    }
    document.addEventListener("click", (e) => {
      if (!accountItem.contains(e.target)) closeAcc();
    });
  }

  // 4. Sidebar mobile dashboard (admin & kasir)
  const dashToggle = document.getElementById("dashToggle");
  const dashSide = document.getElementById("dashSide");
  const dashOverlay = document.getElementById("dashOverlay");
  if (dashToggle && dashSide && !dashToggle.dataset.tgBound) {
    dashToggle.dataset.tgBound = "1";
    dashToggle.addEventListener("click", () => {
      dashSide.classList.toggle("open");
      if (dashOverlay) dashOverlay.classList.toggle("show");
    });
  }
  if (dashOverlay && !dashOverlay.dataset.tgBound) {
    dashOverlay.dataset.tgBound = "1";
    dashOverlay.addEventListener("click", () => {
      if (dashSide) dashSide.classList.remove("open");
      dashOverlay.classList.remove("show");
    });
  }

  // 5. Pencarian tabel sisi klien
  const tableSearch = document.getElementById("tableSearch");
  if (tableSearch && !tableSearch.dataset.tgBound) {
    tableSearch.dataset.tgBound = "1";
    tableSearch.addEventListener("input", () => {
      const q = tableSearch.value.trim().toLowerCase();
      document.querySelectorAll("[data-search]").forEach((row) => {
        row.hidden = q !== "" && !(row.dataset.search || "").includes(q);
      });
    });
  }

  // 6. Tab filter status (transaksi & dashboard kasir)
  document.querySelectorAll(".dash-tabs [data-filter]").forEach((tab) => {
    if (tab.dataset.tgBound) return;
    tab.dataset.tgBound = "1";
    tab.addEventListener("click", () => {
      const group = tab.closest(".dash-tabs") || document;
      group.querySelectorAll("[data-filter]").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      const want = tab.dataset.filter;
      document.querySelectorAll("[data-status]").forEach((row) => {
        row.hidden = want !== "all" && row.dataset.status !== want;
      });
    });
  });

  // 7. Toggle lihat / sembunyikan password & reset sebelum submit
  document.querySelectorAll("[data-pass-toggle]").forEach((btn) => {
    if (btn.dataset.tgBound) return;
    btn.dataset.tgBound = "1";
    btn.addEventListener("click", () => {
      const wrap = btn.closest(".auth-input, .pass-field");
      const input = wrap ? wrap.querySelector("input") : null;
      if (!input) return;
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.classList.toggle("is-visible", show);
      btn.setAttribute("aria-pressed", show ? "true" : "false");
      btn.setAttribute("aria-label", show ? "Sembunyikan password" : "Tampilkan password");
      btn.setAttribute("title", show ? "Sembunyikan password" : "Tampilkan password");
      const eye = btn.querySelector(".icon-eye");
      const eyeOff = btn.querySelector(".icon-eye-off");
      if (eye && eyeOff) {
        eye.hidden = !show;
        eye.style.display = show ? "block" : "none";
        eyeOff.hidden = show;
        eyeOff.style.display = show ? "none" : "block";
      }
    });
  });

  const passwordForm = document.getElementById("passwordForm");
  if (passwordForm && !passwordForm.dataset.tgBound) {
    passwordForm.dataset.tgBound = "1";
    passwordForm.addEventListener("submit", () => {
      passwordForm.querySelectorAll(".pass-field input, .auth-input.has-pass-toggle input").forEach((el) => {
        el.type = "password";
      });
    });
  }

  // 8. Toast global & auto-hide flash messages di settings
  let toastTimer;
  function showToast(text) {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = text;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
  }
  window.showToast = showToast;

  if (document.body && document.body.hasAttribute("data-auto-hide-msg")) {
    setTimeout(() => {
      document.querySelectorAll(".page-msg").forEach((el) => el.remove());
    }, 4000);
  }

  // 9. Delegasi deklaratif pengganti inline onclick/onchange/onsubmit
  if (!document.documentElement.dataset.tgDocBound) {
    document.documentElement.dataset.tgDocBound = "1";

    document.addEventListener("click", (e) => {
      const dismissBtn = e.target.closest("[data-dismiss-parent]");
      if (dismissBtn && dismissBtn.parentElement) {
        dismissBtn.parentElement.remove();
        return;
      }

      const printBtn = e.target.closest("[data-print-page]");
      if (printBtn) {
        window.print();
        return;
      }

      const navBtn = e.target.closest("[data-nav-href]");
      if (navBtn) {
        const href = navBtn.dataset.navHref || "";
        if (/^\/(?![/\\])/.test(href) && !href.includes("\\")) {
          try {
            const parsed = new URL(href, window.location.origin);
            if (parsed.origin === window.location.origin) {
              window.location.href = parsed.pathname + parsed.search + parsed.hash;
            }
          } catch (err) {
            // Abaikan URL tidak valid
          }
        }
      }
    });

    document.addEventListener("change", (e) => {
      const toggleEl = e.target.closest("[data-toggle-target]");
      if (toggleEl) {
        const target = document.getElementById(toggleEl.dataset.toggleTarget || "");
        if (target) {
          target.hidden = toggleEl.value !== (toggleEl.dataset.toggleWhen || "");
        }
      }

      const autoEl = e.target.closest("[data-auto-submit]");
      if (autoEl && autoEl.form) {
        if (typeof autoEl.form.requestSubmit === "function") {
          autoEl.form.requestSubmit();
        } else {
          autoEl.form.submit();
        }
      }
    });

    // Jalankan confirm/prompt secara sinkron sebelum loader.js mengecek defaultPrevented
    document.addEventListener("submit", (e) => {
      const form = e.target;
      if (!form || form.nodeType !== 1) return;

      const confirmMsg = form.dataset.confirm;
      if (confirmMsg && !window.confirm(confirmMsg)) {
        e.preventDefault();
        return;
      }

      const promptMsg = form.dataset.promptReason;
      if (promptMsg) {
        const def = form.dataset.promptDefault || "";
        const reason = window.prompt(promptMsg, def);
        if (reason === null) {
          e.preventDefault();
          return;
        }
        const hidden = form.querySelector('input[name="reason"]');
        if (hidden) hidden.value = reason;
      }
    });
  }
})();
