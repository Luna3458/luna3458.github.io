(() => {
  const cards = Array.from(document.querySelectorAll(".card"));
  const filters = Array.from(document.querySelectorAll(".filter"));
  const search = document.querySelector("#search");
  const count = document.querySelector("#results");
  const more = document.querySelector("#more");
  const empty = document.querySelector("#empty");
  if (!search || !more) return;
  let category = new URLSearchParams(location.search).get("category") === "devices" ? "设备教程" : "全部", limit = 12;
  filters.forEach(item => {
    item.classList.toggle("active", item.dataset.category === category);
    item.setAttribute("aria-pressed", String(item.dataset.category === category));
  });
  function render() {
    const query = search.value.trim().toLowerCase();
    const matched = cards.filter(card =>
      (category === "全部" || card.dataset.cat === category) &&
      (!query || (card.dataset.search || card.textContent).toLowerCase().includes(query))
    );
    const visible = new Set(matched.slice(0, limit));
    cards.forEach(card => card.hidden = !visible.has(card));
    count.textContent = `找到 ${matched.length} 篇文章 · 显示 ${Math.min(limit, matched.length)} 篇`;
    empty.style.display = matched.length ? "none" : "block";
    more.hidden = matched.length <= limit;
  }
  filters.forEach(button => button.addEventListener("click", () => {
    category = button.dataset.category;
    limit = 12;
    filters.forEach(item => {
      item.classList.toggle("active", item === button);
      item.setAttribute("aria-pressed", String(item === button));
    });
    render();
  }));
  search.addEventListener("input", () => { limit = 12; render(); });
  more.addEventListener("click", () => { limit += 12; render(); });
  document.querySelectorAll('[data-filter-link]').forEach(a => a.addEventListener("click", () => {
    const chosen = filters.find(b => b.dataset.category === a.dataset.filterLink);
    if (chosen) chosen.click();
  }));
  render();
})();
