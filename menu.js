const menu = document.querySelector(".site-menu");
const trigger = menu.querySelector("summary");

document.addEventListener("click", (event) => {
  if (menu.open && !menu.contains(event.target)) {
    menu.open = false;
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && menu.open) {
    menu.open = false;
    trigger.focus();
  }
});
