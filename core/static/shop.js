(() => {
  const KEY = "orfias_cart";
  const BASE = new URL(document.currentScript.src).pathname.replace(/\/static\/shop\.js$/, "");
  const load = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; } };
  const save = c => { localStorage.setItem(KEY, JSON.stringify(c)); paint(); };
  const slugOf = url => decodeURIComponent((new URL(url, location.href).pathname.match(/\/product\/([^/]+)/) || [])[1] || "");
  const money = n => "৳" + n.toLocaleString("en-US");
  const amount = n => `<span class="woocommerce-Price-amount amount"><bdi><span class="woocommerce-Price-currencySymbol">৳</span>${n.toLocaleString("en-US")}</bdi></span>`;
  const price = p => p.regular ? `<del>${amount(p.regular)}</del> <ins>${amount(p.price)}</ins>` : amount(p.price);
  let data = {};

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
    const area = document.getElementById("id_area"), fee = area && Number(sum.dataset[area.value]);
    const line = (a, b, cls) => { const r = el("div", "of-row " + (cls || "")); r.append(el("span", "", a), el("span", "", b)); return r; };
    sum.replaceChildren(line("Subtotal", money(total)), line("Delivery", fee ? money(fee) : area ? "Select area" : "At checkout"), line("Total", money(total + (fee || 0)), "of-total"));
    if (area) area.onchange = draw;
  }

  // The shop order set on the dashboard's Arrange page
  function arrange() {
    document.querySelectorAll("ul.products").forEach(ul => {
      const pos = li => data[slugOf(li.querySelector('a[href*="product/"]')?.href || "/")]?.position ?? 1e9;
      [...ul.querySelectorAll(":scope > li.product")].sort((a, b) => pos(a) - pos(b)).forEach(li => {
        li.classList.remove("first", "last"); ul.append(li);
      });
    });
  }

  function add(slug, qty) {
    const p = data[slug], cart = load();
    if (!p || p.stock < 1) return alert("Sorry, this product is out of stock.");
    cart[slug] = Math.min((cart[slug] || 0) + qty, p.stock);
    save(cart);
    toast(`${p.name} added to cart`);
  }

  // Capture phase, so the old WooCommerce handlers never run
  addEventListener("click", e => {
    const t = e.target.closest(".cart-contents, .add_to_cart_button, .single_add_to_cart_button");
    if (!t) return;
    e.preventDefault(); e.stopImmediatePropagation();
    if (t.matches(".cart-contents")) return void (location.href = BASE + "/cart/");
    if (t.matches(".add_to_cart_button")) {
      const link = t.getAttribute("href").includes("product/") ? t : t.closest("li.product")?.querySelector('a[href*="product/"]');
      return link && add(slugOf(link.href), 1);
    }
    const qty = t.closest("form")?.querySelector("input.qty");
    add(slugOf(location.href), Math.max(1, parseInt(qty?.value) || 1));
  }, true);

  fetch(BASE + "/api/catalog/").then(r => r.json()).then(d => {
    data = d;
    document.querySelectorAll("li.product").forEach(li => {
      const p = d[slugOf(li.querySelector('a[href*="product/"]')?.href || "/")];
      const el = li.querySelector(".price");
      if (p && el) el.innerHTML = price(p);
    });
    const p = d[slugOf(location.href)];
    if (p) {
      document.querySelectorAll(".summary p.price").forEach(e => e.innerHTML = price(p));
      document.querySelectorAll(".summary p.stock").forEach(e => {
        e.textContent = p.stock ? `${p.stock} in stock` : "Out of stock";
        e.className = "stock " + (p.stock ? "in-stock" : "out-of-stock");
      });
      document.querySelectorAll("form.cart input.qty").forEach(e => e.max = p.stock);
      document.querySelectorAll(".single_add_to_cart_button").forEach(e => e.disabled = !p.stock);
    }
    arrange();
    paint();
    draw();
  });
})();
