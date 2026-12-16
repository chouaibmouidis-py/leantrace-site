const menu = document.querySelector("#site-menu");
const trigger = document.querySelector(".menu-trigger");

trigger.addEventListener("click", () => menu.showModal());

menu.addEventListener("click", (event) => {
  if (event.target === menu) {
    menu.close();
  }
});

if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches && 'IntersectionObserver' in window) {
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.isIntersecting) { entry.target.classList.add('visible'); observer.unobserve(entry.target); }
    }
  }, {threshold: 0.12});
  document.querySelectorAll('.reveal').forEach(section => {section.classList.add('motion-ready'); observer.observe(section);});
}
