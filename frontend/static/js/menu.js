(() => {
  const search = document.querySelector("#menu-search");
  const cards = [...document.querySelectorAll(".food-card")];
  const sections = [...document.querySelectorAll(".menu-category")];
  const chips = [...document.querySelectorAll(".category-chip")];
  const noResults = document.querySelector("#no-results");

  if (!search) return;

  let activeCategory = "all";

  function applyFilters() {
    const query = search.value.trim().toLocaleLowerCase();
    let visibleCount = 0;
    cards.forEach((card) => {
      const matchesName = card.dataset.name.includes(query);
      const matchesCategory = activeCategory === "all" || card.dataset.category === activeCategory;
      const visible = matchesName && matchesCategory;
      card.hidden = !visible;
      if (visible) visibleCount += 1;
    });
    sections.forEach((section) => {
      section.hidden = !section.querySelector(".food-card:not([hidden])");
    });
    noResults.hidden = visibleCount > 0;
  }

  search.addEventListener("input", applyFilters);
  chips.forEach((chip) => {
    chip.addEventListener("click", (event) => {
      event.preventDefault();
      activeCategory = chip.dataset.category;
      chips.forEach((candidate) => candidate.classList.toggle("active", candidate === chip));
      applyFilters();
      if (activeCategory !== "all") {
        document.querySelector(`#category-${CSS.escape(activeCategory)}`)?.scrollIntoView({ behavior: "smooth" });
      } else {
        document.querySelector("#menu")?.scrollIntoView({ behavior: "smooth" });
      }
    });
  });
})();
