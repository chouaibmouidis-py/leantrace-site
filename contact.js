'use strict';

const contactForm = document.querySelector('#contact-form');
const contactStatus = document.querySelector('#contact-status');
const contactButton = contactForm.querySelector('button[type="submit"]');
const language = document.documentElement?.lang || 'en';
const copy = {
  en: {
    sending: 'Sending…',
    sendingStatus: 'Sending your message…',
    success: 'Thank you — your message has been sent. We will reply by email.',
    error: 'Your message could not be sent. Your entries are still here. Please try again or email contact@leantrace.org.',
    button: 'Send message'
  },
  fr: {
    sending: 'Envoi…',
    sendingStatus: 'Envoi de votre message…',
    success: 'Merci — votre message a été envoyé. Nous répondrons par e-mail.',
    error: "Votre message n'a pas pu être envoyé. Vos saisies sont conservées. Réessayez ou écrivez à contact@leantrace.org.",
    button: 'Envoyer le message'
  },
  ar: {
    sending: 'جارٍ الإرسال…',
    sendingStatus: 'جارٍ إرسال رسالتك…',
    success: 'شكرًا — تم إرسال رسالتك. سنرد عبر البريد الإلكتروني.',
    error: 'تعذّر إرسال رسالتك. ما زالت بياناتك موجودة. أعد المحاولة أو راسل contact@leantrace.org.',
    button: 'إرسال الرسالة'
  }
}[language] || {
  sending: 'Sending…', sendingStatus: 'Sending your message…',
  success: 'Thank you — your message has been sent. We will reply by email.',
  error: 'Your message could not be sent. Your entries are still here. Please try again or email contact@leantrace.org.',
  button: 'Send message'
};

let sending = false;

contactForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (sending || !contactForm.reportValidity()) return;

  sending = true;
  contactButton.disabled = true;
  contactButton.textContent = copy.sending;
  contactForm.setAttribute('aria-busy', 'true');
  contactStatus.dataset.state = 'sending';
  contactStatus.textContent = copy.sendingStatus;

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
    contactStatus.textContent = copy.success;
  } catch {
    contactStatus.dataset.state = 'error';
    contactStatus.textContent = copy.error;
  } finally {
    sending = false;
    contactButton.disabled = false;
    contactButton.textContent = copy.button;
    contactForm.removeAttribute('aria-busy');
  }
});
