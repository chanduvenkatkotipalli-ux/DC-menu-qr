(() => {
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });

  const input = document.querySelector("#food-image-input");
  if (input) {
    input.addEventListener("change", () => {
      const file = input.files && input.files[0];
      if (!file) return;
      const preview = document.querySelector("#image-preview");
      const image = preview.querySelector("img") || document.createElement("img");
      image.id = "image-preview-tag";
      image.alt = "Selected food image preview";
      image.src = URL.createObjectURL(file);
      preview.replaceChildren(image);
    });
  }
})();
