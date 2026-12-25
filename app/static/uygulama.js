// Tum sayfalarda kullanilan kucuk davranislar.
(() => {
  // Dar ekranda yan menu
  document.querySelector(".menu-dugmesi")?.addEventListener("click", e => {
    e.stopPropagation();
    const acik = document.body.classList.toggle("menu-acik");
    e.currentTarget.setAttribute("aria-expanded", acik);
  });
  document.addEventListener("click", e => {
    if (!e.target.closest(".yan")) document.body.classList.remove("menu-acik");
  });
  document.addEventListener("keydown", e => {
    if (e.key === "Escape") document.body.classList.remove("menu-acik");
  });

  // Suzgecler secim yapilinca uygulanir
  document.querySelectorAll("[data-otomatik]").forEach(g =>
    g.addEventListener("change", () => g.form.requestSubmit()));

  // Onay sorusu ve cift tiklamayla ikinci kez kaydetmeyi onleme
  document.addEventListener("submit", e => {
    const form = e.target;
    const soru = e.submitter?.dataset.onay || form.dataset.onay;
    if (soru && !confirm(soru)) { e.preventDefault(); return; }
    if (form.method === "post" && !e.defaultPrevented) {
      setTimeout(() => form.querySelectorAll("button:not([type=button])").forEach(d => d.disabled = true));
    }
  });
  // Geri tusuyla donulen sayfada dugmeler yeniden acilir
  addEventListener("pageshow", e => { if (e.persisted) location.reload(); });

  document.querySelectorAll("[data-yazdir]").forEach(d => d.addEventListener("click", () => print()));

  // Grafik ipucu: data-deger (buyuk) ve data-ad (kucuk). Fare ve klavye ile calisir.
  const ipucu = document.createElement("div");
  ipucu.id = "ipucu"; ipucu.hidden = true;
  const deger = document.createElement("strong"), ad = document.createElement("span");
  ipucu.append(deger, ad);
  document.body.append(ipucu);
  const goster = (o, x, y) => {
    deger.textContent = o.dataset.deger; ad.textContent = o.dataset.ad; ipucu.hidden = false;
    const k = ipucu.getBoundingClientRect();
    ipucu.style.left = Math.max(8, Math.min(x + 14, innerWidth - k.width - 8)) + "px";
    ipucu.style.top = Math.max(8, y - k.height - 12) + "px";
  };
  document.querySelectorAll("[data-deger]").forEach(o => {
    o.addEventListener("pointermove", e => goster(o, e.clientX, e.clientY));
    o.addEventListener("pointerleave", () => ipucu.hidden = true);
    o.addEventListener("focus", () => { const k = o.getBoundingClientRect(); goster(o, k.left, k.top + 20); });
    o.addEventListener("blur", () => ipucu.hidden = true);
  });
})();
