// Image viewer: clicking a thumbnail shows the full image; arrows move within that paper's images.
(() => {
  const dlg = document.querySelector("dialog.lb");
  if (!dlg || typeof dlg.showModal !== "function") return; // links still open the image directly

  const img = dlg.querySelector("img");
  const cap = dlg.querySelector(".lb-cap");
  const count = dlg.querySelector(".lb-count");
  let group = [];
  let index = 0;
  let opener = null;

  const show = (n) => {
    index = (n + group.length) % group.length;
    const a = group[index];
    img.src = a.href;
    img.alt = a.querySelector("img").alt;
    cap.textContent = a.dataset.cap || "";
    count.textContent = group.length > 1 ? `${index + 1} / ${group.length}` : "";
  };

  document.querySelectorAll(".figs").forEach((figs) => {
    const links = [...figs.querySelectorAll("a.thumb")];
    links.forEach((a, n) =>
      a.addEventListener("click", (e) => {
        e.preventDefault();
        opener = a;
        group = links;
        dlg.classList.toggle("single", links.length < 2);
        show(n);
        dlg.showModal();
      })
    );
  });

  dlg.querySelector(".lb-prev").addEventListener("click", () => show(index - 1));
  dlg.querySelector(".lb-next").addEventListener("click", () => show(index + 1));
  dlg.querySelector(".lb-close").addEventListener("click", () => dlg.close());
  dlg.addEventListener("click", (e) => {
    if (e.target === dlg || e.target.tagName === "FIGURE") dlg.close();
  });
  dlg.addEventListener("keydown", (e) => {
    if (group.length < 2) return;
    if (e.key === "ArrowLeft") show(index - 1);
    if (e.key === "ArrowRight") show(index + 1);
  });
  dlg.addEventListener("close", () => {
    img.removeAttribute("src");
    if (opener) opener.focus();
  });
})();
