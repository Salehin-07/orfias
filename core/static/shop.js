(() => {
  const KEY = "orfias_cart";
  const BASE = new URL(document.currentScript.src).pathname.replace(/\/static\/[^/]+$/, "");  // the file name is hashed in production
  const load = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; } };
  const save = c => { localStorage.setItem(KEY, JSON.stringify(c)); paint(); };
  const slugOf = url => decodeURIComponent((new URL(url, location.href).pathname.match(/\/product\/([^/]+)/) || [])[1] || "");
  const money = n => "৳" + n.toLocaleString("en-US");
  let data = {}, coupon = null;

  function paint() {
    const cart = load();
    let count = 0, total = 0;
    for (const [s, q] of Object.entries(cart)) if (data[s]) { count += q; total += q * data[s].price; }
    document.querySelectorAll(".cart-contents .count").forEach(e => e.textContent = count);
    document.querySelectorAll(".cart-contents > .amount").forEach(e => e.textContent = money(total));
  }

  function toast(text) {
    document.querySelector(".of-toast")?.remove();
    const t = document.createElement("div"), a = document.createElement("a");
    t.className = "of of-toast"; t.setAttribute("role", "status"); a.href = BASE + "/cart/"; a.textContent = "View cart →";
    t.append(text, a); document.body.append(t); setTimeout(() => t.remove(), 5000);
  }

  const el = (tag, cls, text) => Object.assign(document.createElement(tag), {className: cls || "", textContent: text ?? ""});

  // Cart and checkout pages
  function draw() {
    const list = document.getElementById("of-items"), sum = document.getElementById("of-sum");
    if (!sum) return;
    const cart = load();
    for (const s in cart) {
      if (!data[s] || !data[s].stock) delete cart[s];
      else cart[s] = Math.min(cart[s], data[s].stock);
    }
    localStorage.setItem(KEY, JSON.stringify(cart));
    const rows = Object.entries(cart), empty = !rows.length;
    document.getElementById("of-full").hidden = empty;
    document.getElementById("of-empty").hidden = !empty;
    const input = document.getElementById("of-cart");
    if (input) input.value = JSON.stringify(cart);
    let total = 0;
    list.replaceChildren();
    for (const [s, q] of rows) {
      const p = data[s], row = el("div", "of-item"), img = el("img"), info = el("div"), name = el("a", "", p.name);
      total += p.price * q;
      img.src = BASE + p.image; img.alt = ""; name.href = `${BASE}/product/${s}/`;
      info.append(name, el("div", "of-mu", money(p.price)));
      const set = n => { const c = load(); n > 0 ? c[s] = n : delete c[s]; save(c); draw(); };
      if (list.dataset.edit) {
        const box = el("div", "of-qty");
        const step = (label, n, aria) => {
          const b = el("button", "", label); b.type = "button"; b.setAttribute("aria-label", aria);
          b.disabled = n < 1 || n > p.stock; b.onclick = () => set(n); return b;
        };
        box.append(step("−", q - 1, "Decrease"), el("span", "", q), step("+", q + 1, "Increase"));
        const rm = el("button", "of-link", "Remove"); rm.type = "button"; rm.onclick = () => set(0);
        info.append(box, rm);
      } else info.append(el("div", "of-mu", `Qty: ${q}`));
      row.append(img, info, el("b", "", money(p.price * q))); list.append(row);
    }
    const area = document.getElementById("id_area"), free = Number(sum.dataset.free);
    const waived = coupon?.free_delivery || (free > 0 && total >= free);
    const fee = area?.value ? (waived ? 0 : Number(sum.dataset[area.value])) : null;
    const off = coupon?.discount || 0;
    const line = (a, b, cls) => { const r = el("div", "of-row " + (cls || "")); r.append(el("span", "", a), el("span", "", b)); return r; };
    sum.replaceChildren(line("Subtotal", money(total)), ...(off ? [line(`Coupon ${coupon.code}`, "−" + money(off))] : []),
      line("Delivery", fee !== null ? (fee ? money(fee) : "Free") : area ? "Select area" : "At checkout"), line("Total", money(total - off + (fee || 0)), "of-total"));
    if (area) area.onchange = draw;
  }

  async function applyCoupon() {
    const input = document.getElementById("id_coupon"), message = document.getElementById("of-coupon-msg");
    if (!input) return;
    coupon = null;
    message.textContent = "";
    if (input.value.trim()) {
      const body = new FormData(input.form);
      try {
        const reply = await (await fetch(BASE + "/api/coupon/", {method: "POST", body})).json();
        if (reply.ok) coupon = reply;
        message.textContent = reply.message;
      } catch { message.textContent = "Could not check the code. It will be checked when you place the order."; }
    }
    draw();
  }
  document.getElementById("of-apply")?.addEventListener("click", applyCoupon);
  document.getElementById("id_coupon")?.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); applyCoupon(); } });

  function add(slug, qty, buy) {
    const p = data[slug], cart = load();
    if (!p || p.stock < 1) return alert("Sorry, this product is out of stock.");
    cart[slug] = Math.min((cart[slug] || 0) + qty, p.stock);
    save(cart);
    if (buy) location.href = BASE + "/checkout/";
    else toast(`${p.name} added to cart`);
  }

  // Capture phase, so the old WooCommerce handlers never run
  addEventListener("click", e => {
    const t = e.target.closest(".cart-contents, .add_to_cart_button, .single_add_to_cart_button, .dp-buy-now");
    if (!t) return;
    e.preventDefault(); e.stopImmediatePropagation();
    if (t.matches(".cart-contents")) return void (location.href = BASE + "/cart/");
    if (t.matches(".add_to_cart_button")) {
      const link = t.getAttribute("href").includes("product/") ? t : t.closest("li.product")?.querySelector('a[href*="product/"]');
      return link && add(slugOf(link.href), 1);
    }
    const qty = t.closest("form")?.querySelector("input.qty");
    const box = qty || document.querySelector("form.cart input.qty");
    add(slugOf(location.href), Math.max(1, parseInt(box?.value) || 1), t.matches(".dp-buy-now"));
  }, true);

  fetch(BASE + "/api/catalog/").then(r => r.json()).then(d => {
    data = d;
    paint();
    draw();
    applyCoupon();
  });
})();
