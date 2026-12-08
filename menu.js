const menu = document.querySelector("#site-menu");
const trigger = document.querySelector(".menu-trigger");

trigger.addEventListener("click", () => menu.showModal());

menu.addEventListener("click", (event) => {
  if (event.target === menu) {
    menu.close();
  }
});

const contactForm = document.querySelector('#contact-form');
contactForm?.addEventListener('submit', (event) => {
  event.preventDefault();
  if (!contactForm.reportValidity()) return;
  const fields = new FormData(contactForm);
  const subject = 'LeanTrace inquiry' + (fields.get('company') ? ' — ' + fields.get('company') : '');
  const body = `Name: ${fields.get('name')}\nEmail: ${fields.get('email')}\nCompany: ${fields.get('company')}\n\n${fields.get('message')}`;
  window.location.href = `mailto:contact@leantrace.org?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
  document.querySelector('#contact-status').textContent = 'Your message has been prepared for your email application. It has not been sent by this website. If no application opens, email contact@leantrace.org directly.';
});

if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches && 'IntersectionObserver' in window) {
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.isIntersecting) { entry.target.classList.add('visible'); observer.unobserve(entry.target); }
    }
  }, {threshold: 0.12});
  document.querySelectorAll('.reveal').forEach(section => {section.classList.add('motion-ready'); observer.observe(section);});
}
