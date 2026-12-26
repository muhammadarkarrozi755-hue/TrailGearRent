/* Kalkulasi pratinjau denda keterlambatan & kerusakan saat inspeksi pengembalian */
(function () {
  "use strict";

  const form = document.getElementById("returnForm");
  if (!form || form.dataset.tgBound) return;
  form.dataset.tgBound = "1";

  const daily = parseInt(form.dataset.daily || "0", 10);
  const plan = new Date(form.dataset.plan + "T00:00:00");
  const dateInputId = form.dataset.dateInputId || "id_actual_return_date";
  const dateInput = document.getElementById(dateInputId);
  const sumOverdue = document.getElementById("sumOverdue");
  const sumDamage = document.getElementById("sumDamage");
  const sumTotal = document.getElementById("sumTotal");
  const fmt = (n) => "Rp " + n.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  const badges = document.querySelectorAll(".rt-inspect-badge .rt-pill");

  function damageSum() {
    let total = 0;
    form.querySelectorAll("input[name^='damage_']").forEach((el) => {
      total += Math.max(0, parseInt(el.value || "0", 10) || 0);
    });
    return total;
  }

  function recalc() {
    let overdue = 0;
    let diffDays = 0;
    if (dateInput && dateInput.value) {
      const d = new Date(dateInput.value + "T00:00:00");
      diffDays = Math.floor((d - plan) / 86400000);
      overdue = diffDays > 0 ? diffDays * daily : 0;
    }
    const damage = damageSum();
    if (sumOverdue) sumOverdue.textContent = fmt(overdue);
    if (sumDamage) sumDamage.textContent = fmt(damage);
    if (sumTotal) sumTotal.textContent = fmt(overdue + damage);
    if (badges.length) {
      badges[0].textContent = diffDays > 0 ? `Terlambat ${diffDays} hari (Denda ${fmt(overdue)})` : "Tepat Waktu";
      badges[0].classList.toggle("inspect-late", diffDays > 0);
      badges[0].classList.toggle("inspect-ontime", diffDays <= 0);
    }
  }

  if (dateInput) dateInput.addEventListener("change", recalc);
  form.querySelectorAll("input[name^='damage_']").forEach((el) => {
    el.addEventListener("input", recalc);
  });
  recalc();
})();
