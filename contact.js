'use strict';

const contactForm = document.querySelector('#contact-form');
const contactStatus = document.querySelector('#contact-status');
const contactButton = contactForm.querySelector('button[type="submit"]');
let sending = false;

contactForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (sending || !contactForm.reportValidity()) return;

  sending = true;
  contactButton.disabled = true;
  contactButton.textContent = 'Sending…';
  contactForm.setAttribute('aria-busy', 'true');
  contactStatus.dataset.state = 'sending';
  contactStatus.textContent = 'Sending your message…';

  try {
    const response = await fetch(contactForm.action, {
      method: 'POST',
      body: new FormData(contactForm),
      headers: { Accept: 'application/json' },
      signal: AbortSignal.timeout(20000),
    });
    if (!response.ok) throw new Error('Message not accepted');

    document.dispatchEvent(new Event('leantrace:contact-success'));
    contactForm.reset();
    contactStatus.dataset.state = 'success';
    contactStatus.textContent = 'Thank you — your message has been sent. We will reply by email.';
  } catch {
    contactStatus.dataset.state = 'error';
    contactStatus.textContent = 'Your message could not be sent. Your entries are still here. Please try again or email contact@leantrace.org.';
  } finally {
    sending = false;
    contactButton.disabled = false;
    contactButton.textContent = 'Send message';
    contactForm.removeAttribute('aria-busy');
  }
});
