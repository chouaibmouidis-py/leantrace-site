const menu = document.querySelector("#site-menu");
const trigger = document.querySelector(".menu-trigger");

trigger.addEventListener("click", () => menu.showModal());

menu.addEventListener("click", (event) => {
  if (event.target === menu) {
    menu.close();
  }
});
